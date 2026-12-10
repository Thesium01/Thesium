"""Fase 5: re-ranking com pesos, carga, diversidade e políticas. Espec. §11 fase 5.

O LLM **não** recalcula ranking (§11 fase 6). Ele só explica o que já foi ordenado aqui.
"""

from __future__ import annotations

from dataclasses import dataclass

from ..config import MatchingWeights, _load_weights_document
from ..models.match import DimensionScores, Recommendation
from ..models.professor import AvailabilityProfile, ProfessorProfile
from ..models.project import ProjectProfile


@dataclass(frozen=True)
class RerankingPolicy:
    load_penalty_per_orientation: float = 0.03
    max_load_penalty: float = 0.15
    preferred_professor_bonus: float = 0.05
    min_score_to_recommend: float = 0.15

    @classmethod
    def from_config(cls) -> "RerankingPolicy":
        raw = _load_weights_document().get("reranking", {}) or {}
        return cls(
            load_penalty_per_orientation=float(raw.get("load_penalty_per_orientation", 0.03)),
            max_load_penalty=float(raw.get("max_load_penalty", 0.15)),
            preferred_professor_bonus=float(raw.get("preferred_professor_bonus", 0.05)),
            min_score_to_recommend=float(raw.get("min_score_to_recommend", 0.15)),
        )


# Nome legível de cada dimensão. Chave = campo de `DimensionScores`.
DIMENSION_LABELS: dict[str, str] = {
    "theme": "aderência temática",
    "technical": "compatibilidade técnica",
    "business": "aderência de negócio",
    "methodology": "compatibilidade metodológica",
    "interest": "interesses em comum",
    "area": "área de pesquisa",
    "experience": "experiência do orientador",
    "availability": "disponibilidade",
    "balancing": "balanceamento de carga",
}

# Campo de `DimensionScores` → chave de peso no YAML (`interest` ↔ `interests`).
DIMENSION_TO_WEIGHT: dict[str, str] = {
    "theme": "theme",
    "technical": "technical",
    "business": "business",
    "methodology": "methodology",
    "interest": "interests",
    "area": "area",
    "experience": "experience",
    "availability": "availability",
    "balancing": "balancing",
}


def contributions_of(
    scores: DimensionScores, weights: MatchingWeights
) -> list[tuple[str, float, float]]:
    """Contribuição real de cada dimensão ao score final: `(dimensão, score, score × peso)`.

    É a resposta à pergunta 2 do §25 ("quais dimensões contribuíram?"). Dimensões com peso
    zero são omitidas: um score 1,00 com peso 0 não influenciou o ranking e citá-lo como
    motivo seria enganoso.
    """
    values = scores.as_dict()
    result = [
        (dimension, values.get(dimension, 0.0), weights.get(weight_key) * values.get(dimension, 0.0))
        for dimension, weight_key in DIMENSION_TO_WEIGHT.items()
        if weights.get(weight_key) > 0
    ]
    result.sort(key=lambda item: item[2], reverse=True)
    return result


def build_reasons(scores: DimensionScores, weights: MatchingWeights) -> list[str]:
    """Reasons determinísticas, ordenadas por contribuição (§25 item 2)."""
    return [
        f"{DIMENSION_LABELS.get(dimension, dimension)}: {value:.2f} "
        f"(contribuição {contribution:.3f})"
        for dimension, value, contribution in contributions_of(scores, weights)
        if contribution > 0
    ]


def rerank(
    candidates: list[tuple[ProfessorProfile, DimensionScores, float]],
    weights: MatchingWeights,
    *,
    availabilities: dict[str, AvailabilityProfile] | None = None,
    project: ProjectProfile | None = None,
    policy: RerankingPolicy | None = None,
    limit: int | None = None,
) -> list[Recommendation]:
    """Aplica ajustes de política sobre o score ponderado e ordena.

    - penalidade proporcional à carga atual (evita concentrar em um orientador);
    - bônus quando o grupo declarou preferência por aquele professor na proposta;
    - corte por score mínimo para não recomendar ruído.
    """
    policy = policy or RerankingPolicy.from_config()
    availabilities = availabilities or {}
    adjusted: list[tuple[ProfessorProfile, DimensionScores, float, list[str]]] = []

    for professor, scores, base_score in candidates:
        notes: list[str] = []
        score = base_score

        availability = availabilities.get(professor.professor_id) or professor.availability
        if availability is not None and availability.current_orientations > 0:
            penalty = min(
                policy.max_load_penalty,
                policy.load_penalty_per_orientation * availability.current_orientations,
            )
            score -= penalty
            notes.append(
                f"penalidade de carga -{penalty:.3f} "
                f"({availability.current_orientations} orientação(ões) em andamento)"
            )

        if project and project.preferred_professor_id == professor.professor_id:
            score += policy.preferred_professor_bonus
            notes.append(
                f"bônus de preferência declarada pelo grupo +{policy.preferred_professor_bonus:.3f}"
            )

        adjusted.append((professor, scores, round(min(1.0, max(0.0, score)), 4), notes))

    adjusted.sort(key=lambda item: item[2], reverse=True)

    recommendations: list[Recommendation] = []
    for position, (professor, scores, score, notes) in enumerate(adjusted, start=1):
        if score < policy.min_score_to_recommend:
            continue
        recommendations.append(
            Recommendation(
                professor_id=professor.professor_id,
                professor_name=professor.name,
                rank=position,
                score=score,
                scores=scores,
                reasons=build_reasons(scores, weights) + notes,
            )
        )
        if limit is not None and len(recommendations) >= limit:
            break

    # Reindexa o rank após o corte por score mínimo.
    for index, recommendation in enumerate(recommendations, start=1):
        recommendation.rank = index
    return recommendations
