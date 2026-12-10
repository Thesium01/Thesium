"""Proposta/projeto de TCC e política de curso.

Espec. §11 (ProjectProfile / CoursePolicy). Mapeia `Proposta` do OrientAI.
"""

from __future__ import annotations

from pydantic import BaseModel, Field

from .professor import _sentences


class ProjectProfile(BaseModel):
    project_id: str
    group_id: str
    title: str
    problem: str = ""
    objective: str = ""
    abstract: str = ""
    main_area: str | None = None
    main_area_id: str | None = None
    technologies: list[str] = Field(default_factory=list)
    preferred_professor_id: str | None = None
    status: str = "Rascunho"
    version: int = 1

    @property
    def submitted(self) -> bool:
        return self.status.lower() in {"enviada", "emanalise", "submitted"}

    def text_theme(self) -> str:
        return f"{self.title}. {self.problem} {self.objective} {self.abstract}".strip()

    def theme_parts(self) -> list[str]:
        """Facetas temáticas da proposta (ver ProfessorProfile para o motivo)."""
        parts = [self.title]
        if self.main_area:
            parts.append(self.main_area)
        parts.extend(self.technologies)
        for prose in (self.objective, self.problem, self.abstract):
            parts.extend(_sentences(prose))
        return [p for p in parts if p.strip()] or [self.title]

    def summary(self) -> str:
        return f"{self.title} ({self.main_area or 'área não informada'}) — objetivo: {self.objective}"


class CoursePolicy(BaseModel):
    """Regras determinísticas do curso. Nunca interpretadas pelo LLM (espec. §2.2, §55.2)."""

    course_id: str = "default"
    name: str = "Política padrão"
    max_orientations_per_professor: int = 3
    min_group_members: int = 1
    max_group_members: int = 5
    require_submitted_proposal: bool = False
    require_same_course: bool = True
    allow_over_capacity_with_approval: bool = True
    blocked_professor_ids: list[str] = Field(default_factory=list)
    policy_version: str = "1"
