"""Fonte de dados mock em JSON. Espec. §56.17 (criar dados mock) e §20 (custo mínimo)."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from ..config import DATA_DIR, get_policy_defaults
from ..models.match import Assignment
from ..models.professor import AvailabilityProfile, ProfessorProfile
from ..models.project import CoursePolicy, ProjectProfile
from ..models.student import GroupProfile, StudentProfile
from .base import CapabilityMissing, DataSource, NotFound


def _load(path: Path) -> list[dict[str, Any]]:
    if not path.exists():
        return []
    with path.open("r", encoding="utf-8") as handle:
        return json.load(handle)


class MockDataSource(DataSource):
    """Lê `data/*.json`. Escrita é in-memory — a POC não substitui o backend real."""

    name = "mock"

    def __init__(self, data_dir: Path | None = None) -> None:
        self.data_dir = data_dir or DATA_DIR
        self._students = {
            s["student_id"]: StudentProfile(**s) for s in _load(self.data_dir / "students.json")
        }
        self._groups = {
            g["group_id"]: GroupProfile(**g) for g in _load(self.data_dir / "groups.json")
        }
        self._projects = {
            p["project_id"]: ProjectProfile(**p) for p in _load(self.data_dir / "projects.json")
        }
        self._professors: dict[str, ProfessorProfile] = {}
        for raw in _load(self.data_dir / "professors.json"):
            professor = ProfessorProfile(**raw)
            if professor.availability is None:
                professor = professor.model_copy(
                    update={
                        "availability": AvailabilityProfile(
                            professor_id=professor.professor_id, capacity=0
                        )
                    }
                )
            self._professors[professor.professor_id] = professor
        self._assignments: dict[str, Assignment] = {}
        self._policy_defaults = get_policy_defaults()

    # --- alunos e grupos ---

    def get_student(self, student_id: str) -> StudentProfile:
        try:
            return self._students[student_id]
        except KeyError as exc:
            raise NotFound(f"Aluno '{student_id}' não encontrado") from exc

    def list_students(self) -> list[StudentProfile]:
        return list(self._students.values())

    def get_group(self, group_id: str) -> GroupProfile:
        try:
            return self._groups[group_id]
        except KeyError as exc:
            raise NotFound(f"Grupo '{group_id}' não encontrado") from exc

    def list_groups(self) -> list[GroupProfile]:
        return list(self._groups.values())

    def list_group_members(self, group_id: str) -> list[StudentProfile]:
        group = self.get_group(group_id)
        return [self._students[m] for m in group.member_ids if m in self._students]

    # --- propostas ---

    def get_project(self, project_id: str) -> ProjectProfile:
        try:
            return self._projects[project_id]
        except KeyError as exc:
            raise NotFound(f"Proposta '{project_id}' não encontrada") from exc

    def list_projects_by_group(self, group_id: str) -> list[ProjectProfile]:
        return [p for p in self._projects.values() if p.group_id == group_id]

    # --- professores ---

    def get_professor(self, professor_id: str) -> ProfessorProfile:
        try:
            return self._professors[professor_id]
        except KeyError as exc:
            raise NotFound(f"Professor '{professor_id}' não encontrado") from exc

    def list_professors(
        self,
        *,
        com_vagas: bool | None = None,
        area: str | None = None,
        tecnologia: str | None = None,
        busca: str | None = None,
    ) -> list[ProfessorProfile]:
        result = list(self._professors.values())
        if com_vagas:
            result = [
                professor
                for professor in result
                if professor.availability and professor.availability.free_slots > 0
            ]
        if area:
            needle = area.lower()
            result = [
                professor
                for professor in result
                if any(needle in item.lower() for item in professor.research_areas)
            ]
        if tecnologia:
            needle = tecnologia.lower()
            result = [
                professor
                for professor in result
                if any(needle in item.lower() for item in professor.technologies)
            ]
        if busca:
            needle = busca.lower()
            result = [
                professor
                for professor in result
                if needle in " ".join(
                    [professor.name, *(professor.research_areas), *(professor.technologies), *(professor.keywords)]
                ).lower()
            ]
        return result

    def get_availability(self, professor_id: str) -> AvailabilityProfile:
        professor = self.get_professor(professor_id)
        if professor.availability is None:
            return AvailabilityProfile(professor_id=professor_id, capacity=0)
        return professor.availability

    # --- políticas e catálogo ---

    def get_course_policy(self, course_id: str | None = None) -> CoursePolicy:
        return CoursePolicy(course_id=course_id or "default", **self._policy_defaults)

    def list_areas(self) -> list[str]:
        areas: set[str] = set()
        for professor in self._professors.values():
            areas.update(professor.research_areas)
        for project in self._projects.values():
            if project.main_area:
                areas.add(project.main_area)
        return sorted(areas)

    def list_technologies(self) -> list[str]:
        techs: set[str] = set()
        for professor in self._professors.values():
            techs.update(professor.technologies)
        for group in self._groups.values():
            techs.update(group.technologies)
        return sorted(techs)

    def list_periods(self) -> list[dict[str, Any]]:
        periods = {g.period_id for g in self._groups.values() if g.period_id}
        return [{"id": p, "nome": p, "status": "Aberto"} for p in sorted(periods)]

    # --- escrita ---

    def persist_assignment(self, assignment: Assignment) -> Assignment:
        self._assignments[assignment.assignment_id] = assignment
        group = self._groups.get(assignment.group_id)
        if group is not None and assignment.state.value == "ASSIGNED":
            self._groups[assignment.group_id] = group.model_copy(
                update={"advisor_id": assignment.professor_id, "status": "Orientado"}
            )
        return assignment

    def list_assignments(self) -> list[Assignment]:
        return list(self._assignments.values())

    def update_professor_preferences(
        self, professor_id: str, payload: dict[str, Any]
    ) -> ProfessorProfile:
        professor = self.get_professor(professor_id)
        allowed = {
            "keywords",
            "interests",
            "preferred_project_types",
            "methodologies",
            "technical_orientation",
            "business_orientation",
            "biography",
        }
        updates = {k: v for k, v in payload.items() if k in allowed}
        updated = professor.model_copy(update=updates)
        self._professors[professor_id] = updated
        return updated

    def update_student_profile(self, student_id: str, payload: dict[str, Any]) -> StudentProfile:
        student = self.get_student(student_id)
        allowed = {
            "interests",
            "technologies",
            "technical_preference",
            "business_preference",
            "registration",
            "course",
            "class_group",
        }
        updates = {k: v for k, v in payload.items() if k in allowed}
        updated = student.model_copy(update=updates)
        self._students[student_id] = updated
        return updated

    # --- gestão ---

    def get_dashboard(self, period_id: str | None = None) -> dict[str, Any]:
        groups = self.list_groups()
        unassigned = [g for g in groups if not g.has_advisor]
        available = self.list_available_professors()
        return {
            "kpis": [
                {"chave": "grupos_sem_orientador", "rotulo": "Grupos sem orientador", "valor": len(unassigned)},
                {"chave": "professores_com_vagas", "rotulo": "Professores com vagas", "valor": len(available)},
                {"chave": "total_grupos", "rotulo": "Total de grupos", "valor": len(groups)},
            ],
            "distribuicaoStatus": [
                {"rotulo": status, "valor": sum(1 for g in groups if g.status == status)}
                for status in sorted({g.status for g in groups})
            ],
            "pendencias": [
                {
                    "tipo": "GRUPO_SEM_ORIENTADOR",
                    "titulo": g.title,
                    "descricao": f"Grupo {g.group_id} aguardando orientador",
                    "grupoId": g.group_id,
                }
                for g in unassigned
            ],
            "periodoId": period_id,
            "fonte": "mock",
        }

    def get_audit_log(self, page: int = 1, page_size: int = 25) -> list[dict[str, Any]]:
        return []

    def list_notifications(self) -> list[dict[str, Any]]:
        return []

    def get_backend_suggestions(self, group_id: str) -> list[dict[str, Any]]:
        raise CapabilityMissing(
            "get_backend_suggestions",
            "GET /api/matches/grupos/{grupoId}",
            "A fonte mock não persiste sugestões do backend; use o motor local de matching.",
        )
