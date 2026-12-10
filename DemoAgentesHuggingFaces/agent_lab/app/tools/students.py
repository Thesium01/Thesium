"""Tools de aluno e grupo. Espec. §4.1 (tools do Agent Aluno) e §16.

Endpoints OrientAI usados:
  * `get_student_profile`   → GET /api/alunos/{id} · GET /api/alunos/me
  * `get_group_profile`     → GET /api/grupos/{id} + GET /api/grupos/{id}/membros
  * `list_group_members`    → GET /api/grupos/{id}/membros
  * `update_student_profile`→ PUT /api/alunos/me/perfil  (campos semânticos: pendência nº 7)
  * `get_my_group`          → derivado de GET /api/grupos (pendência nº 6: falta /alunos/me/grupo)
"""

from __future__ import annotations

from pydantic import BaseModel, Field

from ..guardrails.authorization import assert_group_scope, assert_student_scope
from ..models.common import Actor, Role, ToolResponse
from .registry import EmptyInput, ToolContext, ToolSpec

STUDENT_ROLES = frozenset({Role.STUDENT, Role.COORDINATOR, Role.ADMIN, Role.SYSTEM})
ALL_AUTH = frozenset({Role.STUDENT, Role.PROFESSOR, Role.COORDINATOR, Role.ADMIN, Role.SYSTEM})


class StudentIdInput(BaseModel):
    student_id: str = Field(description="Identificador do aluno (GUID no OrientAI).")


class StudentSearchInput(BaseModel):
    busca: str = Field(
        default="",
        description=(
            "Nome do aluno ou título/tema do grupo. "
            "Vazio devolve todos. Um tema devolve os alunos daquele trabalho."
        ),
    )


class GroupIdInput(BaseModel):
    group_id: str = Field(description="Identificador do grupo de TCC (GUID no OrientAI).")


class UpdateStudentProfileInput(BaseModel):
    student_id: str = Field(description="Identificador do aluno.")
    interests: list[str] | None = Field(
        default=None, description="Áreas de interesse do aluno, ex.: ['machine learning']."
    )
    technologies: list[str] | None = Field(
        default=None, description="Tecnologias que o aluno domina ou quer usar."
    )
    technical_preference: float | None = Field(
        default=None, ge=0.0, le=1.0, description="Preferência por trabalho técnico, 0 a 1."
    )
    business_preference: float | None = Field(
        default=None, ge=0.0, le=1.0, description="Preferência por trabalho de negócio, 0 a 1."
    )
    registration: str | None = Field(default=None, description="Matrícula.")
    course: str | None = Field(default=None, description="Curso.")
    class_group: str | None = Field(default=None, description="Turma.")


def build_tools(ctx: ToolContext) -> list[ToolSpec]:
    ds = ctx.datasource

    def get_student_profile(actor: Actor, payload: StudentIdInput) -> dict:
        assert_student_scope(actor, payload.student_id)
        student = ds.get_student(payload.student_id)
        return student.model_dump(mode="json")

    def get_my_student_profile(actor: Actor, payload: EmptyInput) -> dict:
        if actor.student_id:
            return ds.get_student(actor.student_id).model_dump(mode="json")
        if hasattr(ds, "get_my_student"):
            return ds.get_my_student().model_dump(mode="json")
        raise ValueError("Ator não possui student_id e a fonte não suporta /alunos/me")

    def get_group_profile(actor: Actor, payload: GroupIdInput) -> dict:
        assert_group_scope(actor, payload.group_id)
        group = ds.get_group(payload.group_id)
        data = group.model_dump(mode="json")
        data["is_complete"] = group.is_complete
        data["has_advisor"] = group.has_advisor
        data["summary"] = group.summary()
        return data

    def get_my_group(actor: Actor, payload: EmptyInput) -> ToolResponse:
        """Sem `GET /alunos/me/grupo` no backend, resolvemos pelo claim ou varrendo grupos."""
        if actor.group_ids:
            group = ds.get_group(actor.group_ids[0])
            return ToolResponse.success("get_my_group", group.model_dump(mode="json"))
        if not actor.student_id:
            return ToolResponse.failure(
                "get_my_group", "NO_STUDENT_CONTEXT", "Ator sem student_id associado"
            )
        group = ds.get_group_for_student(actor.student_id)
        if group is None:
            return ToolResponse.failure(
                "get_my_group", "NOT_FOUND", "Aluno não pertence a nenhum grupo"
            )
        return ToolResponse.success("get_my_group", group.model_dump(mode="json"))

    def list_group_members(actor: Actor, payload: GroupIdInput) -> list[dict]:
        assert_group_scope(actor, payload.group_id)
        return [m.model_dump(mode="json") for m in ds.list_group_members(payload.group_id)]

    def list_groups(actor: Actor, payload: EmptyInput) -> list[dict]:
        groups = ds.list_groups()
        if actor.role is Role.STUDENT and actor.group_ids:
            groups = [g for g in groups if g.group_id in actor.group_ids]
        rows = []
        for group in groups:
            try:
                people = ds.list_group_members(group.group_id)
                names = [person.name for person in people if person.name]
            except Exception:  # noqa: BLE001
                names = []
            rows.append(
                {
                    "group_id": group.group_id,
                    "title": group.title,
                    "theme": group.theme,
                    "status": group.status,
                    "members": len(names) if names else len(group.member_ids),
                    "integrantes": names,
                    "advisor_id": group.advisor_id,
                    "has_advisor": group.has_advisor,
                    "is_complete": group.is_complete,
                    "period_id": group.period_id,
                }
            )
        return rows

    def find_student_placements(actor: Actor, payload: StudentSearchInput) -> dict:
        """Alunos e todos os grupos/temas. Não consulta professor."""
        import re

        groups_by_student: dict[str, list[dict]] = {}
        for group in ds.list_groups():
            for member_id in group.member_ids:
                groups_by_student.setdefault(member_id, []).append(
                    {
                        "group_id": group.group_id,
                        "title": group.title,
                        "theme": group.theme,
                        "status": group.status,
                    }
                )
        placed = [
            {
                "student_id": student.student_id,
                "name": student.name,
                "groups": groups_by_student.get(student.student_id, []),
            }
            for student in ds.list_students()
        ]
        query = (payload.busca or "").strip()
        if not query:
            return {"found": True, "students": placed}

        def fold(text: str) -> str:
            return re.sub(r"[^a-zà-ú0-9\s]", " ", (text or "").lower())

        folded = fold(query)
        tokens = [token for token in folded.split() if len(token) >= 3]
        hits = []
        for student in placed:
            name = fold(student["name"] or "")
            name_tokens = [token for token in name.split() if len(token) >= 3]
            if len(tokens) >= 2 and name_tokens and tokens[0] in name_tokens and tokens[-1] in name_tokens:
                hits.append(student)
            elif tokens and all(token in name for token in tokens):
                hits.append(student)
        if hits:
            return {"found": True, "busca": query, "students": hits}

        theme_tokens = [token for token in tokens if len(token) >= 4]
        matched_groups = []
        for group in ds.list_groups():
            blob = fold(f"{group.title} {group.theme}")
            if folded and len(folded) >= 8 and folded in blob:
                matched_groups.append(group)
                continue
            score = sum(len(token) for token in theme_tokens if token in blob)
            if score >= 8:
                matched_groups.append(group)
        if not matched_groups:
            return {"found": False, "busca": query, "students": [], "grupos": []}

        grupos = []
        for group in matched_groups:
            members = ds.list_group_members(group.group_id)
            grupos.append(
                {
                    "group_id": group.group_id,
                    "titulo": group.title,
                    "tema": group.theme,
                    "alunos": [
                        {"nome": member.name, "email": member.email}
                        for member in members
                    ],
                }
            )
        return {"found": True, "busca": query, "grupos": grupos, "students": []}

    def list_students(actor: Actor, payload: EmptyInput) -> list[dict]:
        return [
            {
                "student_id": s.student_id,
                "name": s.name,
                "registration": getattr(s, "registration", None),
                "course": getattr(s, "course", None),
            }
            for s in ds.list_students()
        ]

    def update_student_profile(actor: Actor, payload: UpdateStudentProfileInput) -> dict:
        assert_student_scope(actor, payload.student_id)
        updates = payload.model_dump(exclude_none=True, exclude={"student_id"})
        if not updates:
            raise ValueError("Nenhum campo informado para atualização")
        student = ds.update_student_profile(payload.student_id, updates)
        ctx.caches.profile_summaries.invalidate(f"student:{payload.student_id}")
        ctx.audit.log(
            actor,
            "update_student_profile",
            "Aluno",
            payload.student_id,
            fields=sorted(updates),
        )
        return student.model_dump(mode="json")

    return [
        ToolSpec(
            name="get_student_profile",
            description=(
                "Retorna o perfil de um aluno: nome, matrícula, curso, turma, interesses e "
                "preferência técnico/negócio. Aluno só consulta o próprio perfil."
            ),
            handler=get_student_profile,
            input_model=StudentIdInput,
            action="view_own_profile",
            allowed_roles=ALL_AUTH,
        ),
        ToolSpec(
            name="get_my_student_profile",
            description="Retorna o perfil do aluno autenticado (equivale a GET /alunos/me).",
            handler=get_my_student_profile,
            input_model=EmptyInput,
            action="view_own_profile",
            allowed_roles=STUDENT_ROLES,
        ),
        ToolSpec(
            name="get_group_profile",
            description=(
                "Retorna o perfil do grupo de TCC: título, tema, resumo, palavras-chave, "
                "status, integrantes, se está completo e se já possui orientador."
            ),
            handler=get_group_profile,
            input_model=GroupIdInput,
            action="view_own_profile",
            allowed_roles=ALL_AUTH,
        ),
        ToolSpec(
            name="get_my_group",
            description="Retorna o grupo de TCC do aluno autenticado.",
            handler=get_my_group,
            input_model=EmptyInput,
            action="view_own_profile",
            allowed_roles=STUDENT_ROLES,
        ),
        ToolSpec(
            name="list_group_members",
            description="Lista os integrantes de um grupo de TCC com nome e e-mail.",
            handler=list_group_members,
            input_model=GroupIdInput,
            action="view_own_profile",
            allowed_roles=ALL_AUTH,
        ),
        ToolSpec(
            name="update_student_profile",
            description=(
                "Atualiza o perfil do aluno (interesses, tecnologias, preferência técnico/"
                "negócio, matrícula, curso, turma). Não altera dados de matching nem ranking."
            ),
            handler=update_student_profile,
            input_model=UpdateStudentProfileInput,
            action="update_student_profile",
            allowed_roles=frozenset({Role.STUDENT, Role.ADMIN, Role.SYSTEM}),
            idempotent=False,
        ),
        ToolSpec(
            name="list_groups",
            description=(
                "Lista os grupos de TCC com título, tema, status, integrantes e se já "
                "possuem orientador."
            ),
            handler=list_groups,
            input_model=EmptyInput,
            action="view_own_profile",
            allowed_roles=frozenset({Role.COORDINATOR, Role.ADMIN, Role.SYSTEM, Role.STUDENT}),
        ),
        ToolSpec(
            name="list_students",
            description="Lista os alunos cadastrados (nome, matrícula, curso). Sem tema.",
            handler=list_students,
            input_model=EmptyInput,
            action="view_all_matching",
            allowed_roles=frozenset({Role.COORDINATOR, Role.ADMIN, Role.SYSTEM}),
        ),
        ToolSpec(
            name="find_student_placements",
            description=(
                "Acha alunos pelo nome ou pelo título/tema do grupo. "
                "Para 'alunos deste tema', passe o título ou o tema em busca. Não serve para professor."
            ),
            handler=find_student_placements,
            input_model=StudentSearchInput,
            action="view_all_matching",
            allowed_roles=frozenset({Role.COORDINATOR, Role.ADMIN, Role.SYSTEM}),
        ),
    ]
