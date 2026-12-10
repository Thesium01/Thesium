"""StudentProfileSkill e ProfessorProfileSkill. Espec. §15.

Composição do §15 para o aluno:
    get profile + get project + retrieve course rules + normalize data
"""

from __future__ import annotations

from typing import Any

from pydantic import BaseModel, Field

from ..models.common import Actor, Evidence, KnowledgeDomain, Role
from ..models.professor import ProfessorProfile
from ..models.project import ProjectProfile
from ..models.student import GroupProfile, StudentProfile
from ..rag.metadata import build_filters
from .base import PreconditionFailed, Skill, SkillResult, SkillSpec


class StudentContextInput(BaseModel):
    student_id: str | None = Field(default=None, description="Aluno; default é o autenticado.")
    group_id: str | None = Field(default=None, description="Grupo; default é o do aluno.")
    include_rules: bool = Field(default=True, description="Recuperar regras de TCC aplicáveis.")


class StudentContextOutput(BaseModel):
    student: StudentProfile | None = None
    group: GroupProfile | None = None
    project: ProjectProfile | None = None
    members: list[StudentProfile] = Field(default_factory=list)
    rules_evidence: list[Evidence] = Field(default_factory=list)
    readiness: dict[str, Any] = Field(default_factory=dict)


class StudentProfileSkill(Skill[StudentContextInput, StudentContextOutput]):
    """Consolida o contexto do aluno/grupo num único payload normalizado (§18.3, §18.4)."""

    spec = SkillSpec(
        name="student_profile",
        description=(
            "Monta o contexto completo do aluno: perfil, grupo, proposta vigente, integrantes, "
            "regras de TCC aplicáveis e um diagnóstico de prontidão para o matching."
        ),
        input_schema="StudentContextInput(student_id?, group_id?, include_rules)",
        output_schema="StudentContextOutput(student, group, project, members, rules_evidence, readiness)",
        preconditions=("aluno autenticado ou student_id informado",),
        tools=(
            "get_student_profile",
            "get_my_student_profile",
            "get_my_group",
            "get_group_profile",
            "get_active_project",
            "list_group_members",
            "search_student_knowledge",
        ),
        permissions=(Role.STUDENT, Role.COORDINATOR, Role.ADMIN, Role.SYSTEM),
        action="view_own_profile",
    )

    def execute(
        self, actor: Actor, payload: StudentContextInput, result: SkillResult[StudentContextOutput]
    ) -> StudentContextOutput:
        student_id = payload.student_id or actor.student_id
        student: StudentProfile | None = None
        if student_id:
            data = self.try_call(actor, result, "get_student_profile", student_id=student_id)
            if data:
                student = StudentProfile(
                    **{k: v for k, v in data.items() if k in StudentProfile.model_fields}
                )
        else:
            data = self.try_call(actor, result, "get_my_student_profile")
            if data:
                student = StudentProfile(
                    **{k: v for k, v in data.items() if k in StudentProfile.model_fields}
                )

        group: GroupProfile | None = None
        group_id = payload.group_id or (actor.group_ids[0] if actor.group_ids else None)
        if group_id:
            data = self.call(actor, result, "get_group_profile", group_id=group_id)
            group = GroupProfile(
                **{k: v for k, v in data.items() if k in GroupProfile.model_fields}
            )
        else:
            data = self.try_call(actor, result, "get_my_group")
            if data:
                group = GroupProfile(
                    **{k: v for k, v in data.items() if k in GroupProfile.model_fields}
                )

        if group is None and student is None:
            raise PreconditionFailed("Não foi possível resolver nem o aluno nem o grupo.")

        project: ProjectProfile | None = None
        members: list[StudentProfile] = []
        if group is not None:
            project_data = self.try_call(
                actor, result, "get_active_project", group_id=group.group_id
            )
            if project_data:
                project = ProjectProfile(
                    **{k: v for k, v in project_data.items() if k in ProjectProfile.model_fields}
                )
            members_data = self.try_call(
                actor, result, "list_group_members", group_id=group.group_id
            ) or []
            members = [
                StudentProfile(**{k: v for k, v in m.items() if k in StudentProfile.model_fields})
                for m in members_data
            ]

        rules_evidence: list[Evidence] = []
        if payload.include_rules:
            filters = build_filters(
                actor.access_level, domain=KnowledgeDomain.STUDENT, course_id=actor.course_id
            )
            retrieval = self.context.retriever.multi_step(
                [
                    "requisitos para submissão da proposta de TCC",
                    "prazos e etapas do TCC",
                    "regras de formação de grupo de TCC",
                ],
                filters,
                top_k=4,
            )
            result.used_tools.append("search_student_knowledge")
            rules_evidence = self.context.retriever.to_evidence(retrieval)

        policy = self.context.datasource.get_course_policy(
            group.course_id if group else (student.course_id if student else None)
        )
        readiness = self._assess_readiness(group, project, policy)

        return StudentContextOutput(
            student=student,
            group=group,
            project=project,
            members=members,
            rules_evidence=rules_evidence,
            readiness=readiness,
        )

    @staticmethod
    def _assess_readiness(
        group: GroupProfile | None, project: ProjectProfile | None, policy: Any
    ) -> dict[str, Any]:
        """Diagnóstico determinístico: o que falta para o grupo entrar no matching (§4.1)."""
        blockers: list[str] = []
        if group is None:
            return {"ready": False, "blockers": ["Aluno não pertence a nenhum grupo de TCC."]}
        if group.has_advisor:
            blockers.append("Grupo já possui orientador; matching não se aplica.")
        if len(group.member_ids) < policy.min_group_members:
            blockers.append(
                f"Grupo incompleto: {len(group.member_ids)}/{policy.min_group_members} integrantes."
            )
        if len(group.member_ids) > policy.max_group_members:
            blockers.append(f"Grupo excede o máximo de {policy.max_group_members} integrantes.")
        if not group.theme.strip():
            blockers.append("Tema do grupo não informado.")
        if not group.abstract.strip():
            blockers.append("Resumo do grupo não informado.")
        if project is None:
            blockers.append("Nenhuma proposta cadastrada.")
        elif policy.require_submitted_proposal and not project.submitted:
            blockers.append("Proposta ainda em rascunho; é necessário enviá-la.")
        if project is not None and not project.technologies:
            blockers.append(
                "Proposta sem tecnologias informadas — reduz a qualidade do score técnico."
            )
        return {"ready": not blockers, "blockers": blockers}


class ProfessorContextInput(BaseModel):
    professor_id: str | None = Field(default=None, description="Professor; default é o autenticado.")
    include_rules: bool = Field(default=True, description="Recuperar regras de orientação.")


class ProfessorContextOutput(BaseModel):
    professor: ProfessorProfile | None = None
    availability: dict[str, Any] = Field(default_factory=dict)
    current_orientations: list[dict[str, Any]] = Field(default_factory=list)
    rules_evidence: list[Evidence] = Field(default_factory=list)
    capacity_signal: dict[str, Any] = Field(default_factory=dict)


class ProfessorProfileSkill(Skill[ProfessorContextInput, ProfessorContextOutput]):
    spec = SkillSpec(
        name="professor_profile",
        description=(
            "Monta o contexto do professor: perfil, disponibilidade, orientações em andamento, "
            "regras de orientação aplicáveis e sinal de capacidade."
        ),
        input_schema="ProfessorContextInput(professor_id?, include_rules)",
        output_schema=(
            "ProfessorContextOutput(professor, availability, current_orientations, "
            "rules_evidence, capacity_signal)"
        ),
        preconditions=("professor autenticado ou professor_id informado",),
        tools=(
            "get_professor_profile",
            "get_my_professor_profile",
            "get_professor_availability",
            "get_professor_current_orientations",
            "search_professor_knowledge",
        ),
        permissions=(Role.PROFESSOR, Role.COORDINATOR, Role.ADMIN, Role.SYSTEM),
        action="view_own_profile",
    )

    def execute(
        self,
        actor: Actor,
        payload: ProfessorContextInput,
        result: SkillResult[ProfessorContextOutput],
    ) -> ProfessorContextOutput:
        professor_id = payload.professor_id or actor.professor_id
        if professor_id:
            data = self.call(actor, result, "get_professor_profile", professor_id=professor_id)
        else:
            data = self.call(actor, result, "get_my_professor_profile")
            professor_id = data.get("professor_id")
        if not professor_id:
            raise PreconditionFailed("Não foi possível resolver o professor.")

        professor = ProfessorProfile(
            **{k: v for k, v in data.items() if k in ProfessorProfile.model_fields}
        )
        availability = (
            self.try_call(actor, result, "get_professor_availability", professor_id=professor_id)
            or {}
        )
        orientations = (
            self.try_call(
                actor, result, "get_professor_current_orientations", professor_id=professor_id
            )
            or []
        )

        rules_evidence: list[Evidence] = []
        if payload.include_rules:
            filters = build_filters(
                actor.access_level, domain=KnowledgeDomain.PROFESSOR, course_id=actor.course_id
            )
            retrieval = self.context.retriever.multi_step(
                [
                    "limite de orientações por professor",
                    "procedimentos de aceite de orientação",
                    "responsabilidades do orientador de TCC",
                ],
                filters,
                top_k=4,
            )
            result.used_tools.append("search_professor_knowledge")
            rules_evidence = self.context.retriever.to_evidence(retrieval)

        policy = self.context.datasource.get_course_policy()
        free = int(availability.get("free_slots", 0))
        current = int(availability.get("current_orientations", len(orientations)))
        capacity_signal = {
            "free_slots": free,
            "current_orientations": current,
            "institutional_limit": policy.max_orientations_per_professor,
            "at_institutional_limit": current >= policy.max_orientations_per_professor,
            "can_accept_more": free > 0 and bool(availability.get("accepts_orientation", True)),
        }

        return ProfessorContextOutput(
            professor=professor,
            availability=availability,
            current_orientations=orientations,
            rules_evidence=rules_evidence,
            capacity_signal=capacity_signal,
        )
