"""Tools de professor. Espec. §4.2 (tools do Agent Professor).

Endpoints OrientAI usados:
  * `get_professor_profile`             → GET /api/professores/{id} · GET /api/professores/me
  * `list_professors`                   → GET /api/professores
  * `get_professor_availability`         → derivado de VagasDisponiveis/AceitaOrientacao
  * `get_professor_current_orientations` → derivado de GET /api/grupos (pendência nº 2)
  * `update_professor_preferences`       → PUT /api/professores/me/perfil (pendência nº 8)
"""

from __future__ import annotations

from pydantic import BaseModel, Field

from ..guardrails.authorization import PRIVILEGED, assert_professor_scope
from ..models.common import Actor, Role, ToolResponse
from .registry import EmptyInput, ToolContext, ToolSpec

ALL_AUTH = frozenset({Role.STUDENT, Role.PROFESSOR, Role.COORDINATOR, Role.ADMIN, Role.SYSTEM})
PROFESSOR_SELF = frozenset({Role.PROFESSOR, Role.COORDINATOR, Role.ADMIN, Role.SYSTEM})

# Campos que um aluno não deve ver no perfil de terceiros (§26: "ver perfil de terceiros: não").
SENSITIVE_FIELDS = {"availability", "experience_years"}


class ProfessorIdInput(BaseModel):
    professor_id: str = Field(description="Identificador do professor (GUID no OrientAI).")


class ListProfessorsInput(BaseModel):
    com_vagas: bool | None = Field(default=None, description="Se verdadeiro, só quem tem vaga.")
    area: str | None = Field(default=None, description="Filtro por área de pesquisa.")
    tecnologia: str | None = Field(default=None, description="Filtro por tecnologia.")
    busca: str | None = Field(default=None, description="Busca livre no nome, bio ou competências.")


class UpdatePreferencesInput(BaseModel):
    professor_id: str = Field(description="Identificador do professor.")
    keywords: list[str] | None = Field(default=None, description="Palavras-chave do perfil.")
    interests: list[str] | None = Field(default=None, description="Temas de interesse.")
    methodologies: list[str] | None = Field(
        default=None, description="Metodologias preferidas, ex.: ['design science', 'survey']."
    )
    preferred_project_types: list[str] | None = Field(
        default=None, description="Tipos de projeto preferidos, ex.: ['plataforma web', 'estudo de caso']."
    )
    technical_orientation: float | None = Field(
        default=None, ge=0.0, le=1.0, description="Inclinação para orientação técnica, 0 a 1."
    )
    business_orientation: float | None = Field(
        default=None, ge=0.0, le=1.0, description="Inclinação para orientação de negócio, 0 a 1."
    )
    biography: str | None = Field(default=None, max_length=2000, description="Biografia.")
    accepts_orientation: bool | None = Field(
        default=None, description="Se aceita novas orientações neste período."
    )


def build_tools(ctx: ToolContext) -> list[ToolSpec]:
    ds = ctx.datasource

    def get_professor_profile(actor: Actor, payload: ProfessorIdInput) -> dict:
        professor = ds.get_professor(payload.professor_id)
        data = professor.model_dump(mode="json")
        data["summary"] = professor.summary()
        if actor.role not in PRIVILEGED and actor.professor_id != payload.professor_id:
            for field_name in SENSITIVE_FIELDS:
                data.pop(field_name, None)
        return data

    def get_my_professor_profile(actor: Actor, payload: EmptyInput) -> dict:
        if actor.professor_id:
            professor = ds.get_professor(actor.professor_id)
        elif hasattr(ds, "get_my_professor"):
            professor = ds.get_my_professor()
        else:
            raise ValueError("Ator não possui professor_id e a fonte não suporta /professores/me")
        data = professor.model_dump(mode="json")
        data["summary"] = professor.summary()
        return data

    def list_professors(actor: Actor, payload: ListProfessorsInput) -> list[dict]:
        result = []
        for professor in ds.list_professors(
            com_vagas=payload.com_vagas,
            area=payload.area,
            tecnologia=payload.tecnologia,
            busca=payload.busca,
        ):
            data = professor.model_dump(mode="json")
            if actor.role not in PRIVILEGED:
                for field_name in SENSITIVE_FIELDS:
                    data.pop(field_name, None)
            result.append(data)
        return result

    def get_professor_availability(actor: Actor, payload: ProfessorIdInput) -> dict:
        assert_professor_scope(actor, payload.professor_id)
        availability = ds.get_availability(payload.professor_id)
        data = availability.model_dump(mode="json")
        data["free_slots"] = availability.free_slots
        data["capacity_reached"] = availability.capacity_reached
        return data

    def get_professor_current_orientations(actor: Actor, payload: ProfessorIdInput) -> list[dict]:
        assert_professor_scope(actor, payload.professor_id)
        groups = ds.list_current_orientations(payload.professor_id)
        return [
            {
                "group_id": g.group_id,
                "title": g.title,
                "theme": g.theme,
                "status": g.status,
                "members": len(g.member_ids),
            }
            for g in groups
        ]

    def update_professor_preferences(actor: Actor, payload: UpdatePreferencesInput) -> dict:
        assert_professor_scope(actor, payload.professor_id)
        updates = payload.model_dump(exclude_none=True, exclude={"professor_id"})
        if not updates:
            raise ValueError("Nenhuma preferência informada")
        professor = ds.update_professor_preferences(payload.professor_id, updates)
        ctx.caches.invalidate_professor(payload.professor_id)
        ctx.audit.log(
            actor,
            "update_professor_preferences",
            "Professor",
            payload.professor_id,
            fields=sorted(updates),
        )
        return professor.model_dump(mode="json")

    def list_available_professors(actor: Actor, payload: EmptyInput) -> ToolResponse:
        """Sem `GET /professores?comVagas=true`, o filtro é feito em memória (pendência nº 3)."""
        professors = ds.list_available_professors()
        return ToolResponse.success(
            "list_available_professors",
            [
                {
                    "professor_id": p.professor_id,
                    "name": p.name,
                    "research_areas": p.research_areas,
                    "free_slots": p.availability.free_slots if p.availability else 0,
                    "current_orientations": (
                        p.availability.current_orientations if p.availability else 0
                    ),
                }
                for p in professors
            ],
        )

    return [
        ToolSpec(
            name="get_professor_profile",
            description=(
                "Retorna o perfil de um professor orientador: biografia, áreas de pesquisa, "
                "tecnologias, palavras-chave e resumo. Campos de disponibilidade só para "
                "o próprio professor e para coordenação."
            ),
            handler=get_professor_profile,
            input_model=ProfessorIdInput,
            action="view_third_party_profile",
            allowed_roles=ALL_AUTH,
        ),
        ToolSpec(
            name="get_my_professor_profile",
            description="Retorna o perfil do professor autenticado (GET /professores/me).",
            handler=get_my_professor_profile,
            input_model=EmptyInput,
            action="view_own_profile",
            allowed_roles=PROFESSOR_SELF,
        ),
        ToolSpec(
            name="list_professors",
            description=(
                "Lista professores, com filtro opcional por vaga, área, tecnologia ou nome."
            ),
            handler=list_professors,
            input_model=ListProfessorsInput,
            action="view_third_party_profile",
            allowed_roles=ALL_AUTH,
        ),
        ToolSpec(
            name="get_professor_availability",
            description=(
                "Retorna a disponibilidade estruturada do professor: capacidade, orientações "
                "em andamento, vagas livres e se aceita orientação. Dado factual, não opinião."
            ),
            handler=get_professor_availability,
            input_model=ProfessorIdInput,
            action="view_own_profile",
            allowed_roles=PROFESSOR_SELF,
        ),
        ToolSpec(
            name="get_professor_current_orientations",
            description="Lista os grupos que o professor orienta atualmente.",
            handler=get_professor_current_orientations,
            input_model=ProfessorIdInput,
            action="view_own_profile",
            allowed_roles=PROFESSOR_SELF,
        ),
        ToolSpec(
            name="list_available_professors",
            description=(
                "Lista professores elegíveis a receber novas orientações (ativos, aceitando "
                "orientação e com vaga)."
            ),
            handler=list_available_professors,
            input_model=EmptyInput,
            action="view_all_matching",
            allowed_roles=PRIVILEGED,
        ),
        ToolSpec(
            name="update_professor_preferences",
            description=(
                "Atualiza preferências do professor (palavras-chave, interesses, metodologias, "
                "tipos de projeto, inclinação técnica/negócio, biografia, aceita orientação). "
                "Não altera ranking nem dados de outros professores."
            ),
            handler=update_professor_preferences,
            input_model=UpdatePreferencesInput,
            action="update_professor_preferences",
            allowed_roles=frozenset({Role.PROFESSOR, Role.ADMIN, Role.SYSTEM}),
            idempotent=False,
        ),
    ]
