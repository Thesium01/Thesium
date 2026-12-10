"""Tools de matching. Espec. §16, §4.1/§4.2/§4.3.

Tools locais (motor do agent_lab) e tools que consomem o match do backend:
  * `run_matching` / `get_matching_results` / `explain_match` → motor local
  * `get_backend_suggestions`   → GET  /api/matches/grupos/{grupoId}
  * `generate_backend_suggestions` → POST /api/matches/grupos/{grupoId}/gerar (Coordenador)
  * `approve_assignment`        → POST /api/matches/{sugestaoId}/aprovar (Coordenador)
  * `reject_assignment`         → POST /api/matches/{sugestaoId}/rejeitar (Coordenador)

O `run_matching` **não** persiste nada e **não** decide: devolve ranking + justificativa.
Efetivação só por `approve_assignment` (§39).
"""

from __future__ import annotations

import re
from typing import Any

from pydantic import BaseModel, Field

from ..backends.base import CapabilityMissing, DataSourceError, NotFound
from ..guardrails.authorization import PRIVILEGED, assert_group_scope
from ..models.common import Actor, Role, ToolResponse
from .registry import EmptyInput, ToolContext, ToolSpec

ALL_AUTH = frozenset({Role.STUDENT, Role.PROFESSOR, Role.COORDINATOR, Role.ADMIN, Role.SYSTEM})
PROFESSOR_UP = frozenset({Role.PROFESSOR, Role.COORDINATOR, Role.ADMIN, Role.SYSTEM})


class RunMatchingInput(BaseModel):
    group_id: str = Field(description="Grupo de TCC para o qual calcular as recomendações.")
    top_n: int = Field(default=5, ge=1, le=10, description="Quantidade de recomendações.")
    explain: bool = Field(
        default=True, description="Gerar justificativa textual para as melhores recomendações."
    )
    weights_profile: str | None = Field(
        default=None,
        description="Perfil de pesos: 'orientai' (default), 'spec' ou 'semantic_only'.",
    )


class GroupIdInput(BaseModel):
    group_id: str = Field(description="Identificador do grupo de TCC.")


class ExplainMatchInput(BaseModel):
    group_id: str = Field(description="Identificador do grupo de TCC.")
    professor_id: str = Field(description="Professor cuja recomendação deve ser explicada.")


class CandidateGroupsInput(BaseModel):
    professor_id: str | None = Field(
        default=None, description="Professor; se omitido, usa o autenticado."
    )
    top_n: int = Field(default=5, ge=1, le=10, description="Quantidade de grupos candidatos.")


class DecisionInput(BaseModel):
    suggestion_id: str = Field(description="Identificador da sugestão de match no backend.")
    note: str | None = Field(default=None, max_length=1000, description="Observação da decisão.")


class GenerateBackendInput(BaseModel):
    group_id: str = Field(description="Grupo de TCC.")
    top_n: int = Field(default=5, ge=1, le=10, description="TopN aceito pelo backend (1 a 10).")


class ThemeLeadInput(BaseModel):
    theme: str = Field(min_length=2, max_length=500, description="Tema, recorte ou restrição textual.")
    top_n: int = Field(default=3, ge=1, le=10, description="Quantidade de leads.")
    group_id: str | None = Field(default=None, description="Grupo âncora, se conhecido.")
    require_vacancy: bool = Field(default=False, description="Só professores com vaga.")
    required_technologies: list[str] = Field(default_factory=list, description="Tecnologias exigidas.")
    required_areas: list[str] = Field(default_factory=list, description="Áreas exigidas.")
    max_orientations: int | None = Field(
        default=None, ge=0, le=20, description="Teto de orientações atuais."
    )
    min_availability: int | None = Field(
        default=None, ge=0, le=100, description="Nota mínima de disponibilidade (0–100)."
    )


class RefinementInput(BaseModel):
    group_id: str = Field(description="Grupo de TCC.")
    reason: str = Field(
        min_length=10,
        max_length=1000,
        description="Por que o grupo pede revisão das recomendações.",
    )
    preferred_areas: list[str] | None = Field(
        default=None, description="Áreas que o grupo gostaria de priorizar."
    )


class ApproveAssignmentInput(BaseModel):
    group_id: str = Field(description="Grupo a receber o orientador.")
    professor_id: str = Field(description="Professor a ser alocado.")
    note: str | None = Field(default=None, max_length=1000, description="Observação da decisão.")
    override_capacity: bool = Field(
        default=False,
        description="Aprovar acima do limite institucional; exige `note` justificando.",
    )


# Vínculo tardio registry ↔ tools de matching: as tools precisam do registry para instanciar
# skills, mas o registry só existe depois de registrar as tools. `bind_registry` fecha o ciclo.
_REGISTRY_REF: dict[str, Any] = {}


def bind_registry(registry: Any) -> None:
    _REGISTRY_REF["registry"] = registry


def build_tools(ctx: ToolContext) -> list[ToolSpec]:
    ds = ctx.datasource

    # Import tardio: as skills importam o registry, então evitamos ciclo no import time.
    def _recommendation_skill():
        from ..skills.professor_recommendation import ProfessorRecommendationSkill
        from .registry import ToolRegistry

        registry = _REGISTRY_REF.get("registry")
        if registry is None:
            raise RuntimeError("Registry não vinculado ao contexto de matching")
        assert isinstance(registry, ToolRegistry)
        return ProfessorRecommendationSkill(ctx, registry)

    def _candidate_skill():
        from ..skills.allocation import CandidateGroupsSkill

        registry = _REGISTRY_REF.get("registry")
        if registry is None:
            raise RuntimeError("Registry não vinculado ao contexto de matching")
        return CandidateGroupsSkill(ctx, registry)

    def _approval_skill():
        from ..skills.allocation import AssignmentApprovalSkill

        registry = _REGISTRY_REF.get("registry")
        if registry is None:
            raise RuntimeError("Registry não vinculado ao contexto de matching")
        return AssignmentApprovalSkill(ctx, registry)

    def run_matching(actor: Actor, payload: RunMatchingInput) -> ToolResponse:
        assert_group_scope(actor, payload.group_id)
        from ..skills.professor_recommendation import RecommendationInput

        skill = _recommendation_skill()
        outcome = skill.run(
            actor,
            RecommendationInput(
                group_id=payload.group_id,
                top_n=payload.top_n,
                explain=payload.explain,
                weights_profile=payload.weights_profile,
            ),
        )
        if not outcome.ok or outcome.output is None:
            return ToolResponse.failure(
                "run_matching",
                "MATCHING_FAILED",
                "; ".join(outcome.errors) or "Falha no matching",
                warnings=outcome.warnings,
            )
        matching = outcome.output.result
        ctx.caches.matching.put(f"group:{payload.group_id}", matching)
        return ToolResponse.success(
            "run_matching",
            {
                "group_id": matching.group_id,
                "request_id": matching.request_id,
                "eligible_count": matching.eligible_count,
                "rejected_count": len(matching.rejected),
                "weights": matching.weights,
                "versions": matching.versions.model_dump(mode="json"),
                "guardrail_results": matching.guardrail_results,
                "stage_log": outcome.output.stage_log,
                "recommendations": [
                    {
                        "professor_id": r.professor_id,
                        "professor_name": r.professor_name,
                        "rank": r.rank,
                        "score": r.score,
                        "score_0_100": r.score_0_100,
                        "scores": r.scores.as_dict(),
                        "reasons": r.reasons,
                        "explanation": r.explanation,
                    }
                    for r in matching.recommendations
                ],
            },
            evidence=outcome.output.evidence,
        )

    def get_matching_results(actor: Actor, payload: GroupIdInput) -> ToolResponse:
        """Resultado já calculado. Se não houver cache, o agente deve chamar `run_matching`."""
        assert_group_scope(actor, payload.group_id)
        cached = ctx.caches.matching.get(f"group:{payload.group_id}")
        if cached is None:
            return ToolResponse.failure(
                "get_matching_results",
                "NOT_CALCULATED",
                "Nenhum matching calculado para este grupo nesta sessão. Use run_matching.",
            )
        return ToolResponse.success(
            "get_matching_results",
            {
                "group_id": cached.group_id,
                "request_id": cached.request_id,
                "recommendations": [
                    {
                        "professor_id": r.professor_id,
                        "professor_name": r.professor_name,
                        "rank": r.rank,
                        "score": r.score,
                        "scores": r.scores.as_dict(),
                        "explanation": r.explanation,
                    }
                    for r in cached.recommendations
                ],
            },
        )

    def explain_match(actor: Actor, payload: ExplainMatchInput) -> ToolResponse:
        """Explica um par específico usando o registro auditável (§25).

        Responde às cinco perguntas do §25: por que é compatível, quais dimensões
        contribuíram, quais evidências sustentam, houve restrição, por que ficou acima.
        """
        assert_group_scope(actor, payload.group_id)
        cached = ctx.caches.matching.get(f"group:{payload.group_id}")
        if cached is None:
            return ToolResponse.failure(
                "explain_match",
                "NOT_CALCULATED",
                "Execute run_matching antes de pedir a explicação.",
            )
        target = next(
            (r for r in cached.recommendations if r.professor_id == payload.professor_id), None
        )
        if target is None:
            rejection = next(
                (e for e in cached.rejected if e.professor_id == payload.professor_id), None
            )
            if rejection is not None:
                return ToolResponse.success(
                    "explain_match",
                    {
                        "professor_id": payload.professor_id,
                        "recommended": False,
                        "blocking_reasons": rejection.blocking_reasons,
                        "constraints": [c.model_dump(mode="json") for c in rejection.constraints],
                        "answer": (
                            "Este professor não foi recomendado porque não passou nas "
                            "restrições obrigatórias: "
                            + "; ".join(rejection.blocking_reasons)
                        ),
                    },
                )
            return ToolResponse.failure(
                "explain_match", "NOT_FOUND", "Professor não consta neste matching."
            )

        from ..matching.ranking import DIMENSION_LABELS, contributions_of

        better = [r for r in cached.recommendations if r.rank < target.rank]
        contributions = contributions_of(target.scores, ctx.weights)
        return ToolResponse.success(
            "explain_match",
            {
                "professor_id": target.professor_id,
                "professor_name": target.professor_name,
                "recommended": True,
                "rank": target.rank,
                "score": target.score,
                # `dimension_scores` são os valores brutos; `dimension_contributions` é o que
                # realmente explica a posição no ranking (score × peso).
                "dimension_scores": target.scores.as_dict(),
                "dimension_contributions": [
                    {
                        "dimension": dimension,
                        "label": DIMENSION_LABELS.get(dimension, dimension),
                        "score": round(score, 4),
                        "contribution": round(contribution, 4),
                    }
                    for dimension, score, contribution in contributions
                    if contribution > 0
                ],
                "reasons": target.reasons,
                "explanation": target.explanation,
                "constraints_applied": [c.model_dump(mode="json") for c in target.constraints],
                "ranked_above": [
                    {"professor_id": r.professor_id, "rank": r.rank, "score": r.score}
                    for r in better
                ],
                "weights": cached.weights,
                "versions": cached.versions.model_dump(mode="json"),
            },
            evidence=target.evidence,
        )

    def get_candidate_groups(actor: Actor, payload: CandidateGroupsInput) -> ToolResponse:
        from ..skills.allocation import CandidateGroupsInput as SkillInput

        skill = _candidate_skill()
        outcome = skill.run(
            actor, SkillInput(professor_id=payload.professor_id, top_n=payload.top_n)
        )
        if not outcome.ok or outcome.output is None:
            return ToolResponse.failure(
                "get_candidate_groups",
                "SKILL_FAILED",
                "; ".join(outcome.errors) or "Falha ao calcular grupos candidatos",
            )
        return ToolResponse.success(
            "get_candidate_groups", outcome.output.model_dump(mode="json")
        )

    def approve_assignment(actor: Actor, payload: ApproveAssignmentInput) -> ToolResponse:
        from ..skills.allocation import ApprovalInput

        skill = _approval_skill()
        outcome = skill.run(
            actor,
            ApprovalInput(
                group_id=payload.group_id,
                professor_id=payload.professor_id,
                note=payload.note,
                override_capacity=payload.override_capacity,
            ),
        )
        if not outcome.ok or outcome.output is None:
            return ToolResponse.failure(
                "approve_assignment",
                "APPROVAL_FAILED",
                "; ".join(outcome.errors) or "Falha ao aprovar alocação",
            )
        return ToolResponse.success("approve_assignment", outcome.output.model_dump(mode="json"))

    # --- tools que falam com o módulo de match do backend ---

    def list_pending_suggestions(actor: Actor, payload: EmptyInput) -> list[dict[str, Any]]:
        """Varre grupos sem orientador e devolve o ranking persistido no backend."""
        pending: list[dict[str, Any]] = []
        for group in ds.list_groups():
            if group.has_advisor:
                continue
            try:
                suggestions = ds.get_backend_suggestions(group.group_id) or []
            except CapabilityMissing:
                suggestions = []
            except Exception:  # noqa: BLE001
                continue
            base = {
                "group_id": group.group_id,
                "title": group.title,
                "theme": group.theme,
                "status": group.status,
                "is_complete": group.is_complete,
                "has_advisor": False,
            }
            if not suggestions:
                pending.append({**base, "suggestions": []})
                continue
            pending.append(
                {
                    **base,
                    "suggestions": [
                        {
                            "id": s.get("id") or s.get("sugestaoId"),
                            "rank": s.get("ranking") or s.get("rank"),
                            "professor": s.get("professorNome") or s.get("professorId"),
                            "score": s.get("score"),
                            "status": s.get("status"),
                        }
                        for s in suggestions[:8]
                    ],
                }
            )
        return pending

    def rank_theme_leads(actor: Actor, payload: ThemeLeadInput) -> dict[str, Any]:
        """Ranqueia professores para um tema livre, com restrições opcionais do coordenador."""
        backend = getattr(ds, "rank_theme_on_backend", None)
        extra_filters = payload.max_orientations is not None or payload.min_availability is not None
        if callable(backend) and not extra_filters:
            try:
                raw = backend(
                    payload.theme.strip(),
                    top_n=payload.top_n,
                    require_vacancy=payload.require_vacancy,
                    technologies=list(payload.required_technologies),
                    areas=list(payload.required_areas),
                )
                leads = []
                for index, item in enumerate(raw or [], start=1):
                    score_100 = float(item.get("score") or 0)
                    leads.append(
                        {
                            "professor_id": str(item.get("professorId") or ""),
                            "professor_name": item.get("professorNome"),
                            "score": round(score_100 / 100.0, 4),
                            "score_0_100": score_100,
                            "research_areas": item.get("areas") or [],
                            "technologies": item.get("tecnologias") or [],
                            "free_slots": item.get("vagasDisponiveis") or 0,
                            "current_orientations": 0,
                            "why": item.get("justificativaIa") or "ranking via Qdrant",
                            "rank": item.get("ranking") or index,
                        }
                    )
                return {
                    "theme": payload.theme.strip(),
                    "group_id": payload.group_id,
                    "group_title": None,
                    "source": "qdrant",
                    "top_n": payload.top_n,
                    "leads": leads,
                    "rejected": [],
                    "considered": len(leads),
                    "weak": 0,
                    "min_score": 0.15,
                }
            except (CapabilityMissing, DataSourceError, NotFound):  # noqa: PERF203
                pass
        professors = ds.list_professors()
        groups = ds.list_groups()
        theme = payload.theme.strip()
        need_tech = {t.strip().lower() for t in payload.required_technologies if t.strip()}
        need_area = {a.strip().lower() for a in payload.required_areas if a.strip()}

        filtered: list[Any] = []
        rejected: list[dict[str, str]] = []
        for professor in professors:
            availability = professor.availability
            if availability is None or not availability.active or not availability.accepts_orientation:
                rejected.append({"professor": professor.name, "reason": "não aceita orientação"})
                continue
            if payload.require_vacancy:
                if (
                    availability is None
                    or not availability.accepts_orientation
                    or not availability.active
                    or availability.free_slots <= 0
                ):
                    rejected.append({"professor": professor.name, "reason": "sem vaga"})
                    continue
            if payload.max_orientations is not None:
                load = availability.current_orientations if availability else 99
                if load > payload.max_orientations:
                    rejected.append({"professor": professor.name, "reason": "carga acima da restrição"})
                    continue
            if payload.min_availability is not None:
                from ..matching.scoring import availability_score

                avail_note = round(availability_score(availability) * 100)
                if avail_note < payload.min_availability:
                    rejected.append(
                        {
                            "professor": professor.name,
                            "reason": f"disponibilidade {avail_note} < {payload.min_availability}",
                        }
                    )
                    continue
            blob = " ".join(
                professor.research_areas + professor.technologies + professor.keywords + [professor.biography or ""]
            ).lower()
            if need_tech and not any(item in blob for item in need_tech):
                rejected.append({"professor": professor.name, "reason": "tecnologia exigida ausente"})
                continue
            if need_area and not any(item in blob for item in need_area):
                rejected.append({"professor": professor.name, "reason": "área exigida ausente"})
                continue
            filtered.append(professor)

        source = "theme"
        group_title = None
        if payload.group_id:
            try:
                group = ds.get_group(payload.group_id)
                group_title = group.title
                if group.theme and group.theme.lower() not in theme.lower():
                    theme = f"{theme}. {group.theme}".strip(". ")
                elif not theme.strip():
                    theme = group.theme or group.title or theme
                source = "group+theme"
            except Exception:  # noqa: BLE001
                pass

        from ..matching.scoring import build_scoring_context

        scoring = build_scoring_context(groups, professors)
        theme_parts = [part.strip() for part in re.split(r"[;,/]| e ", theme) if len(part.strip()) >= 3]
        if not theme_parts:
            theme_parts = [theme]
        ranked: list[dict[str, Any]] = []
        for professor in filtered:
            theme_score = scoring.similarity_parts(theme_parts, professor.area_parts())
            tech_score = scoring.similarity_parts(theme_parts, professor.technical_parts() or professor.area_parts())
            score = round(0.72 * theme_score + 0.28 * tech_score, 4)
            availability = professor.availability
            ranked.append(
                {
                    "professor_id": professor.professor_id,
                    "professor_name": professor.name,
                    "score": score,
                    "score_0_100": round(score * 100, 1),
                    "research_areas": professor.research_areas,
                    "technologies": professor.technologies,
                    "free_slots": availability.free_slots if availability else 0,
                    "current_orientations": availability.current_orientations if availability else 0,
                    "why": (
                        f"aderência temática {theme_score:.2f}, técnica {tech_score:.2f}"
                        + (f", {availability.free_slots} vaga(s)" if availability else "")
                    ),
                }
            )
        ranked.sort(key=lambda item: item["score"], reverse=True)
        floor = 0.15
        viable = [item for item in ranked if item["score"] >= floor]
        leads = viable[: payload.top_n]
        for index, item in enumerate(leads, start=1):
            item["rank"] = index
        return {
            "theme": theme,
            "group_id": payload.group_id,
            "group_title": group_title,
            "source": source,
            "top_n": payload.top_n,
            "leads": leads,
            "rejected": rejected[:12],
            "considered": len(filtered),
            "weak": max(0, len(ranked) - len(viable)),
            "min_score": floor,
        }

    def get_backend_suggestions(actor: Actor, payload: GroupIdInput) -> ToolResponse:
        assert_group_scope(actor, payload.group_id)
        return ToolResponse.success(
            "get_backend_suggestions", ds.get_backend_suggestions(payload.group_id)
        )

    def generate_backend_suggestions(actor: Actor, payload: GenerateBackendInput) -> ToolResponse:
        if not hasattr(ds, "generate_backend_suggestions"):
            raise CapabilityMissing(
                "generate_backend_suggestions", "POST /api/matches/grupos/{grupoId}/gerar"
            )
        data = ds.generate_backend_suggestions(payload.group_id, payload.top_n)
        ctx.audit.log(
            actor,
            "generate_backend_suggestions",
            "SugestaoMatch",
            payload.group_id,
            suggestions=len(data),
        )
        return ToolResponse.success("generate_backend_suggestions", data)

    def approve_backend_suggestion(actor: Actor, payload: DecisionInput) -> ToolResponse:
        if not hasattr(ds, "approve_backend_suggestion"):
            raise CapabilityMissing(
                "approve_backend_suggestion", "POST /api/matches/{sugestaoId}/aprovar"
            )
        ds.approve_backend_suggestion(payload.suggestion_id, payload.note)
        ctx.audit.log(
            actor, "approve_backend_suggestion", "SugestaoMatch", payload.suggestion_id, note=payload.note
        )
        return ToolResponse.success("approve_backend_suggestion", {"approved": True})

    def reject_backend_suggestion(actor: Actor, payload: DecisionInput) -> ToolResponse:
        if not hasattr(ds, "reject_backend_suggestion"):
            raise CapabilityMissing(
                "reject_backend_suggestion", "POST /api/matches/{sugestaoId}/rejeitar"
            )
        ds.reject_backend_suggestion(payload.suggestion_id, payload.note)
        ctx.audit.log(
            actor, "reject_backend_suggestion", "SugestaoMatch", payload.suggestion_id, note=payload.note
        )
        return ToolResponse.success("reject_backend_suggestion", {"rejected": True})

    def request_match_refinement(actor: Actor, payload: RefinementInput) -> ToolResponse:
        """Sem endpoint correspondente: registramos em auditoria (pendência nº 10)."""
        assert_group_scope(actor, payload.group_id)
        entry = ctx.audit.log(
            actor,
            "request_match_refinement",
            "GrupoTcc",
            payload.group_id,
            reason=payload.reason,
            preferred_areas=payload.preferred_areas or [],
        )
        return ToolResponse.success(
            "request_match_refinement",
            {
                "registered": True,
                "audit_entry_id": entry.entry_id,
                "note": (
                    "Solicitação registrada localmente. O backend ainda não possui endpoint "
                    "para persistir pedidos de refinamento (POST /api/matches/grupos/{id}/"
                    "refinar); a coordenação precisa ser avisada por outro canal."
                ),
            },
        )

    return [
        ToolSpec(
            name="run_matching",
            description=(
                "Executa o matching completo para um grupo: aplica restrições obrigatórias, "
                "recupera candidatos por similaridade semântica, calcula scores por dimensão "
                "(tema, técnico, negócio, metodologia, interesses, área, experiência, "
                "disponibilidade, carga), re-ranqueia e gera justificativa. NÃO aloca ninguém."
            ),
            handler=run_matching,
            input_model=RunMatchingInput,
            action="request_matching",
            allowed_roles=ALL_AUTH,
            timeout_s=60.0,
            rate_limit_per_min=10,
        ),
        ToolSpec(
            name="get_matching_results",
            description="Retorna o último resultado de matching calculado para o grupo.",
            handler=get_matching_results,
            input_model=GroupIdInput,
            action="view_own_matching",
            allowed_roles=ALL_AUTH,
        ),
        ToolSpec(
            name="explain_match",
            description=(
                "Explica por que um professor foi (ou não foi) recomendado a um grupo: "
                "contribuição de cada dimensão, evidências, restrições aplicadas e quem ficou "
                "acima no ranking."
            ),
            handler=explain_match,
            input_model=ExplainMatchInput,
            action="view_own_matching",
            allowed_roles=ALL_AUTH,
        ),
        ToolSpec(
            name="get_candidate_groups",
            description=(
                "Lista os grupos sem orientador com maior aderência ao perfil do professor, "
                "com score por dimensão e sinal de capacidade."
            ),
            handler=get_candidate_groups,
            input_model=CandidateGroupsInput,
            action="view_own_matching",
            allowed_roles=PROFESSOR_UP,
            timeout_s=60.0,
        ),
        ToolSpec(
            name="approve_assignment",
            description=(
                "Aprova a alocação de um professor a um grupo. Valida pré-condições, registra "
                "auditoria e só então efetiva. Exclusivo da coordenação."
            ),
            handler=approve_assignment,
            input_model=ApproveAssignmentInput,
            action="approve_assignment",
            allowed_roles=PRIVILEGED,
            idempotent=False,
        ),
        ToolSpec(
            name="list_pending_suggestions",
            description=(
                "Lista os rankings de match já persistidos para grupos que ainda não têm "
                "orientador, com professor, score e status de cada sugestão."
            ),
            handler=list_pending_suggestions,
            input_model=EmptyInput,
            action="view_all_matching",
            allowed_roles=PRIVILEGED,
        ),
        ToolSpec(
            name="rank_theme_leads",
            description=(
                "Ranqueia os melhores leads (professores) para um tema livre, com restrições "
                "opcionais de vaga, tecnologias, áreas e carga. Não persiste nem aloca."
            ),
            handler=rank_theme_leads,
            input_model=ThemeLeadInput,
            action="view_own_matching",
            allowed_roles=ALL_AUTH,
            timeout_s=60.0,
        ),
        ToolSpec(
            name="get_backend_suggestions",
            description=(
                "Consulta as sugestões de match já persistidas pelo backend OrientAI para o "
                "grupo (score 0–100, ranking, justificativa da IA, notas parciais)."
            ),
            handler=get_backend_suggestions,
            input_model=GroupIdInput,
            action="view_own_matching",
            allowed_roles=ALL_AUTH,
        ),
        ToolSpec(
            name="generate_backend_suggestions",
            description=(
                "Dispara a geração de sugestões no backend OrientAI e as persiste "
                "(POST /matches/grupos/{id}/gerar). Exclusivo da coordenação."
            ),
            handler=generate_backend_suggestions,
            input_model=GenerateBackendInput,
            action="execute_matching",
            allowed_roles=PRIVILEGED,
            idempotent=False,
            timeout_s=120.0,
            rate_limit_per_min=5,
        ),
        ToolSpec(
            name="approve_backend_suggestion",
            description="Aprova uma sugestão de match no backend, criando a alocação oficial.",
            handler=approve_backend_suggestion,
            input_model=DecisionInput,
            action="approve_assignment",
            allowed_roles=PRIVILEGED,
            idempotent=False,
        ),
        ToolSpec(
            name="reject_backend_suggestion",
            description="Rejeita uma sugestão de match no backend, registrando a decisão.",
            handler=reject_backend_suggestion,
            input_model=DecisionInput,
            action="reject_assignment",
            allowed_roles=PRIVILEGED,
            idempotent=False,
        ),
        ToolSpec(
            name="request_match_refinement",
            description=(
                "Registra um pedido do grupo para refinar as recomendações, com o motivo e as "
                "áreas que gostariam de priorizar. Não altera o ranking."
            ),
            handler=request_match_refinement,
            input_model=RefinementInput,
            action="request_matching",
            allowed_roles=ALL_AUTH,
            idempotent=False,
        ),
    ]
