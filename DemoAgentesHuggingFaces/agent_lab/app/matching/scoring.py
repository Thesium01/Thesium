"""Fases 3 e 4: candidate retrieval vetorial e multi-score por dimensão.

Espec. §10 (múltiplos embeddings / múltiplos scores), §45 (técnico vs negócio calculados
separadamente), §18.2 (funil: hard filter → vector search → scoring → LLM).
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Sequence

from ..config import MatchingWeights
from ..models.match import DimensionScores
from ..models.professor import AvailabilityProfile, ProfessorProfile
from ..models.project import ProjectProfile
from ..models.student import GroupProfile
from ..services.embedding import EmbeddingProvider, cosine_similarity, dense_cosine

# Dimensões com embedding próprio (§10). Evitamos um vetor único por entidade.
DIMENSIONS = ("theme", "technical", "business", "methodology", "interests")


@dataclass
class ScoringContext:
    """Corpus usado para ajustar o espaço vetorial antes de comparar.

    O provider TF-IDF precisa conhecer o corpus (grupos + professores) para que o IDF
    reflita o vocabulário do domínio; providers densos ignoram o `fit`.
    """

    embedding_provider: EmbeddingProvider

    def fit(self, texts: list[str]) -> "ScoringContext":
        self.embedding_provider.fit(texts)
        return self

    def similarity(self, left: str, right: str) -> float:
        if not left.strip() or not right.strip():
            return 0.0
        a = self.embedding_provider.embed_one(left)
        b = self.embedding_provider.embed_one(right)
        if isinstance(a, dict) and isinstance(b, dict):
            return cosine_similarity(a, b)
        return dense_cosine(a, b)  # type: ignore[arg-type]

    def similarity_parts(self, left: Sequence[str], right: Sequence[str]) -> float:
        """Similaridade entre dois conjuntos de facetas, sensível a cobertura.

        Comparar textos inteiros pune pares bons: um resumo de projeto tem centenas de
        termos e o cosseno dilui os poucos que decidem a compatibilidade. Comparamos então
        faceta a faceta.

        A agregação combina duas perguntas diferentes:

        * `best` — "existe algum ponto de forte aderência?" Sozinho, satura: um único termo
          idêntico (ex.: ambos citam "Python") levaria o score a 1,00.
        * `coverage` — "quantas das necessidades do grupo o professor cobre?" É a média do
          melhor casamento de CADA faceta do lado esquerdo (agregação MaxSim), então facetas
          sem correspondência puxam o score para baixo, como deveriam.
        """
        left_parts = [p for p in left if p and p.strip()]
        right_parts = [p for p in right if p and p.strip()]
        if not left_parts or not right_parts:
            return 0.0

        per_left_best: list[float] = []
        for left_part in left_parts:
            per_left_best.append(
                max(self.similarity(left_part, right_part) for right_part in right_parts)
            )
        if not per_left_best or max(per_left_best) == 0.0:
            return 0.0

        best = max(per_left_best)
        coverage = sum(per_left_best) / len(per_left_best)
        return round(min(1.0, 0.4 * best + 0.6 * coverage), 4)


def build_scoring_context(
    groups: list[GroupProfile],
    professors: list[ProfessorProfile],
    projects: list[ProjectProfile] | None = None,
    embedding_provider: EmbeddingProvider | None = None,
) -> ScoringContext:
    from ..services.embedding import build_embedding_provider

    # O corpus são as FACETAS, não os textos inteiros: o IDF precisa refletir a unidade que
    # será efetivamente comparada, senão termos raros dentro de uma faceta ficam subpesados.
    corpus: list[str] = []
    for group in groups:
        corpus += (
            group.theme_parts()
            + group.technical_parts()
            + group.business_parts()
            + group.methodology_parts()
            + group.interest_parts()
        )
    for professor in professors:
        corpus += (
            professor.area_parts()
            + professor.technical_parts()
            + professor.business_parts()
            + professor.methodology_parts()
            + professor.interest_parts()
        )
    for project in projects or []:
        corpus += project.theme_parts()

    context = ScoringContext(embedding_provider or build_embedding_provider())
    return context.fit([t for t in corpus if t and t.strip()])


def jaccard(left: list[str], right: list[str]) -> float:
    """Paridade com `MatchScoreCalculator.CalcularArea` do backend (Jaccard de áreas)."""
    a = {item.strip().lower() for item in left if item and item.strip()}
    b = {item.strip().lower() for item in right if item and item.strip()}
    if not a or not b:
        return 0.0
    return len(a & b) / len(a | b)


def availability_score(availability: AvailabilityProfile | None) -> float:
    """Espelha `CalcularDisponibilidade`: 0→0, 1→.40, 2→.70, 3+→1.0."""
    if availability is None:
        return 0.0
    return {0: 0.0, 1: 0.40, 2: 0.70}.get(availability.free_slots, 1.0)


def balancing_score(availability: AvailabilityProfile | None) -> float:
    """Espelha `CalcularBalanceamento`: 0→1.0, 1→.80, 2→.60, 3→.40, 4+→.20."""
    if availability is None:
        return 0.0
    return {0: 1.0, 1: 0.80, 2: 0.60, 3: 0.40}.get(availability.current_orientations, 0.20)


def experience_score(professor: ProfessorProfile, max_years: int = 20) -> float:
    """Proxy determinístico: anos de experiência + amplitude de áreas/tecnologias."""
    years = min(1.0, professor.experience_years / max_years) if max_years else 0.0
    breadth = min(1.0, (len(professor.research_areas) + len(professor.technologies)) / 8)
    return round(0.6 * years + 0.4 * breadth, 4)


def preference_alignment(group_value: float, professor_value: float) -> float:
    """Alinhamento de preferência técnico↔negócio (§45): 1 - distância."""
    return round(1.0 - abs(group_value - professor_value), 4)


def score_pair(
    group: GroupProfile,
    professor: ProfessorProfile,
    context: ScoringContext,
    *,
    availability: AvailabilityProfile | None = None,
    project: ProjectProfile | None = None,
    group_areas: list[str] | None = None,
) -> DimensionScores:
    """Fase 4: multi-score. Cada dimensão é medida no seu próprio par de textos (§10, §45).

    Sem LLM: embeddings + funções determinísticas, como manda o §11 fase 4.
    """
    availability = availability or professor.availability

    # A proposta, quando existe, é a fonte temática mais precisa; o grupo é o fallback.
    theme_facets = project.theme_parts() if project else group.theme_parts()
    technical_facets = list(group.technical_parts())
    if project:
        technical_facets += list(project.technologies)

    theme = context.similarity_parts(theme_facets, professor.area_parts())
    technical_similarity = context.similarity_parts(
        technical_facets, professor.technical_parts()
    )
    business_similarity = context.similarity_parts(
        group.business_parts(), professor.business_parts()
    )

    # Similaridade semântica temperada pelo alinhamento de preferência declarado (§45).
    technical = round(
        0.75 * technical_similarity
        + 0.25 * preference_alignment(group.technical_interest, professor.technical_orientation),
        4,
    )
    business = round(
        0.75 * business_similarity
        + 0.25 * preference_alignment(group.business_interest, professor.business_orientation),
        4,
    )

    areas_for_group = group_areas or ([project.main_area] if project and project.main_area else [])
    return DimensionScores(
        theme=theme,
        technical=technical,
        business=business,
        methodology=context.similarity_parts(
            group.methodology_parts(), professor.methodology_parts()
        ),
        interest=context.similarity_parts(group.interest_parts(), professor.interest_parts()),
        area=jaccard([a for a in areas_for_group if a], professor.research_areas),
        experience=experience_score(professor),
        availability=availability_score(availability),
        balancing=balancing_score(availability),
    )


def weighted_score(scores: DimensionScores, weights: MatchingWeights) -> float:
    """Combina as dimensões conforme o perfil de pesos ativo (§44).

    `interests` no YAML mapeia para `DimensionScores.interest` (singular).
    """
    mapping = {
        "theme": scores.theme,
        "technical": scores.technical,
        "business": scores.business,
        "methodology": scores.methodology,
        "interests": scores.interest,
        "availability": scores.availability,
        "balancing": scores.balancing,
        "area": scores.area,
        "experience": scores.experience,
    }
    total = sum(weights.get(key) * value for key, value in mapping.items())
    return round(min(1.0, max(0.0, total)), 4)


def retrieve_candidates(
    group: GroupProfile,
    professors: list[ProfessorProfile],
    context: ScoringContext,
    *,
    top_n: int,
    project: ProjectProfile | None = None,
) -> list[tuple[ProfessorProfile, float]]:
    """Fase 3: busca vetorial por tema para reduzir o pool antes do multi-score (§18.2).

    Não enviamos centenas de candidatos adiante — nem para o scoring, nem para o LLM.
    Com Qdrant, a busca ANN substitui o cosseno brute-force; se o banco cair, volta
    ao cálculo in-process.
    """
    from ..config import get_settings

    settings = get_settings()
    if settings.vector_db.lower() == "qdrant" and not context.embedding_provider.sparse:
        try:
            return _retrieve_candidates_qdrant(
                group, professors, context, top_n=top_n, project=project, settings=settings
            )
        except Exception as exc:  # noqa: BLE001
            from ..observability.logging import log_event

            log_event("qdrant.matching_fallback", error=str(exc))

    theme_facets = project.theme_parts() if project else group.theme_parts()
    ranked = [
        (professor, context.similarity_parts(theme_facets, professor.area_parts()))
        for professor in professors
    ]
    ranked.sort(key=lambda pair: pair[1], reverse=True)
    return ranked[:top_n]


def _retrieve_candidates_qdrant(
    group: GroupProfile,
    professors: list[ProfessorProfile],
    context: ScoringContext,
    *,
    top_n: int,
    project: ProjectProfile | None,
    settings,
) -> list[tuple[ProfessorProfile, float]]:
    from ..rag.qdrant_store import QdrantClient, _point_id

    theme_facets = project.theme_parts() if project else group.theme_parts()
    query_text = " ".join(p for p in theme_facets if p and p.strip()) or group.theme
    query_vector = context.embedding_provider.embed_one(query_text)
    if not isinstance(query_vector, list) or not query_vector:
        raise RuntimeError("embedding denso vazio para a query de ranking")

    size = len(query_vector)
    client = QdrantClient(settings.qdrant_url, timeout_s=settings.tool_timeout_s * 4)
    collection = settings.qdrant_matching_collection
    client.ensure_collection(
        collection,
        size=size,
        named={"theme": size, "technical": size, "experience": size},
    )

    points = []
    by_id: dict[str, ProfessorProfile] = {}
    for professor in professors:
        theme_vec = context.embedding_provider.embed_one(" ".join(professor.area_parts()) or professor.biography)
        tech_vec = context.embedding_provider.embed_one(" ".join(professor.technical_parts()) or professor.biography)
        exp_vec = context.embedding_provider.embed_one(
            " ".join(filter(None, [professor.biography, " ".join(professor.keywords), " ".join(professor.research_areas)]))
        )
        if not isinstance(theme_vec, list):
            continue
        point_key = professor.professor_id
        by_id[point_key] = professor
        points.append(
            {
                "id": _point_id(point_key),
                "vector": {
                    "theme": theme_vec,
                    "technical": tech_vec if isinstance(tech_vec, list) else theme_vec,
                    "experience": exp_vec if isinstance(exp_vec, list) else theme_vec,
                },
                "payload": {"professor_id": point_key, "nome": professor.name},
            }
        )
    client.upsert(collection, points)

    hits = client.search(collection, query_vector, limit=top_n, using="theme")
    ranked: list[tuple[ProfessorProfile, float]] = []
    seen: set[str] = set()
    for hit in hits:
        payload = hit.get("payload") or {}
        professor_id = str(payload.get("professor_id") or "")
        professor = by_id.get(professor_id)
        if professor is None or professor_id in seen:
            continue
        seen.add(professor_id)
        ranked.append((professor, round(float(hit.get("score") or 0.0), 4)))
    return ranked[:top_n]
