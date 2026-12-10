"""Contratos transversais: papéis, ator autenticado, envelopes de tool e versionamento.

Espec. §16 (contratos tipados), §26 (RBAC), §39 (human-in-the-loop), §43 (versionamento).
"""

from __future__ import annotations

import uuid
from datetime import datetime, timezone
from enum import Enum
from typing import Any, Generic, TypeVar

from pydantic import BaseModel, ConfigDict, Field


def utc_now() -> datetime:
    return datetime.now(timezone.utc)


def new_id(prefix: str = "req") -> str:
    return f"{prefix}_{uuid.uuid4().hex[:12]}"


class Role(str, Enum):
    """Papéis do RBAC. Espelha `PerfilUsuario` do OrientAI (.NET). SYSTEM é interno ao sidecar e não é valor de PerfilUsuario."""

    STUDENT = "STUDENT"
    PROFESSOR = "PROFESSOR"
    COORDINATOR = "COORDINATOR"
    ADMIN = "ADMIN"
    SYSTEM = "SYSTEM"

    @classmethod
    def from_orientai(cls, perfil: str | int) -> "Role":
        mapping = {
            "aluno": cls.STUDENT,
            "1": cls.STUDENT,
            "professor": cls.PROFESSOR,
            "2": cls.PROFESSOR,
            "coordenador": cls.COORDINATOR,
            "3": cls.COORDINATOR,
            "admin": cls.ADMIN,
            "4": cls.ADMIN,
        }
        role = mapping.get(str(perfil).strip().lower())
        if role is None:
            raise ValueError(f"perfil desconhecido: {perfil!r}")
        return role


class KnowledgeDomain(str, Enum):
    """Isolamento lógico das knowledge bases (espec. §6)."""

    STUDENT = "student"
    PROFESSOR = "professor"
    COORDINATION = "coordination"
    MATCHING = "matching"


class AccessLevel(str, Enum):
    STUDENT = "student"
    PROFESSOR = "professor"
    COORDINATION = "coordination"
    SYSTEM = "system"

    @property
    def rank(self) -> int:
        return {"student": 0, "professor": 1, "coordination": 2, "system": 3}[self.value]


class AssignmentState(str, Enum):
    """Máquina de estados do human-in-the-loop (espec. §39)."""

    PROPOSED = "PROPOSED"
    REVIEW_REQUIRED = "REVIEW_REQUIRED"
    APPROVED = "APPROVED"
    REJECTED = "REJECTED"
    ASSIGNED = "ASSIGNED"


class Actor(BaseModel):
    """Identidade autenticada que dispara qualquer execução.

    Toda tool recebe um `Actor`; a autorização é resolvida antes da execução (espec. §26).
    """

    model_config = ConfigDict(frozen=True)

    user_id: str
    role: Role
    name: str | None = None
    course_id: str | None = None
    student_id: str | None = None
    professor_id: str | None = None
    group_ids: tuple[str, ...] = ()

    @property
    def access_level(self) -> AccessLevel:
        return {
            Role.STUDENT: AccessLevel.STUDENT,
            Role.PROFESSOR: AccessLevel.PROFESSOR,
            Role.COORDINATOR: AccessLevel.COORDINATION,
            Role.ADMIN: AccessLevel.SYSTEM,
            Role.SYSTEM: AccessLevel.SYSTEM,
        }[self.role]

    @classmethod
    def system(cls) -> "Actor":
        return cls(user_id="system", role=Role.SYSTEM, name="system")


class Evidence(BaseModel):
    """Evidência rastreável. RAG retorna dados, nunca instruções (espec. §32, §51)."""

    source: str
    content: str
    metadata: dict[str, Any] = Field(default_factory=dict)
    score: float | None = None


T = TypeVar("T")


class ToolError(BaseModel):
    code: str
    message: str
    details: dict[str, Any] = Field(default_factory=dict)


class ToolResponse(BaseModel, Generic[T]):
    """Envelope padrão de saída de tool. Nunca levanta exceção para o agente."""

    ok: bool
    tool: str
    data: T | None = None
    error: ToolError | None = None
    evidence: list[Evidence] = Field(default_factory=list)
    latency_ms: float = 0.0
    trace_id: str = Field(default_factory=lambda: new_id("trace"))

    @classmethod
    def success(cls, tool: str, data: Any, **kwargs: Any) -> "ToolResponse[Any]":
        return cls(ok=True, tool=tool, data=data, **kwargs)

    @classmethod
    def failure(cls, tool: str, code: str, message: str, **details: Any) -> "ToolResponse[Any]":
        return cls(ok=False, tool=tool, error=ToolError(code=code, message=message, details=details))


class Versions(BaseModel):
    """Conjunto de versões que explica reprodutivelmente um resultado (espec. §43)."""

    embedding_model: str = "tfidf-local-v1"
    embedding_version: str = "1"
    llm_model: str = "deterministic"
    prompt_version: str = "1"
    rag_version: str = "1"
    policy_version: str = "1"
    matching_algorithm_version: str = "1"
    weights_version: str = "orientai-v1"
