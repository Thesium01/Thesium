"""Perfis de aluno e grupo. Espec. §11 (StudentProfile / GroupProfile)."""

from __future__ import annotations

from pydantic import BaseModel, Field, field_validator

from .professor import _sentences


class StudentProfile(BaseModel):
    """Mapeia `Aluno` do OrientAI (Matricula, Curso, Turma)."""

    student_id: str
    user_id: str | None = None
    name: str
    email: str | None = None
    registration: str | None = None
    course: str | None = None
    course_id: str | None = None
    class_group: str | None = None
    interests: list[str] = Field(default_factory=list)
    technologies: list[str] = Field(default_factory=list)
    technical_preference: float = 0.5
    business_preference: float = 0.5
    academic_status: str = "ACTIVE"

    @field_validator("technical_preference", "business_preference")
    @classmethod
    def _unit_interval(cls, value: float) -> float:
        return min(1.0, max(0.0, value))


class GroupProfile(BaseModel):
    """Mapeia `GrupoTcc` do OrientAI (Titulo, Tema, Resumo, PalavrasChave, Status)."""

    group_id: str
    title: str
    theme: str
    abstract: str = ""
    keywords: list[str] = Field(default_factory=list)
    status: str = "AguardandoOrientador"
    course_id: str | None = None
    period_id: str | None = None
    advisor_id: str | None = None
    member_ids: list[str] = Field(default_factory=list)
    leader_id: str | None = None
    min_members: int = 1
    technologies: list[str] = Field(default_factory=list)
    methodologies: list[str] = Field(default_factory=list)
    technical_interest: float = 0.5
    business_interest: float = 0.5
    group_summary: str | None = None

    @field_validator("technical_interest", "business_interest")
    @classmethod
    def _unit_interval(cls, value: float) -> float:
        return min(1.0, max(0.0, value))

    @property
    def is_complete(self) -> bool:
        return len(self.member_ids) >= self.min_members

    @property
    def has_advisor(self) -> bool:
        return bool(self.advisor_id)

    # --- Textos para embedding por dimensão (§10) ---

    def text_theme(self) -> str:
        return f"{self.title}. {self.theme}. {self.abstract}".strip()

    def text_technical(self) -> str:
        return ", ".join(self.technologies) or ", ".join(self.keywords)

    def text_business(self) -> str:
        return f"{self.theme}. {self.abstract}".strip() or self.title

    def text_methodology(self) -> str:
        return ", ".join(self.methodologies) or self.abstract or self.theme

    def text_interests(self) -> str:
        return ", ".join(self.keywords) or self.theme

    def summary(self) -> str:
        if self.group_summary:
            return self.group_summary
        techs = ", ".join(self.technologies) or "não informado"
        return f"{self.title} — tema: {self.theme}; tecnologias: {techs}."

    # --- Facetas para comparação segmentada (ver ProfessorProfile) ---

    def theme_parts(self) -> list[str]:
        parts = [self.title, self.theme] + list(self.keywords)
        if self.abstract:
            parts.extend(_sentences(self.abstract))
        return [p for p in parts if p.strip()] or [self.title]

    def technical_parts(self) -> list[str]:
        """Somente tecnologias — ver `ProfessorProfile.technical_parts`."""
        parts = [p for p in self.technologies if p.strip()]
        return parts or [p for p in self.keywords if p.strip()]

    def business_parts(self) -> list[str]:
        parts = [self.theme] + list(self.keywords)
        if self.abstract:
            parts.extend(_sentences(self.abstract))
        return [p for p in parts if p.strip()]

    def methodology_parts(self) -> list[str]:
        return [p for p in self.methodologies if p.strip()]

    def interest_parts(self) -> list[str]:
        parts = list(self.keywords) + [self.theme]
        return [p for p in parts if p.strip()]
