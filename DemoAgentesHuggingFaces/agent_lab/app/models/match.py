"""Contratos de matching: elegibilidade, scores, recomendação e registro auditável.

Espec. §5.2 (saída do Matching Analysis Agent), §11 fase 8, §24 (persistência),
§25 (explainability), §40 (structured output).
"""

from __future__ import annotations

from datetime import datetime
from typing import Any

from pydantic import BaseModel, Field, field_validator

from .common import AssignmentState, Evidence, Versions, new_id, utc_now


class ConstraintResult(BaseModel):
    """Resultado de uma hard constraint. Sempre produzida por código (§11 fase 2)."""

    rule: str
    passed: bool
    reason: str = ""
    blocking: bool = True


class EligibilityResult(BaseModel):
    professor_id: str
    eligible: bool
    constraints: list[ConstraintResult] = Field(default_factory=list)

    @property
    def blocking_reasons(self) -> list[str]:
        return [c.reason or c.rule for c in self.constraints if not c.passed and c.blocking]


class DimensionScores(BaseModel):
    """Scores por dimensão semântica, todos em [0,1] (§10)."""

    theme: float = 0.0
    technical: float = 0.0
    business: float = 0.0
    methodology: float = 0.0
    interest: float = 0.0
    availability: float = 0.0
    balancing: float = 0.0
    area: float = 0.0
    experience: float = 0.0

    @field_validator("*")
    @classmethod
    def _unit_interval(cls, value: float) -> float:
        return min(1.0, max(0.0, float(value)))

    def as_dict(self) -> dict[str, float]:
        return {k: round(v, 4) for k, v in self.model_dump().items()}


class MatchAnalysis(BaseModel):
    """Saída estruturada do Matching Analysis Agent (§5.2)."""

    theme_fit: float = 0.0
    technical_fit: float = 0.0
    business_fit: float = 0.0
    methodology_fit: float = 0.0
    interest_fit: float = 0.0
    evidence: list[Evidence] = Field(default_factory=list)
    reason: str = ""

    @field_validator("theme_fit", "technical_fit", "business_fit", "methodology_fit", "interest_fit")
    @classmethod
    def _unit_interval(cls, value: float) -> float:
        return min(1.0, max(0.0, float(value)))


class Recommendation(BaseModel):
    """Um candidato ranqueado com justificativa auditável."""

    professor_id: str
    professor_name: str = ""
    rank: int = 0
    score: float = 0.0
    scores: DimensionScores = Field(default_factory=DimensionScores)
    reasons: list[str] = Field(default_factory=list)
    evidence: list[Evidence] = Field(default_factory=list)
    explanation: str = ""
    constraints: list[ConstraintResult] = Field(default_factory=list)

    @property
    def score_0_100(self) -> float:
        """O OrientAI persiste score 0–100; convertemos só na fronteira."""
        return round(self.score * 100, 2)


class MatchingResult(BaseModel):
    """Resultado de `run_matching` para um grupo (§11 fase 8)."""

    request_id: str = Field(default_factory=lambda: new_id("match"))
    group_id: str
    recommendations: list[Recommendation] = Field(default_factory=list)
    eligible_count: int = 0
    rejected: list[EligibilityResult] = Field(default_factory=list)
    weights: dict[str, float] = Field(default_factory=dict)
    versions: Versions = Field(default_factory=Versions)
    generated_at: datetime = Field(default_factory=utc_now)
    guardrail_results: list[str] = Field(default_factory=list)
    mode: str = "deterministic"

    def top(self, k: int = 3) -> list[Recommendation]:
        return self.recommendations[:k]


class MatchRecord(BaseModel):
    """Registro persistido por par (grupo, professor). Espec. §24 — nunca só o resultado final."""

    record_id: str = Field(default_factory=lambda: new_id("rec"))
    request_id: str
    group_id: str
    professor_id: str
    eligibility_result: bool
    hard_constraints: list[ConstraintResult] = Field(default_factory=list)
    scores: DimensionScores = Field(default_factory=DimensionScores)
    weights: dict[str, float] = Field(default_factory=dict)
    retrieved_documents: list[str] = Field(default_factory=list)
    guardrail_results: list[str] = Field(default_factory=list)
    final_score: float = 0.0
    rank: int = 0
    decision: AssignmentState = AssignmentState.PROPOSED
    versions: Versions = Field(default_factory=Versions)
    timestamp: datetime = Field(default_factory=utc_now)


class Assignment(BaseModel):
    """Alocação sujeita a aprovação humana (§39). Mapeia `Alocacao` do OrientAI."""

    assignment_id: str = Field(default_factory=lambda: new_id("asg"))
    group_id: str
    professor_id: str
    state: AssignmentState = AssignmentState.PROPOSED
    score: float = 0.0
    approved_by: str | None = None
    justification: str = ""
    over_capacity: bool = False
    created_at: datetime = Field(default_factory=utc_now)
    updated_at: datetime = Field(default_factory=utc_now)


class AllocationPlan(BaseModel):
    """Plano de alocação global (§12.2). Otimização determinística, sem LLM."""

    plan_id: str = Field(default_factory=lambda: new_id("plan"))
    assignments: list[Assignment] = Field(default_factory=list)
    unassigned_groups: list[str] = Field(default_factory=list)
    total_score: float = 0.0
    algorithm: str = "hungarian-capacity-expanded"
    metrics: dict[str, Any] = Field(default_factory=dict)
    created_at: datetime = Field(default_factory=utc_now)


class AgentAnswer(BaseModel):
    """Contrato de saída de qualquer agente (§40)."""

    intent: str = "UNKNOWN"
    confidence: float = 0.0
    answer: str = ""
    required_tools: list[str] = Field(default_factory=list)
    used_tools: list[str] = Field(default_factory=list)
    evidence: list[Evidence] = Field(default_factory=list)
    data: dict[str, Any] = Field(default_factory=dict)
    guardrail_results: list[str] = Field(default_factory=list)
    errors: list[str] = Field(default_factory=list)
    trace_id: str = Field(default_factory=lambda: new_id("trace"))
