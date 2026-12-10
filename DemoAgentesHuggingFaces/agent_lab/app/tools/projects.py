"""Tools de proposta/projeto e catálogo institucional.

Endpoints OrientAI usados:
  * `get_project`             → GET /api/propostas/{id}
  * `list_group_projects`     → GET /api/propostas/grupo/{grupoId}
  * `list_proposal_comments`  → GET /api/propostas/{id}/comentarios
  * `list_proposal_documents` → GET /api/propostas/{id}/documentos
  * `list_research_areas`     → GET /api/areas-pesquisa
  * `list_technologies`       → GET /api/tecnologias
  * `list_periods`            → GET /api/periodos
"""

from __future__ import annotations

from pydantic import BaseModel, Field

from ..backends.base import CapabilityMissing
from ..guardrails.authorization import assert_group_scope
from ..models.common import Actor, Role, ToolResponse
from .registry import EmptyInput, ToolContext, ToolSpec

ALL_AUTH = frozenset({Role.STUDENT, Role.PROFESSOR, Role.COORDINATOR, Role.ADMIN, Role.SYSTEM})


class ProjectIdInput(BaseModel):
    project_id: str = Field(description="Identificador da proposta de TCC (GUID no OrientAI).")


class GroupIdInput(BaseModel):
    group_id: str = Field(description="Identificador do grupo de TCC.")


def build_tools(ctx: ToolContext) -> list[ToolSpec]:
    ds = ctx.datasource

    def get_project(actor: Actor, payload: ProjectIdInput) -> dict:
        project = ds.get_project(payload.project_id)
        assert_group_scope(actor, project.group_id)
        data = project.model_dump(mode="json")
        data["submitted"] = project.submitted
        data["summary"] = project.summary()
        return data

    def list_group_projects(actor: Actor, payload: GroupIdInput) -> list[dict]:
        assert_group_scope(actor, payload.group_id)
        return [p.model_dump(mode="json") for p in ds.list_projects_by_group(payload.group_id)]

    def get_active_project(actor: Actor, payload: GroupIdInput) -> ToolResponse:
        """Proposta vigente do grupo: a de maior versão, preferindo as já submetidas."""
        assert_group_scope(actor, payload.group_id)
        projects = ds.list_projects_by_group(payload.group_id)
        if not projects:
            return ToolResponse.failure(
                "get_active_project", "NOT_FOUND", f"Grupo {payload.group_id} sem proposta"
            )
        ordered = sorted(projects, key=lambda p: (p.submitted, p.version), reverse=True)
        return ToolResponse.success("get_active_project", ordered[0].model_dump(mode="json"))

    def list_proposal_comments(actor: Actor, payload: ProjectIdInput) -> ToolResponse:
        project = ds.get_project(payload.project_id)
        assert_group_scope(actor, project.group_id)
        if not hasattr(ds, "list_proposal_comments"):
            raise CapabilityMissing(
                "list_proposal_comments", "GET /api/propostas/{id}/comentarios"
            )
        return ToolResponse.success(
            "list_proposal_comments", ds.list_proposal_comments(payload.project_id)
        )

    def list_proposal_documents(actor: Actor, payload: ProjectIdInput) -> ToolResponse:
        project = ds.get_project(payload.project_id)
        assert_group_scope(actor, project.group_id)
        if not hasattr(ds, "list_proposal_documents"):
            raise CapabilityMissing(
                "list_proposal_documents", "GET /api/propostas/{id}/documentos"
            )
        return ToolResponse.success(
            "list_proposal_documents", ds.list_proposal_documents(payload.project_id)
        )

    def list_research_areas(actor: Actor, payload: EmptyInput) -> list[str]:
        return ds.list_areas()

    def list_technologies(actor: Actor, payload: EmptyInput) -> list[str]:
        return ds.list_technologies()

    def list_periods(actor: Actor, payload: EmptyInput) -> list[dict]:
        return ds.list_periods()

    def list_courses(actor: Actor, payload: EmptyInput) -> list[dict]:
        if not hasattr(ds, "list_courses"):
            raise CapabilityMissing("list_courses", "GET /api/cursos")
        return ds.list_courses()

    def list_classes(actor: Actor, payload: EmptyInput) -> list[dict]:
        if not hasattr(ds, "list_classes"):
            raise CapabilityMissing("list_classes", "GET /api/turmas")
        return ds.list_classes()

    return [
        ToolSpec(
            name="get_project",
            description=(
                "Retorna a proposta de TCC: título, problema, objetivo, resumo, área "
                "principal, tecnologias, status e versão."
            ),
            handler=get_project,
            input_model=ProjectIdInput,
            action="view_own_profile",
            allowed_roles=ALL_AUTH,
        ),
        ToolSpec(
            name="list_group_projects",
            description="Lista todas as versões de proposta de um grupo de TCC.",
            handler=list_group_projects,
            input_model=GroupIdInput,
            action="view_own_profile",
            allowed_roles=ALL_AUTH,
        ),
        ToolSpec(
            name="get_active_project",
            description=(
                "Retorna a proposta vigente do grupo (maior versão, priorizando submetidas). "
                "É a entrada do matching quando existe proposta formal."
            ),
            handler=get_active_project,
            input_model=GroupIdInput,
            action="view_own_profile",
            allowed_roles=ALL_AUTH,
        ),
        ToolSpec(
            name="list_proposal_comments",
            description="Lista os comentários do orientador/coordenação numa proposta.",
            handler=list_proposal_comments,
            input_model=ProjectIdInput,
            action="view_own_profile",
            allowed_roles=ALL_AUTH,
        ),
        ToolSpec(
            name="list_proposal_documents",
            description="Lista os documentos anexados a uma proposta (nome, tipo, tamanho).",
            handler=list_proposal_documents,
            input_model=ProjectIdInput,
            action="view_own_profile",
            allowed_roles=ALL_AUTH,
        ),
        ToolSpec(
            name="list_research_areas",
            description="Lista o catálogo de áreas de pesquisa cadastradas na instituição.",
            handler=list_research_areas,
            input_model=EmptyInput,
            action="view_own_profile",
            allowed_roles=ALL_AUTH,
        ),
        ToolSpec(
            name="list_technologies",
            description="Lista o catálogo de tecnologias cadastradas na instituição.",
            handler=list_technologies,
            input_model=EmptyInput,
            action="view_own_profile",
            allowed_roles=ALL_AUTH,
        ),
        ToolSpec(
            name="list_periods",
            description="Lista os períodos letivos e seus status (Aberto/Encerrado).",
            handler=list_periods,
            input_model=EmptyInput,
            action="view_own_profile",
            allowed_roles=ALL_AUTH,
        ),
        ToolSpec(
            name="list_courses",
            description="Lista os cursos cadastrados na instituição.",
            handler=list_courses,
            input_model=EmptyInput,
            action="view_own_profile",
            allowed_roles=ALL_AUTH,
        ),
        ToolSpec(
            name="list_classes",
            description="Lista as turmas cadastradas na instituição.",
            handler=list_classes,
            input_model=EmptyInput,
            action="view_own_profile",
            allowed_roles=ALL_AUTH,
        ),
    ]
