"""Perfil do professor orientador e disponibilidade.

Espec. §11 (ProfessorProfile / AvailabilityProfile), §46 (disponibilidade estruturada).
Mapeia `Professor` do OrientAI (Biografia, PalavrasChave, VagasDisponiveis, AceitaOrientacao).
"""

from __future__ import annotations

import re
from enum import Enum

from pydantic import BaseModel, Field, field_validator


def _sentences(text: str, *, min_length: int = 20) -> list[str]:
    """Quebra prosa em sentenças utilizáveis como faceta de comparação."""
    parts = re.split(r"(?<=[.!?])\s+", text.strip())
    return [p.strip() for p in parts if len(p.strip()) >= min_length]


class Weekday(str, Enum):
    MONDAY = "MONDAY"
    TUESDAY = "TUESDAY"
    WEDNESDAY = "WEDNESDAY"
    THURSDAY = "THURSDAY"
    FRIDAY = "FRIDAY"
    SATURDAY = "SATURDAY"
    SUNDAY = "SUNDAY"


class TimeSlot(BaseModel):
    """Janela de atendimento. Colisão de agenda é resolvida por código, nunca por LLM (§46)."""

    day: Weekday
    start: str = Field(pattern=r"^\d{2}:\d{2}$")
    end: str = Field(pattern=r"^\d{2}:\d{2}$")

    @property
    def start_minutes(self) -> int:
        h, m = self.start.split(":")
        return int(h) * 60 + int(m)

    @property
    def end_minutes(self) -> int:
        h, m = self.end.split(":")
        return int(h) * 60 + int(m)

    def overlaps(self, other: "TimeSlot") -> bool:
        if self.day != other.day:
            return False
        return self.start_minutes < other.end_minutes and other.start_minutes < self.end_minutes


class AvailabilityProfile(BaseModel):
    """Disponibilidade como dado estruturado (§46).

    `capacity` e `current_orientations` são separados de propósito: o OrientAI só expõe
    `VagasDisponiveis` (já decrementado), então `capacity` é derivado quando necessário.
    """

    professor_id: str
    capacity: int = 0
    current_orientations: int = 0
    accepts_orientation: bool = True
    active: bool = True
    available_slots: list[TimeSlot] = Field(default_factory=list)

    @property
    def free_slots(self) -> int:
        return max(0, self.capacity - self.current_orientations)

    @property
    def capacity_reached(self) -> bool:
        return self.free_slots <= 0


class ProfessorProfile(BaseModel):
    """Perfil do professor com dimensões semânticas separadas (§10, §45)."""

    professor_id: str
    user_id: str | None = None
    name: str
    course_ids: list[str] = Field(default_factory=list)
    biography: str | None = None
    keywords: list[str] = Field(default_factory=list)
    research_areas: list[str] = Field(default_factory=list)
    technologies: list[str] = Field(default_factory=list)
    methodologies: list[str] = Field(default_factory=list)
    interests: list[str] = Field(default_factory=list)
    preferred_project_types: list[str] = Field(default_factory=list)
    technical_orientation: float = 0.5
    business_orientation: float = 0.5
    experience_years: int = 0
    availability: AvailabilityProfile | None = None
    profile_summary: str | None = None

    @field_validator("technical_orientation", "business_orientation")
    @classmethod
    def _unit_interval(cls, value: float) -> float:
        return min(1.0, max(0.0, value))

    # --- Textos usados para embedding. Só campos semânticos (§9). ---

    def text_area(self) -> str:
        """Perfil temático do professor.

        A lista de áreas cadastradas é curta e genérica ("Inteligência Artificial"), enquanto
        o tema de um grupo é específico ("previsão de demanda com aprendizado de máquina").
        Comparar só as áreas produz similaridade zero mesmo quando o par é excelente, então a
        dimensão temática usa o perfil completo: áreas + palavras-chave + interesses +
        biografia. A biografia é justamente onde o professor descreve o que de fato pesquisa.
        """
        parts = self.research_areas + self.keywords + self.interests
        if self.biography:
            parts.append(self.biography)
        return ". ".join(p for p in parts if p) or self.name

    def text_technical(self) -> str:
        return ", ".join(self.technologies) or ", ".join(self.keywords)

    def text_business(self) -> str:
        parts = self.preferred_project_types + [i for i in self.interests if i]
        if self.biography:
            parts.append(self.biography)
        return ". ".join(p for p in parts if p)

    def text_methodology(self) -> str:
        return ", ".join(self.methodologies)

    def text_interests(self) -> str:
        return ", ".join(self.interests + self.keywords) or ", ".join(self.research_areas)

    # --- Facetas para comparação segmentada ---
    #
    # Comparar um texto único do professor contra um texto único do grupo sofre de diluição:
    # quanto mais longo o texto, mais o cosseno cai, mesmo quando há termos decisivos em
    # comum. Expor as facetas permite comparar parte a parte e agregar pelos melhores pares
    # (late interaction), o que torna o score robusto à assimetria de tamanho.

    def area_parts(self) -> list[str]:
        parts = list(self.research_areas) + list(self.keywords) + list(self.interests)
        if self.biography:
            parts.extend(sentence for sentence in _sentences(self.biography))
        return [p for p in parts if p.strip()] or [self.name]

    def technical_parts(self) -> list[str]:
        """Somente tecnologias.

        Incluir `keywords` aqui contaminava a dimensão: um professor de negócio com as
        palavras-chave "processos, indicadores" recebia alta "compatibilidade técnica" com um
        grupo de negócio que usava as mesmas palavras. As palavras-chave pertencem às
        dimensões temática e de interesses, onde de fato descrevem o campo de atuação.
        """
        parts = [p for p in self.technologies if p.strip()]
        return parts or [p for p in self.keywords if p.strip()]

    def business_parts(self) -> list[str]:
        parts = list(self.preferred_project_types) + list(self.interests)
        if self.biography:
            parts.extend(_sentences(self.biography))
        return [p for p in parts if p.strip()]

    def methodology_parts(self) -> list[str]:
        return [p for p in self.methodologies if p.strip()]

    def interest_parts(self) -> list[str]:
        parts = list(self.interests) + list(self.keywords)
        return [p for p in parts if p.strip()] or list(self.research_areas)

    def summary(self) -> str:
        """Resumo persistente reutilizável para economizar tokens (§18.4)."""
        if self.profile_summary:
            return self.profile_summary
        areas = ", ".join(self.research_areas) or "não informado"
        techs = ", ".join(self.technologies) or "não informado"
        return (
            f"{self.name} — áreas: {areas}; tecnologias: {techs}; "
            f"orientação técnica {self.technical_orientation:.2f} / "
            f"negócio {self.business_orientation:.2f}."
        )
