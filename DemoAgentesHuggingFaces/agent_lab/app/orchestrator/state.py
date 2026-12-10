"""Estado do orquestrador. Espec. §14.

O §14 é explícito: "não deve simplesmente ser um prompt gigante". O estado é um objeto
tipado que atravessa os nós do workflow, com `request_id`, `actor`, `stage`, candidatos,
scores, evidências, resultado e erros — exatamente o exemplo do documento.

Este `MatchingState` é desenhado para virar o `State` de um `StateGraph` do LangGraph sem
reescrita: os nós já são funções puras `state -> state`.
"""

from __future__ import annotations

from datetime import datetime
from enum import Enum
from typing import Any

from pydantic import BaseModel, Field

from ..models.common import Actor, Evidence, Versions, new_id, utc_now
from ..models.match import EligibilityResult, MatchingResult, Recommendation
from ..models.professor import AvailabilityProfile, ProfessorProfile
from ..models.project import CoursePolicy, ProjectProfile
from ..models.student import GroupProfile


class Stage(str, Enum):
    """Nós do workflow do §14."""

    START = "START"
    AUTHENTICATE = "authenticate"
    LOAD_CONTEXT = "load_context"
    VALIDATE_INPUT = "validate_input"
    RETRIEVE_KNOWLEDGE = "retrieve_knowledge"
    APPLY_HARD_CONSTRAINTS = "apply_hard_constraints"
    RETRIEVE_CANDIDATES = "retrieve_candidates"
    CALCULATE_SCORES = "calculate_scores"
    RERANK = "rerank"
    GENERATE_EXPLANATIONS = "generate_explanations"
    GUARDRAILS = "guardrails"
    HUMAN_REVIEW = "human_review"
    PERSIST_RESULT = "persist_result"
    END = "END"
    FAILED = "FAILED"


class StageRecord(BaseModel):
    stage: Stage
    ok: bool
    latency_ms: float = 0.0
    detail: dict[str, Any] = Field(default_factory=dict)
    at: datetime = Field(default_factory=utc_now)


class MatchingState(BaseModel):
    """Estado mutável do fluxo. Persistido durante a execução (§57 critério de aceite)."""

    model_config = {"arbitrary_types_allowed": True}

    request_id: str = Field(default_factory=lambda: new_id("req"))
    trace_id: str = Field(default_factory=lambda: new_id("trace"))
    actor: Actor
    stage: Stage = Stage.START

    # entrada
    group_id: str
    top_n: int = 5
    explain: bool = True
    weights_profile: str | None = None

    # contexto carregado
    group: GroupProfile | None = None
    project: ProjectProfile | None = None
    policy: CoursePolicy | None = None
    professors: list[ProfessorProfile] = Field(default_factory=list)
    availabilities: dict[str, AvailabilityProfile] = Field(default_factory=dict)

    # trabalho intermediário
    eligible_candidates: list[str] = Field(default_factory=list)
    rejected: list[EligibilityResult] = Field(default_factory=list)
    candidate_pool: list[str] = Field(default_factory=list)
    scores: list[Recommendation] = Field(default_factory=list)
    retrieved_evidence: list[Evidence] = Field(default_factory=list)

    # saída
    final_result: MatchingResult | None = None
    requires_human_review: bool = False
    versions: Versions = Field(default_factory=Versions)

    # diagnóstico
    history: list[StageRecord] = Field(default_factory=list)
    errors: list[str] = Field(default_factory=list)
    warnings: list[str] = Field(default_factory=list)

    @property
    def failed(self) -> bool:
        return self.stage is Stage.FAILED

    def enter(self, stage: Stage) -> "MatchingState":
        self.stage = stage
        return self

    def record(self, stage: Stage, ok: bool, latency_ms: float = 0.0, **detail: Any) -> None:
        self.history.append(
            StageRecord(stage=stage, ok=ok, latency_ms=latency_ms, detail=detail)
        )

    def fail(self, message: str) -> "MatchingState":
        self.errors.append(message)
        self.stage = Stage.FAILED
        return self

    def summary(self) -> dict[str, Any]:
        return {
            "request_id": self.request_id,
            "trace_id": self.trace_id,
            "actor": self.actor.user_id,
            "role": self.actor.role.value,
            "group_id": self.group_id,
            "stage": self.stage.value,
            "eligible": len(self.eligible_candidates),
            "rejected": len(self.rejected),
            "candidate_pool": len(self.candidate_pool),
            "recommendations": len(self.scores),
            "evidence": len(self.retrieved_evidence),
            "requires_human_review": self.requires_human_review,
            "errors": self.errors,
            "warnings": self.warnings,
            "stages": [
                {"stage": r.stage.value, "ok": r.ok, "latency_ms": r.latency_ms, **r.detail}
                for r in self.history
            ],
        }
