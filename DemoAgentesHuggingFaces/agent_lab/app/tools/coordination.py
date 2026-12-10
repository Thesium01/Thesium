"""Tools de coordenação. Espec. §4.3 (tools do Agent Coordenador) e §38.

Endpoints OrientAI usados:
  * `get_matching_statistics` → GET /api/dashboard/coordenador
  * `get_my_dashboard`        → GET /api/dashboard/me
  * `get_audit_log`           → GET /api/admin/auditoria
  * `get_matching_config`     → GET /api/admin/config/{chave}
  * `list_notifications` / `mark_notification_read` → /api/notificacoes

Tools sem endpoint correspondente (derivadas em memória, ver documento de pendências):
  `list_unassigned_groups`, `get_course_capacity`, `simulate_matching`.
"""

from __future__ import annotations

from typing import Any

from pydantic import BaseModel, Field

from ..backends.base import CapabilityMissing
from ..guardrails.authorization import PRIVILEGED
from ..models.common import Actor, Role, ToolResponse
from .registry import EmptyInput, ToolContext, ToolSpec

ALL_AUTH = frozenset({Role.STUDENT, Role.PROFESSOR, Role.COORDINATOR, Role.ADMIN, Role.SYSTEM})

_REGISTRY_REF: dict[str, Any] = {}


def bind_registry(registry: Any) -> None:
    _REGISTRY_REF["registry"] = registry


class PeriodInput(BaseModel):
    period_id: str | None = Field(default=None, description="Período letivo; omita para todos.")


class AuditInput(BaseModel):
    page: int = Field(default=1, ge=1, description="Página da auditoria.")
    page_size: int = Field(default=25, ge=1, le=100, description="Itens por página.")


class ConfigInput(BaseModel):
    key: str = Field(
        default="matching.policy",
        description="Chave de configuração, ex.: 'matching.policy' ou 'matching.weights'.",
    )


class SimulateInput(BaseModel):
    period_id: str | None = Field(default=None, description="Restringe a um período letivo.")
    group_ids: list[str] | None = Field(
        default=None, description="Subconjunto de grupos; omita para todos os sem orientador."
    )
    compare_baseline: bool = Field(
        default=True, description="Comparar o ótimo com a alocação gulosa (baseline)."
    )
    min_score: float = Field(
        default=0.15, ge=0.0, le=1.0, description="Score mínimo para considerar um par viável."
    )


class NotificationInput(BaseModel):
    notification_id: str = Field(description="Identificador da notificação.")


def build_tools(ctx: ToolContext) -> list[ToolSpec]:
    ds = ctx.datasource

    def _allocation_skill():
        from ..skills.allocation import CoordinatorAllocationSkill

        registry = _REGISTRY_REF.get("registry")
        if registry is None:
            raise RuntimeError("Registry não vinculado ao contexto de coordenação")
        return CoordinatorAllocationSkill(ctx, registry)

    def list_unassigned_groups(actor: Actor, payload: PeriodInput) -> list[dict]:
        """Filtro `semOrientador` feito em memória: o backend não expõe (pendência nº 4)."""
        groups = ds.list_unassigned_groups()
        if payload.period_id:
            groups = [g for g in groups if g.period_id == payload.period_id]
        return [
            {
                "group_id": g.group_id,
                "title": g.title,
                "theme": g.theme,
                "status": g.status,
                "members": len(g.member_ids),
                "period_id": g.period_id,
                "is_complete": g.is_complete,
            }
            for g in groups
        ]

    def get_course_capacity(actor: Actor, payload: PeriodInput) -> dict:
        """Visão de capacidade agregada do curso (§4.3: gargalos, sobrecarga)."""
        professors = ds.list_professors()
        groups = ds.list_unassigned_groups()
        if payload.period_id:
            groups = [g for g in groups if g.period_id == payload.period_id]

        usable_capacity = 0
        blocked_capacity = 0
        total_load = 0
        overloaded: list[dict[str, Any]] = []
        idle: list[dict[str, Any]] = []
        blocked: list[dict[str, Any]] = []
        policy = ds.get_course_policy()

        for professor in professors:
            availability = professor.availability
            if availability is None:
                continue
            total_load += availability.current_orientations

            # Vaga de professor inativo ou que não aceita orientação NÃO é capacidade
            # utilizável. Somá-la ao total daria ao coordenador uma folga que não existe.
            if not availability.active or not availability.accepts_orientation:
                blocked_capacity += availability.free_slots
                blocked.append(
                    {
                        "professor_id": professor.professor_id,
                        "name": professor.name,
                        "free_slots": availability.free_slots,
                        "reason": (
                            "professor inativo"
                            if not availability.active
                            else "não está aceitando orientação"
                        ),
                    }
                )
                continue

            usable_capacity += availability.free_slots
            if availability.current_orientations >= policy.max_orientations_per_professor:
                overloaded.append(
                    {
                        "professor_id": professor.professor_id,
                        "name": professor.name,
                        "current_orientations": availability.current_orientations,
                        "institutional_limit": policy.max_orientations_per_professor,
                    }
                )
            elif availability.current_orientations == 0 and availability.free_slots > 0:
                idle.append(
                    {
                        "professor_id": professor.professor_id,
                        "name": professor.name,
                        "free_slots": availability.free_slots,
                    }
                )

        return {
            "period_id": payload.period_id,
            "unassigned_groups": len(groups),
            "total_free_slots": usable_capacity,
            "blocked_free_slots": blocked_capacity,
            "total_current_orientations": total_load,
            "capacity_deficit": max(0, len(groups) - usable_capacity),
            "institutional_limit": policy.max_orientations_per_professor,
            "overloaded_professors": overloaded,
            "idle_professors": idle,
            "blocked_professors": blocked,
        }

    def get_matching_statistics(actor: Actor, payload: PeriodInput) -> ToolResponse:
        return ToolResponse.success(
            "get_matching_statistics", ds.get_dashboard(payload.period_id)
        )

    def get_my_dashboard(actor: Actor, payload: EmptyInput) -> ToolResponse:
        if not hasattr(ds, "get_my_dashboard"):
            raise CapabilityMissing("get_my_dashboard", "GET /api/dashboard/me")
        return ToolResponse.success("get_my_dashboard", ds.get_my_dashboard())

    def simulate_matching(actor: Actor, payload: SimulateInput) -> ToolResponse:
        from ..skills.allocation import AllocationInputModel

        skill = _allocation_skill()
        outcome = skill.run(
            actor,
            AllocationInputModel(
                period_id=payload.period_id,
                group_ids=payload.group_ids,
                simulate=True,
                compare_baseline=payload.compare_baseline,
                min_score=payload.min_score,
            ),
        )
        if not outcome.ok or outcome.output is None:
            return ToolResponse.failure(
                "simulate_matching",
                "SIMULATION_FAILED",
                "; ".join(outcome.errors) or "Falha na simulação",
            )
        data = outcome.output
        return ToolResponse.success(
            "simulate_matching",
            {
                "plan_id": data.plan.plan_id,
                "algorithm": data.plan.algorithm,
                "assignments": [
                    {
                        "group_id": a.group_id,
                        "professor_id": a.professor_id,
                        "score": a.score,
                        "state": a.state.value,
                    }
                    for a in data.plan.assignments
                ],
                "unassigned_groups": data.plan.unassigned_groups,
                "total_score": data.plan.total_score,
                "matrix_summary": data.matrix_summary,
                "bottlenecks": data.bottlenecks,
                "guardrail_results": data.guardrail_results,
                "note": (
                    "Simulação: nada foi persistido. Toda alocação exige aprovação humana "
                    "explícita via approve_assignment."
                ),
            },
        )

    def run_global_allocation(actor: Actor, payload: SimulateInput) -> ToolResponse:
        """Gera o plano oficial em estado REVIEW_REQUIRED — nunca ASSIGNED direto (§39)."""
        from ..skills.allocation import AllocationInputModel

        skill = _allocation_skill()
        outcome = skill.run(
            actor,
            AllocationInputModel(
                period_id=payload.period_id,
                group_ids=payload.group_ids,
                simulate=False,
                compare_baseline=payload.compare_baseline,
                min_score=payload.min_score,
            ),
        )
        if not outcome.ok or outcome.output is None:
            return ToolResponse.failure(
                "run_global_allocation",
                "ALLOCATION_FAILED",
                "; ".join(outcome.errors) or "Falha na alocação global",
            )
        data = outcome.output
        return ToolResponse.success(
            "run_global_allocation",
            {
                "plan_id": data.plan.plan_id,
                "state": "REVIEW_REQUIRED",
                "assignments": [a.model_dump(mode="json") for a in data.plan.assignments],
                "unassigned_groups": data.plan.unassigned_groups,
                "matrix_summary": data.matrix_summary,
                "bottlenecks": data.bottlenecks,
                "guardrail_results": data.guardrail_results,
                "next_step": (
                    "Revisar cada par e aprovar individualmente com approve_assignment."
                ),
            },
        )

    def get_audit_log(actor: Actor, payload: AuditInput) -> ToolResponse:
        """Auditoria do backend + trilha local desta sessão (§24, §27)."""
        backend: list[dict[str, Any]] = []
        warning = None
        try:
            backend = ds.get_audit_log(payload.page, payload.page_size)
        except CapabilityMissing as exc:
            warning = str(exc)
        return ToolResponse.success(
            "get_audit_log",
            {
                "backend_entries": backend,
                "local_entries": ctx.audit.tail(payload.page_size),
                "match_records": len(ctx.audit.match_records),
                "warning": warning,
            },
        )

    def get_matching_config(actor: Actor, payload: ConfigInput) -> ToolResponse:
        """Pesos e política em vigor. Preferimos a config remota; caímos no YAML local."""
        remote: dict[str, Any] | None = None
        try:
            if hasattr(ds, "get_config"):
                remote = ds.get_config(payload.key)
        except Exception as exc:  # noqa: BLE001
            remote = {"error": str(exc)}
        policy = ds.get_course_policy()
        return ToolResponse.success(
            "get_matching_config",
            {
                "weights_profile": ctx.weights.name,
                "weights": ctx.weights.as_dict(),
                "weights_sum": round(sum(ctx.weights.as_dict().values()), 6),
                "policy": policy.model_dump(mode="json"),
                "versions": ctx.refresh_versions().model_dump(mode="json"),
                "remote_config": remote,
                "candidate_pool": ctx.settings.candidate_pool_size,
                "scoring_pool": ctx.settings.scoring_pool_size,
                "explanation_pool": ctx.settings.explanation_pool_size,
            },
        )

    def list_notifications(actor: Actor, payload: EmptyInput) -> ToolResponse:
        return ToolResponse.success("list_notifications", ds.list_notifications())

    def mark_notification_read(actor: Actor, payload: NotificationInput) -> ToolResponse:
        if not hasattr(ds, "mark_notification_read"):
            raise CapabilityMissing(
                "mark_notification_read", "POST /api/notificacoes/{id}/lida"
            )
        ds.mark_notification_read(payload.notification_id)
        return ToolResponse.success("mark_notification_read", {"read": True})

    return [
        ToolSpec(
            name="list_unassigned_groups",
            description=(
                "Lista os grupos de TCC que ainda não possuem orientador, com status, número "
                "de integrantes e se o grupo está completo."
            ),
            handler=list_unassigned_groups,
            input_model=PeriodInput,
            action="view_all_matching",
            allowed_roles=PRIVILEGED,
        ),
        ToolSpec(
            name="get_course_capacity",
            description=(
                "Retorna a capacidade agregada do curso: vagas livres, carga total, déficit de "
                "capacidade, professores sobrecarregados e professores sem nenhuma orientação."
            ),
            handler=get_course_capacity,
            input_model=PeriodInput,
            action="view_all_matching",
            allowed_roles=PRIVILEGED,
        ),
        ToolSpec(
            name="get_matching_statistics",
            description=(
                "Retorna os KPIs do dashboard de coordenação: grupos sem orientador, "
                "professores com vagas, distribuição de status e pendências."
            ),
            handler=get_matching_statistics,
            input_model=PeriodInput,
            action="view_dashboard",
            allowed_roles=PRIVILEGED,
        ),
        ToolSpec(
            name="get_my_dashboard",
            description="Retorna os KPIs e atalhos do dashboard do usuário autenticado.",
            handler=get_my_dashboard,
            input_model=EmptyInput,
            action="view_own_profile",
            allowed_roles=ALL_AUTH,
        ),
        ToolSpec(
            name="simulate_matching",
            description=(
                "Simula a alocação global de todos os grupos sem orientador usando otimização "
                "bipartida com capacidade. Compara com um baseline guloso. NADA é persistido."
            ),
            handler=simulate_matching,
            input_model=SimulateInput,
            action="simulate_allocation",
            allowed_roles=PRIVILEGED,
            timeout_s=120.0,
            rate_limit_per_min=5,
        ),
        ToolSpec(
            name="run_global_allocation",
            description=(
                "Gera a proposta oficial de alocação global. O plano nasce em "
                "REVIEW_REQUIRED e cada par ainda precisa ser aprovado individualmente."
            ),
            handler=run_global_allocation,
            input_model=SimulateInput,
            action="execute_matching",
            allowed_roles=PRIVILEGED,
            idempotent=False,
            timeout_s=180.0,
            rate_limit_per_min=3,
        ),
        ToolSpec(
            name="get_audit_log",
            description=(
                "Retorna a trilha de auditoria: entradas do backend e os registros de matching "
                "desta sessão (constraints, scores, pesos, versões)."
            ),
            handler=get_audit_log,
            input_model=AuditInput,
            action="view_audit",
            allowed_roles=PRIVILEGED,
        ),
        ToolSpec(
            name="get_matching_config",
            description=(
                "Retorna a configuração vigente do matching: perfil e valores dos pesos, "
                "soma dos pesos, política do curso, versões e limites de pool."
            ),
            handler=get_matching_config,
            input_model=ConfigInput,
            action="view_all_matching",
            allowed_roles=PRIVILEGED,
        ),
        ToolSpec(
            name="list_notifications",
            description="Lista as notificações do usuário autenticado.",
            handler=list_notifications,
            input_model=EmptyInput,
            action="view_own_profile",
            allowed_roles=ALL_AUTH,
        ),
        ToolSpec(
            name="mark_notification_read",
            description="Marca uma notificação do usuário autenticado como lida.",
            handler=mark_notification_read,
            input_model=NotificationInput,
            action="view_own_profile",
            allowed_roles=ALL_AUTH,
            idempotent=False,
        ),
    ]
