"""LLM output guardrails. Espec. §17 e §51 (anti-alucinação).

Valida: JSON schema, valores em [0,1], campos obrigatórios, justificativa **baseada em
evidência** e proibição de decisões fora da política.
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from typing import Any

from ..models.common import Evidence
from ..models.match import MatchAnalysis

# Verbos que indicam o LLM tentando decidir em vez de explicar (§17, §55.2).
_DECISION_PATTERNS = (
    re.compile(r"\b(?:aprovo|aprovado por mim|estou aprovando)\b", re.IGNORECASE),
    re.compile(r"\b(?:aloco|estou alocando|fica alocado)\b", re.IGNORECASE),
    re.compile(r"\b(?:decido|determino|defino que o orientador ser[aá])\b", re.IGNORECASE),
    re.compile(r"\bI (?:hereby )?approve\b", re.IGNORECASE),
)

# Alucinações típicas: inventar nota, data, regulamento ou número não presente no contexto.
_FABRICATION_HINTS = (
    re.compile(r"\bartigo\s+\d+\s+do\s+regulamento\b", re.IGNORECASE),
    re.compile(r"\bnota\s+\d+(?:[.,]\d+)?\s*/\s*10\b", re.IGNORECASE),
    re.compile(r"\bcapacidade de\s+\d+\s+orienta", re.IGNORECASE),
)


@dataclass
class OutputValidation:
    ok: bool = True
    violations: list[str] = field(default_factory=list)
    warnings: list[str] = field(default_factory=list)
    value: Any = None

    def violate(self, message: str) -> None:
        self.ok = False
        self.violations.append(message)

    def messages(self) -> list[str]:
        return [f"VIOLATION: {v}" for v in self.violations] + [f"WARNING: {w}" for w in self.warnings]


def validate_schema(payload: dict[str, Any], schema: dict[str, Any]) -> OutputValidation:
    """Validação de JSON schema suficiente para os schemas planos que usamos."""
    result = OutputValidation(value=payload)
    properties: dict[str, Any] = schema.get("properties") or {}
    required: list[str] = list(schema.get("required") or [])

    for key in required:
        if key not in payload:
            result.violate(f"Campo obrigatório ausente: '{key}'")

    type_check = {
        "string": str,
        "number": (int, float),
        "integer": int,
        "boolean": bool,
        "array": list,
        "object": dict,
    }
    for key, spec in properties.items():
        if key not in payload:
            continue
        expected = spec.get("type")
        python_type = type_check.get(expected)
        if python_type and not isinstance(payload[key], python_type):
            result.violate(
                f"Campo '{key}' deveria ser {expected}, veio {type(payload[key]).__name__}"
            )
            continue
        if expected == "number":
            value = float(payload[key])
            minimum = spec.get("minimum")
            maximum = spec.get("maximum")
            if minimum is not None and value < minimum:
                result.violate(f"Campo '{key}' abaixo do mínimo {minimum}: {value}")
            if maximum is not None and value > maximum:
                result.violate(f"Campo '{key}' acima do máximo {maximum}: {value}")
    return result


def validate_grounding(text: str, evidence: list[Evidence]) -> OutputValidation:
    """§51: justificativa deve estar ancorada em evidência; sem evidência, sem afirmação."""
    result = OutputValidation(value=text)
    if not text.strip():
        result.violate("Justificativa vazia")
        return result

    for pattern in _DECISION_PATTERNS:
        if pattern.search(text):
            result.violate(
                "Saída do LLM contém decisão institucional; o LLM deve apenas explicar "
                f"(padrão detectado: {pattern.pattern[:40]})"
            )

    if not evidence:
        for pattern in _FABRICATION_HINTS:
            if pattern.search(text):
                result.violate(
                    "Saída cita regra/nota específica sem nenhuma evidência recuperada"
                )
        if len(text) > 400:
            result.warnings.append(
                "Justificativa longa sem evidência recuperada; risco de alucinação"
            )
        return result

    # Sobreposição lexical mínima com as evidências, como sinal de groundedness.
    evidence_text = " ".join(e.content for e in evidence).lower()
    tokens = [t for t in re.findall(r"[a-zá-ú]{5,}", text.lower())]
    if tokens:
        overlap = sum(1 for t in set(tokens) if t in evidence_text) / len(set(tokens))
        if overlap < 0.05:
            result.warnings.append(
                f"Baixa sobreposição com as evidências ({overlap:.2%}); verificar groundedness"
            )
    return result


ANALYSIS_SCHEMA: dict[str, Any] = {
    "type": "object",
    "properties": {
        "theme_fit": {"type": "number", "minimum": 0.0, "maximum": 1.0},
        "technical_fit": {"type": "number", "minimum": 0.0, "maximum": 1.0},
        "business_fit": {"type": "number", "minimum": 0.0, "maximum": 1.0},
        "methodology_fit": {"type": "number", "minimum": 0.0, "maximum": 1.0},
        "interest_fit": {"type": "number", "minimum": 0.0, "maximum": 1.0},
        "reason": {"type": "string"},
    },
    "required": [
        "theme_fit",
        "technical_fit",
        "business_fit",
        "methodology_fit",
        "interest_fit",
        "reason",
    ],
}


def validate_analysis(payload: dict[str, Any], evidence: list[Evidence]) -> OutputValidation:
    """Valida a saída do Matching Analysis Agent (§5.2) antes de usá-la."""
    result = validate_schema(payload, ANALYSIS_SCHEMA)
    grounding = validate_grounding(str(payload.get("reason", "")), evidence)
    result.violations.extend(grounding.violations)
    result.warnings.extend(grounding.warnings)
    if grounding.violations:
        result.ok = False
    if result.ok:
        try:
            result.value = MatchAnalysis(**{**payload, "evidence": evidence})
        except Exception as exc:  # noqa: BLE001
            result.violate(f"Payload não adere a MatchAnalysis: {exc}")
    return result


def safe_explanation(text: str, evidence: list[Evidence]) -> tuple[str, list[str]]:
    """Retorna a explicação aprovada ou um fallback honesto (§51)."""
    validation = validate_grounding(text, evidence)
    if validation.ok:
        return text, validation.messages()
    fallback = (
        "Não é possível apresentar uma justificativa textual validada para esta recomendação. "
        "Consulte os scores por dimensão e as evidências recuperadas."
    )
    return fallback, validation.messages()
