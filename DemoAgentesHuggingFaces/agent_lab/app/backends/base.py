"""Interface de fonte de dados. Espec. §41 (fonte da verdade é DB/API institucional).

O LLM nunca é fonte de dados. Toda informação factual entra na pipeline por aqui.
Duas implementações: `MockDataSource` (JSON local, POC offline) e
`OrientAiApiDataSource` (HTTP contra a API .NET do OrientAI).

Métodos que o backend OrientAI ainda **não** suporta levantam `CapabilityMissing`, que é
convertida em `ToolResponse.failure(code="CAPABILITY_MISSING")` pelas tools. É assim que a
lista de pendências de endpoints se mantém verificável em runtime, e não só no documento.
"""

from __future__ import annotations

from abc import ABC, abstractmethod
from typing import Any

from ..models.match import Assignment
from ..models.professor import AvailabilityProfile, ProfessorProfile
from ..models.project import CoursePolicy, ProjectProfile
from ..models.student import GroupProfile, StudentProfile


class DataSourceError(RuntimeError):
    pass


class NotFound(DataSourceError):
    pass


class CapabilityMissing(DataSourceError):
    """A capacidade não existe no backend atual.

    `endpoint` documenta o endpoint que precisaria ser criado — é a ligação direta entre o
    código e `PENDENCIAS_ENDPOINTS_BACKEND.md`.
    """

    def __init__(self, capability: str, endpoint: str, detail: str = "") -> None:
        self.capability = capability
        self.endpoint = endpoint
        super().__init__(
            f"Capacidade '{capability}' indisponível no backend. "
            f"Endpoint necessário: {endpoint}. {detail}".strip()
        )


class DataSource(ABC):
    """Contrato de leitura/escrita de fatos."""

    name: str = "abstract"

    # --- alunos e grupos ---

    @abstractmethod
    def get_student(self, student_id: str) -> StudentProfile: ...

    @abstractmethod
    def list_students(self) -> list[StudentProfile]: ...

    @abstractmethod
    def get_group(self, group_id: str) -> GroupProfile: ...

    @abstractmethod
    def list_groups(self) -> list[GroupProfile]: ...

    @abstractmethod
    def list_group_members(self, group_id: str) -> list[StudentProfile]: ...

    def get_group_for_student(self, student_id: str) -> GroupProfile | None:
        """Default: varre os grupos. Ineficiente; ver pendência `GET /alunos/me/grupo`."""
        for group in self.list_groups():
            if student_id in group.member_ids:
                return group
        return None

    def list_unassigned_groups(self) -> list[GroupProfile]:
        return [g for g in self.list_groups() if not g.has_advisor]

    # --- propostas ---

    @abstractmethod
    def get_project(self, project_id: str) -> ProjectProfile: ...

    @abstractmethod
    def list_projects_by_group(self, group_id: str) -> list[ProjectProfile]: ...

    # --- professores ---

    @abstractmethod
    def get_professor(self, professor_id: str) -> ProfessorProfile: ...

    @abstractmethod
    def list_professors(
        self,
        *,
        com_vagas: bool | None = None,
        area: str | None = None,
        tecnologia: str | None = None,
        busca: str | None = None,
    ) -> list[ProfessorProfile]: ...

    @abstractmethod
    def get_availability(self, professor_id: str) -> AvailabilityProfile: ...

    def list_available_professors(self) -> list[ProfessorProfile]:
        result = []
        for professor in self.list_professors():
            availability = professor.availability or self.get_availability(professor.professor_id)
            if availability.active and availability.accepts_orientation and not availability.capacity_reached:
                result.append(professor)
        return result

    def list_current_orientations(self, professor_id: str) -> list[GroupProfile]:
        """Default derivado de `list_groups`. Ver pendência `GET /professores/{id}/orientacoes`."""
        return [g for g in self.list_groups() if g.advisor_id == professor_id]

    # --- políticas e catálogo ---

    @abstractmethod
    def get_course_policy(self, course_id: str | None = None) -> CoursePolicy: ...

    def list_areas(self) -> list[str]:
        return []

    def list_technologies(self) -> list[str]:
        return []

    def list_periods(self) -> list[dict[str, Any]]:
        return []

    # --- escrita (sempre sujeita a guardrails de autorização) ---

    def persist_assignment(self, assignment: Assignment) -> Assignment:
        raise CapabilityMissing(
            "persist_assignment",
            "POST /api/matches/{sugestaoId}/aprovar (exige sugestão persistida no backend)",
        )

    def update_professor_preferences(
        self, professor_id: str, payload: dict[str, Any]
    ) -> ProfessorProfile:
        raise CapabilityMissing(
            "update_professor_preferences", "PUT /api/professores/me/perfil"
        )

    def update_student_profile(self, student_id: str, payload: dict[str, Any]) -> StudentProfile:
        raise CapabilityMissing("update_student_profile", "PUT /api/alunos/me/perfil")

    # --- observabilidade / gestão ---

    def get_dashboard(self, period_id: str | None = None) -> dict[str, Any]:
        raise CapabilityMissing("get_dashboard", "GET /api/dashboard/coordenador")

    def get_audit_log(self, page: int = 1, page_size: int = 25) -> list[dict[str, Any]]:
        raise CapabilityMissing("get_audit_log", "GET /api/admin/auditoria")

    def list_notifications(self) -> list[dict[str, Any]]:
        raise CapabilityMissing("list_notifications", "GET /api/notificacoes")

    def get_backend_suggestions(self, group_id: str) -> list[dict[str, Any]]:
        raise CapabilityMissing(
            "get_backend_suggestions", "GET /api/matches/grupos/{grupoId}"
        )
