"""CoordinatorAllocationSkill e CandidateGroupsSkill.

Espec. §15 (composição), §12.2 (allocation matching global), §13 (grafo bipartido),
§38 (fluxo do coordenador), §39 (human-in-the-loop).

Composição do §15:
    load groups + load professors + filter + calculate matrix + optimize allocation + validate
"""

from __future__ import annotations

from typing import Any

from pydantic import BaseModel, Field

from ..guardrails import business_rules
from ..matching.eligibility import filter_eligible
from ..matching.optimization import AllocationInput, greedy_allocation, solve_allocation
from ..matching.scoring import build_scoring_context, score_pair, weighted_score
from ..models.common import Actor, AssignmentState, Role
from ..models.match import AllocationPlan, Assignment
from ..models.professor import AvailabilityProfile, ProfessorProfile
from ..models.project import ProjectProfile
from ..models.student import GroupProfile
from ..observability.logging import log_event, metrics
from .base import PreconditionFailed, Skill, SkillError, SkillResult, SkillSpec


class AllocationInputModel(BaseModel):
    period_id: str | None = Field(default=None, description="Restringe a um período letivo.")
    group_ids: list[str] | None = Field(
        default=None, description="Subconjunto de grupos; default é todos os sem orientador."
    )
    simulate: bool = Field(
        default=True,
        description=(
            "True = simulação (nada é persistido). False = gera o plano para aprovação humana; "
            "mesmo assim nada é efetivado sem approve_assignment."
        ),
    )
    compare_baseline: bool = Field(
        default=True, description="Calcular também a alocação gulosa para comparação."
    )
    min_score: float = Field(
        default=0.15, ge=0.0, le=1.0, description="Score mínimo para considerar um par viável."
    )


class AllocationOutputModel(BaseModel):
    plan: AllocationPlan
    baseline: AllocationPlan | None = None
    matrix_summary: dict[str, Any] = Field(default_factory=dict)
    guardrail_results: list[str] = Field(default_factory=list)
    bottlenecks: list[dict[str, Any]] = Field(default_factory=list)


class CoordinatorAllocationSkill(Skill[AllocationInputModel, AllocationOutputModel]):
    """Alocação global determinística. A IA dá sinais semânticos; o algoritmo decide (§12)."""

    spec = SkillSpec(
        name="coordinator_allocation",
        description=(
            "Calcula uma proposta de alocação global de todos os grupos sem orientador, "
            "aplicando hard constraints, matriz de scores, otimização bipartida com "
            "capacidade e validação. O resultado sempre exige aprovação humana."
        ),
        input_schema="AllocationInputModel(period_id?, group_ids?, simulate, compare_baseline, min_score)",
        output_schema=(
            "AllocationOutputModel(plan, baseline?, matrix_summary, guardrail_results, bottlenecks)"
        ),
        preconditions=(
            "ator é coordenador ou admin",
            "existe pelo menos um grupo sem orientador",
            "existe pelo menos um professor com vaga",
        ),
        tools=("list_unassigned_groups", "list_available_professors"),
        permissions=(Role.COORDINATOR, Role.ADMIN, Role.SYSTEM),
        action="simulate_allocation",
        max_calls_per_request=2,
    )

    def execute(
        self, actor: Actor, payload: AllocationInputModel, result: SkillResult[AllocationOutputModel]
    ) -> AllocationOutputModel:
        ctx = self.context
        datasource = ctx.datasource

        groups: list[GroupProfile] = [
            g
            for g in datasource.list_unassigned_groups()
            if (payload.group_ids is None or g.group_id in payload.group_ids)
            and (payload.period_id is None or g.period_id == payload.period_id)
        ]
        if not groups:
            raise PreconditionFailed("Nenhum grupo sem orientador para alocar.")

        professors: list[ProfessorProfile] = datasource.list_professors()
        availabilities: dict[str, AvailabilityProfile] = {}
        for professor in professors:
            availability = professor.availability
            if availability is None:
                try:
                    availability = datasource.get_availability(professor.professor_id)
                except Exception as exc:  # noqa: BLE001
                    result.warnings.append(f"{professor.professor_id}: {exc}")
                    continue
            availabilities[professor.professor_id] = availability

        projects_by_group: dict[str, ProjectProfile | None] = {}
        for group in groups:
            candidates = datasource.list_projects_by_group(group.group_id)
            ordered = sorted(candidates, key=lambda p: (p.submitted, p.version), reverse=True)
            projects_by_group[group.group_id] = ordered[0] if ordered else None

        # Um único espaço vetorial para toda a matriz: scores comparáveis entre grupos.
        scoring_context = build_scoring_context(
            groups, professors, [p for p in projects_by_group.values() if p]
        )

        scores: dict[tuple[str, str], float] = {}
        capacity: dict[str, int] = {}
        eligible_per_group: dict[str, set[str]] = {}

        for group in groups:
            policy = datasource.get_course_policy(group.course_id)
            eligible, _rejected = filter_eligible(professors, availabilities, group, policy)
            eligible_per_group[group.group_id] = {p.professor_id for p in eligible}
            project = projects_by_group[group.group_id]
            group_areas = [project.main_area] if project and project.main_area else group.keywords
            for professor in eligible:
                dimension_scores = score_pair(
                    group,
                    professor,
                    scoring_context,
                    availability=availabilities.get(professor.professor_id),
                    project=project,
                    group_areas=[a for a in group_areas if a],
                )
                scores[(group.group_id, professor.professor_id)] = weighted_score(
                    dimension_scores, ctx.weights
                )

        # Capacidade conta apenas professores elegíveis a pelo menos um grupo. Somar a vaga
        # de quem está inativo ou não aceita orientação inflaria a capacidade e faria o
        # coordenador enxergar uma folga inexistente.
        matchable = {pid for ids in eligible_per_group.values() for pid in ids}
        for professor_id in matchable:
            availability = availabilities.get(professor_id)
            if availability is not None:
                capacity[professor_id] = availability.free_slots

        if not any(capacity.values()):
            raise PreconditionFailed(
                "Nenhum professor elegível possui vaga disponível para os grupos informados."
            )

        allocation_input = AllocationInput(
            group_ids=[g.group_id for g in groups],
            professor_ids=sorted(capacity),
            scores=scores,
            capacity=capacity,
            min_score=payload.min_score,
        )
        plan = solve_allocation(allocation_input, approved_by=actor.user_id)
        baseline = greedy_allocation(allocation_input) if payload.compare_baseline else None

        # Validação independente do plano (§11 fase 7 aplicada à alocação global).
        guardrails: list[str] = []
        groups_by_id = {g.group_id: g for g in groups}
        valid_assignments: list[Assignment] = []
        for assignment in plan.assignments:
            group = groups_by_id[assignment.group_id]
            if assignment.professor_id not in eligible_per_group[assignment.group_id]:
                guardrails.append(
                    f"VIOLATION: {assignment.professor_id} alocado ao grupo "
                    f"{assignment.group_id} sem ser elegível"
                )
                continue
            report = business_rules.validate_assignment_preconditions(
                group,
                availabilities.get(assignment.professor_id),
                datasource.get_course_policy(group.course_id),
            )
            guardrails.extend(report.messages())
            if report.passed:
                valid_assignments.append(assignment)
            else:
                plan.unassigned_groups.append(assignment.group_id)

        removed = len(plan.assignments) - len(valid_assignments)
        plan.assignments = valid_assignments
        if removed:
            log_event("allocation.assignments_rejected", removed=removed)

        if not payload.simulate:
            metrics().human_interventions += 1
        ctx.audit.log(
            actor,
            "simulate_allocation" if payload.simulate else "propose_allocation",
            "Alocacao",
            None,
            plan_id=plan.plan_id,
            groups=len(groups),
            assigned=len(plan.assignments),
            unassigned=len(plan.unassigned_groups),
            algorithm=plan.algorithm,
            simulate=payload.simulate,
        )

        return AllocationOutputModel(
            plan=plan,
            baseline=baseline,
            matrix_summary={
                "groups": len(groups),
                "professors": len(capacity),
                "viable_pairs": len(scores),
                "total_capacity": sum(capacity.values()),
                "weights_profile": ctx.weights.name,
                "optimal_total_score": plan.total_score,
                "baseline_total_score": baseline.total_score if baseline else None,
                "optimal_gain": (
                    round(plan.total_score - baseline.total_score, 4) if baseline else None
                ),
            },
            guardrail_results=guardrails,
            bottlenecks=self._bottlenecks(groups, plan, scores, capacity),
        )

    @staticmethod
    def _bottlenecks(
        groups: list[GroupProfile],
        plan: AllocationPlan,
        scores: dict[tuple[str, str], float],
        capacity: dict[str, int],
    ) -> list[dict[str, Any]]:
        """Gargalos que o coordenador precisa ver (§4.3: identificar gargalos)."""
        items: list[dict[str, Any]] = []
        for group_id in plan.unassigned_groups:
            viable = [
                (professor_id, score)
                for (g, professor_id), score in scores.items()
                if g == group_id
            ]
            best = max(viable, key=lambda pair: pair[1], default=None)
            items.append(
                {
                    "type": "GRUPO_SEM_ALOCACAO",
                    "group_id": group_id,
                    "viable_candidates": len(viable),
                    "best_score": round(best[1], 4) if best else 0.0,
                    "best_candidate": best[0] if best else None,
                    "reason": (
                        "Nenhum candidato viável" if not viable else "Capacidade esgotada ou score baixo"
                    ),
                }
            )

        load: dict[str, int] = {}
        for assignment in plan.assignments:
            load[assignment.professor_id] = load.get(assignment.professor_id, 0) + 1
        for professor_id, used in load.items():
            if used >= capacity.get(professor_id, 0) and capacity.get(professor_id, 0) > 0:
                items.append(
                    {
                        "type": "PROFESSOR_SATURADO",
                        "professor_id": professor_id,
                        "assigned": used,
                        "capacity": capacity.get(professor_id, 0),
                        "reason": "Todas as vagas consumidas nesta proposta de alocação",
                    }
                )
        total_capacity = sum(capacity.values())
        if total_capacity < len(groups):
            items.append(
                {
                    "type": "CAPACIDADE_INSUFICIENTE",
                    "groups": len(groups),
                    "capacity": total_capacity,
                    "deficit": len(groups) - total_capacity,
                    "reason": "Vagas totais menores que a quantidade de grupos",
                }
            )
        return items


class CandidateGroupsInput(BaseModel):
    professor_id: str | None = Field(default=None, description="Professor; default é o autenticado.")
    top_n: int = Field(default=5, ge=1, le=10, description="Quantidade de grupos candidatos.")


class CandidateGroupsOutput(BaseModel):
    professor_id: str
    candidates: list[dict[str, Any]] = Field(default_factory=list)
    capacity_signal: dict[str, Any] = Field(default_factory=dict)
    ineligible_groups: list[dict[str, Any]] = Field(default_factory=list)


class CandidateGroupsSkill(Skill[CandidateGroupsInput, CandidateGroupsOutput]):
    """Lado espelhado do matching: quais grupos aderem ao perfil do professor (§37)."""

    spec = SkillSpec(
        name="candidate_groups",
        description=(
            "Lista os grupos sem orientador com maior aderência ao perfil do professor, "
            "considerando disponibilidade, capacidade, áreas, tema e metodologia."
        ),
        input_schema="CandidateGroupsInput(professor_id?, top_n)",
        output_schema="CandidateGroupsOutput(professor_id, candidates, capacity_signal, ineligible_groups)",
        preconditions=("professor identificado", "professor com vaga disponível"),
        tools=("get_professor_availability",),
        permissions=(Role.PROFESSOR, Role.COORDINATOR, Role.ADMIN, Role.SYSTEM),
        action="view_own_matching",
    )

    def execute(
        self,
        actor: Actor,
        payload: CandidateGroupsInput,
        result: SkillResult[CandidateGroupsOutput],
    ) -> CandidateGroupsOutput:
        ctx = self.context
        professor_id = payload.professor_id or actor.professor_id
        if not professor_id:
            raise PreconditionFailed("Professor não identificado.")

        professor = ctx.datasource.get_professor(professor_id)
        availability = professor.availability or ctx.datasource.get_availability(professor_id)
        groups = ctx.datasource.list_unassigned_groups()
        if not groups:
            return CandidateGroupsOutput(
                professor_id=professor_id,
                candidates=[],
                capacity_signal={
                    "free_slots": availability.free_slots,
                    "accepts_orientation": availability.accepts_orientation,
                },
            )

        projects: dict[str, ProjectProfile | None] = {}
        for group in groups:
            candidates = ctx.datasource.list_projects_by_group(group.group_id)
            ordered = sorted(candidates, key=lambda p: (p.submitted, p.version), reverse=True)
            projects[group.group_id] = ordered[0] if ordered else None

        scoring_context = build_scoring_context(
            groups, [professor], [p for p in projects.values() if p]
        )

        scored: list[dict[str, Any]] = []
        ineligible: list[dict[str, Any]] = []
        for group in groups:
            policy = ctx.datasource.get_course_policy(group.course_id)
            eligible, rejected = filter_eligible(
                [professor], {professor_id: availability}, group, policy
            )
            if not eligible:
                reasons = rejected[0].blocking_reasons if rejected else ["motivo não informado"]
                ineligible.append({"group_id": group.group_id, "title": group.title, "reasons": reasons})
                continue
            project = projects[group.group_id]
            group_areas = [project.main_area] if project and project.main_area else group.keywords
            dimension_scores = score_pair(
                group,
                professor,
                scoring_context,
                availability=availability,
                project=project,
                group_areas=[a for a in group_areas if a],
            )
            scored.append(
                {
                    "group_id": group.group_id,
                    "title": group.title,
                    "theme": group.theme,
                    "members": len(group.member_ids),
                    "score": weighted_score(dimension_scores, ctx.weights),
                    "scores": dimension_scores.as_dict(),
                    "project_id": project.project_id if project else None,
                }
            )

        scored.sort(key=lambda item: item["score"], reverse=True)
        for position, item in enumerate(scored[: payload.top_n], start=1):
            item["rank"] = position

        ctx.audit.log(
            actor,
            "get_candidate_groups",
            "Professor",
            professor_id,
            candidates=len(scored[: payload.top_n]),
            ineligible=len(ineligible),
        )
        return CandidateGroupsOutput(
            professor_id=professor_id,
            candidates=scored[: payload.top_n],
            capacity_signal={
                "free_slots": availability.free_slots,
                "current_orientations": availability.current_orientations,
                "accepts_orientation": availability.accepts_orientation,
                "capacity_reached": availability.capacity_reached,
            },
            ineligible_groups=ineligible,
        )


class ApprovalInput(BaseModel):
    group_id: str = Field(description="Grupo a receber o orientador.")
    professor_id: str = Field(description="Professor a ser alocado.")
    note: str | None = Field(default=None, max_length=1000, description="Observação da decisão.")
    override_capacity: bool = Field(
        default=False,
        description="Aprovar mesmo acima do limite institucional (exige justificativa).",
    )


class ApprovalOutput(BaseModel):
    assignment: Assignment
    guardrail_results: list[str] = Field(default_factory=list)
    persisted: bool = False


class AssignmentApprovalSkill(Skill[ApprovalInput, ApprovalOutput]):
    """Efetivação com human-in-the-loop (§39). Somente coordenação executa."""

    spec = SkillSpec(
        name="assignment_approval",
        description=(
            "Aprova a alocação de um professor a um grupo, validando pré-condições e "
            "registrando auditoria. É o único caminho para o estado ASSIGNED."
        ),
        input_schema="ApprovalInput(group_id, professor_id, note?, override_capacity)",
        output_schema="ApprovalOutput(assignment, guardrail_results, persisted)",
        preconditions=(
            "ator é coordenador ou admin",
            "grupo sem orientador",
            "professor elegível e com vaga (ou override justificado)",
        ),
        tools=(),
        permissions=(Role.COORDINATOR, Role.ADMIN, Role.SYSTEM),
        action="approve_assignment",
    )

    def execute(
        self, actor: Actor, payload: ApprovalInput, result: SkillResult[ApprovalOutput]
    ) -> ApprovalOutput:
        ctx = self.context
        group = ctx.datasource.get_group(payload.group_id)
        availability = ctx.datasource.get_availability(payload.professor_id)
        policy = ctx.datasource.get_course_policy(group.course_id)

        report = business_rules.validate_assignment_preconditions(group, availability, policy)
        over_capacity = bool(report.warnings) or availability.capacity_reached

        if not report.passed:
            if not (payload.override_capacity and policy.allow_over_capacity_with_approval):
                raise SkillError(
                    "Pré-condições de alocação não satisfeitas: "
                    + "; ".join(report.violations),
                    code="PRECONDITION_FAILED",
                )
            if not payload.note:
                raise SkillError(
                    "Override de capacidade exige justificativa em `note`.",
                    code="JUSTIFICATION_REQUIRED",
                )
            report.warnings.append(
                f"Override autorizado por {actor.user_id}: {payload.note}"
            )

        assignment = Assignment(
            group_id=payload.group_id,
            professor_id=payload.professor_id,
            state=AssignmentState.APPROVED,
            approved_by=actor.user_id,
            justification=payload.note or "Aprovação registrada pela coordenação.",
            over_capacity=over_capacity,
        )

        persisted = False
        try:
            ctx.datasource.persist_assignment(
                assignment.model_copy(update={"state": AssignmentState.ASSIGNED})
            )
            assignment = assignment.model_copy(update={"state": AssignmentState.ASSIGNED})
            persisted = True
        except Exception as exc:  # noqa: BLE001 - persistência pode faltar no backend
            result.warnings.append(f"Alocação aprovada mas não persistida: {exc}")

        metrics().human_interventions += 1
        ctx.caches.invalidate_group(payload.group_id)
        ctx.caches.invalidate_professor(payload.professor_id)
        ctx.audit.log(
            actor,
            "approve_assignment",
            "Alocacao",
            assignment.assignment_id,
            group_id=payload.group_id,
            professor_id=payload.professor_id,
            over_capacity=over_capacity,
            persisted=persisted,
            note=payload.note,
        )
        return ApprovalOutput(
            assignment=assignment, guardrail_results=report.messages(), persisted=persisted
        )
