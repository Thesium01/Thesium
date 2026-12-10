"""Unit tests de score, pesos e ranking. Espec. §29 (score, ranking, schemas)."""

from __future__ import annotations

import pytest

from app.config import MatchingWeights, WeightsError, get_weights
from app.matching.optimization import AllocationInput, greedy_allocation, hungarian, solve_allocation
from app.matching.ranking import RerankingPolicy, contributions_of, rerank
from app.matching.scoring import (
    availability_score,
    balancing_score,
    build_scoring_context,
    jaccard,
    preference_alignment,
    score_pair,
    weighted_score,
)
from app.models.match import DimensionScores
from app.models.professor import AvailabilityProfile, ProfessorProfile
from app.models.student import GroupProfile

TECHNICAL_PROFESSOR = ProfessorProfile(
    professor_id="P_TEC",
    name="Prof. Técnico",
    course_ids=["SIS"],
    biography="Pesquisa aprendizado de máquina aplicado a séries temporais.",
    keywords=["machine learning", "séries temporais"],
    research_areas=["Inteligência Artificial"],
    technologies=["Python", "scikit-learn", "FastAPI"],
    methodologies=["experimental"],
    interests=["previsão de demanda"],
    technical_orientation=0.9,
    business_orientation=0.2,
    experience_years=12,
    availability=AvailabilityProfile(professor_id="P_TEC", capacity=3, current_orientations=0),
)

BUSINESS_PROFESSOR = ProfessorProfile(
    professor_id="P_NEG",
    name="Prof. Negócio",
    course_ids=["SIS"],
    biography="Atua em transformação digital e indicadores de processo.",
    keywords=["processos", "indicadores"],
    research_areas=["Gestão"],
    technologies=["Power BI"],
    methodologies=["estudo de caso"],
    interests=["viabilidade", "governança"],
    preferred_project_types=["diagnóstico organizacional"],
    technical_orientation=0.2,
    business_orientation=0.9,
    experience_years=15,
    availability=AvailabilityProfile(professor_id="P_NEG", capacity=3, current_orientations=0),
)

TECHNICAL_GROUP = GroupProfile(
    group_id="G_TEC",
    title="Previsão de demanda com aprendizado de máquina",
    theme="Aprendizado de máquina aplicado à previsão de demanda",
    abstract="Plataforma que gera previsões de demanda por produto usando séries temporais.",
    keywords=["machine learning", "previsão de demanda", "séries temporais"],
    course_id="SIS",
    member_ids=["A1", "A2"],
    technologies=["Python", "scikit-learn", "FastAPI"],
    methodologies=["experimental"],
    technical_interest=0.9,
    business_interest=0.3,
)

BUSINESS_GROUP = GroupProfile(
    group_id="G_NEG",
    title="Diagnóstico de maturidade digital",
    theme="Transformação digital e indicadores de maturidade de processos",
    abstract="Aplicação de instrumento de maturidade digital com análise de indicadores.",
    keywords=["transformação digital", "processos", "indicadores"],
    course_id="SIS",
    member_ids=["A3", "A4"],
    technologies=["Power BI"],
    methodologies=["estudo de caso"],
    technical_interest=0.3,
    business_interest=0.9,
)


@pytest.fixture(scope="module")
def context():
    return build_scoring_context(
        [TECHNICAL_GROUP, BUSINESS_GROUP], [TECHNICAL_PROFESSOR, BUSINESS_PROFESSOR]
    )


# --------------------------------------------------------------- funções puras


def test_jaccard():
    assert jaccard(["IA"], ["IA"]) == 1.0
    assert jaccard(["IA"], ["Gestão"]) == 0.0
    assert jaccard([], ["IA"]) == 0.0
    assert jaccard(["IA", "Dados"], ["ia"]) == pytest.approx(0.5)


def test_availability_score_espelha_o_backend():
    """Paridade com `MatchScoreCalculator.CalcularDisponibilidade` (escala 0–1)."""
    assert availability_score(AvailabilityProfile(professor_id="P", capacity=0)) == 0.0
    assert availability_score(AvailabilityProfile(professor_id="P", capacity=1)) == 0.40
    assert availability_score(AvailabilityProfile(professor_id="P", capacity=2)) == 0.70
    assert availability_score(AvailabilityProfile(professor_id="P", capacity=5)) == 1.0
    assert availability_score(None) == 0.0


def test_balancing_score_espelha_o_backend():
    def load(n: int) -> AvailabilityProfile:
        return AvailabilityProfile(professor_id="P", capacity=10, current_orientations=n)

    assert balancing_score(load(0)) == 1.0
    assert balancing_score(load(1)) == 0.80
    assert balancing_score(load(2)) == 0.60
    assert balancing_score(load(3)) == 0.40
    assert balancing_score(load(9)) == 0.20


def test_preference_alignment():
    assert preference_alignment(0.9, 0.9) == 1.0
    assert preference_alignment(0.0, 1.0) == 0.0
    assert preference_alignment(0.5, 0.7) == pytest.approx(0.8)


# ------------------------------------------------------------- score semântico


def test_par_afim_pontua_mais_que_par_divergente(context):
    afim = score_pair(TECHNICAL_GROUP, TECHNICAL_PROFESSOR, context)
    divergente = score_pair(TECHNICAL_GROUP, BUSINESS_PROFESSOR, context)
    assert afim.theme > divergente.theme
    assert afim.technical > divergente.technical


def test_tecnico_e_negocio_sao_medidos_separadamente(context):
    """§45: uma única similaridade não pode esconder divergência de preferência.

    A comparação válida é POR DIMENSÃO, ENTRE candidatos — é assim que o score é usado
    (ranquear professores para um grupo). Comparar `technical` contra `business` dentro do
    mesmo par não diz nada: as duas dimensões são medidas sobre tipos de texto diferentes
    (lista curta de tecnologias vs. prosa de contexto), com escalas de cosseno distintas.
    """
    tecnico_com_tecnico = score_pair(TECHNICAL_GROUP, TECHNICAL_PROFESSOR, context)
    tecnico_com_negocio = score_pair(TECHNICAL_GROUP, BUSINESS_PROFESSOR, context)
    assert tecnico_com_tecnico.technical > tecnico_com_negocio.technical

    negocio_com_negocio = score_pair(BUSINESS_GROUP, BUSINESS_PROFESSOR, context)
    negocio_com_tecnico = score_pair(BUSINESS_GROUP, TECHNICAL_PROFESSOR, context)
    assert negocio_com_negocio.business > negocio_com_tecnico.business


def test_palavras_chave_de_negocio_nao_inflam_a_dimensao_tecnica(context):
    """Regressão: `keywords` ficavam em `technical_parts` e contaminavam a dimensão.

    O grupo de negócio e o professor de negócio compartilham as palavras-chave "processos" e
    "indicadores". Isso deve pesar em tema/interesses, nunca em compatibilidade técnica.
    """
    assert "processos" not in " ".join(BUSINESS_GROUP.technical_parts()).lower()
    assert "indicadores" not in " ".join(BUSINESS_PROFESSOR.technical_parts()).lower()

    negocio = score_pair(BUSINESS_GROUP, BUSINESS_PROFESSOR, context)
    assert negocio.interest > 0.0


def test_scores_ficam_no_intervalo_unitario(context):
    for group in (TECHNICAL_GROUP, BUSINESS_GROUP):
        for professor in (TECHNICAL_PROFESSOR, BUSINESS_PROFESSOR):
            scores = score_pair(group, professor, context)
            for name, value in scores.as_dict().items():
                assert 0.0 <= value <= 1.0, f"{name} fora de [0,1]: {value}"


def test_cobertura_parcial_nao_satura_o_score(context):
    """Um único termo idêntico não pode levar a dimensão a 1,00."""
    parcial = ProfessorProfile(
        professor_id="P_PAR",
        name="Prof. Parcial",
        course_ids=["SIS"],
        research_areas=["Engenharia de Software"],
        technologies=["Python"],  # só 1 das 3 tecnologias do grupo
    )
    local_context = build_scoring_context([TECHNICAL_GROUP], [parcial, TECHNICAL_PROFESSOR])
    parcial_scores = score_pair(TECHNICAL_GROUP, parcial, local_context)
    completo_scores = score_pair(TECHNICAL_GROUP, TECHNICAL_PROFESSOR, local_context)
    assert parcial_scores.technical < 1.0
    assert parcial_scores.technical < completo_scores.technical


# -------------------------------------------------------------------- pesos


def test_perfis_de_peso_somam_um():
    for profile in ("orientai", "spec", "semantic_only"):
        weights = get_weights(profile)
        assert sum(weights.as_dict().values()) == pytest.approx(1.0)


def test_peso_invalido_e_rejeitado():
    with pytest.raises(WeightsError):
        MatchingWeights(name="quebrado", values={"theme": 0.5, "technical": 0.2})


def test_peso_com_chave_desconhecida_e_rejeitado():
    with pytest.raises(WeightsError):
        MatchingWeights(name="quebrado", values={"theme": 1.0, "inexistente": 0.0})


def test_weighted_score_usa_interests_para_a_dimensao_interest():
    """O YAML usa `interests`; `DimensionScores` usa `interest`. O mapeamento deve funcionar."""
    weights = MatchingWeights(name="t", values={"interests": 1.0})
    scores = DimensionScores(interest=0.8, theme=1.0)
    assert weighted_score(scores, weights) == pytest.approx(0.8)


def test_contribuicoes_omitem_dimensao_de_peso_zero():
    weights = MatchingWeights(name="t", values={"theme": 1.0})
    scores = DimensionScores(theme=0.5, methodology=1.0)
    dimensions = [dimension for dimension, _, _ in contributions_of(scores, weights)]
    assert dimensions == ["theme"]


# ------------------------------------------------------------------ ranking


def test_rerank_ordena_por_score():
    weights = get_weights("orientai")
    candidates = [
        (BUSINESS_PROFESSOR, DimensionScores(theme=0.88, technical=0.88), 0.88),
        (TECHNICAL_PROFESSOR, DimensionScores(theme=0.9, technical=0.9), 0.9),
    ]
    result = rerank(candidates, weights)
    assert [r.professor_id for r in result] == ["P_TEC", "P_NEG"]
    assert [r.rank for r in result] == [1, 2]


def test_penalidade_de_carga_pode_inverter_o_ranking():
    """§11 fase 5: o balanceamento de carga é uma política, não um enfeite.

    Com uma diferença de score pequena (0,90 vs 0,88), três orientações em andamento no
    primeiro colocado bastam para o segundo assumir a liderança. Esse é o efeito pretendido:
    evitar concentrar orientações sem prejudicar materialmente a qualidade do par.
    """
    weights = get_weights("orientai")
    carregado = AvailabilityProfile(professor_id="P_TEC", capacity=5, current_orientations=3)
    candidates = [
        (TECHNICAL_PROFESSOR, DimensionScores(theme=0.9, technical=0.9), 0.9),
        (BUSINESS_PROFESSOR, DimensionScores(theme=0.88, technical=0.88), 0.88),
    ]
    sem_penalidade = rerank(candidates, weights)
    com_penalidade = rerank(candidates, weights, availabilities={"P_TEC": carregado})

    assert [r.professor_id for r in sem_penalidade] == ["P_TEC", "P_NEG"]
    assert [r.professor_id for r in com_penalidade] == ["P_NEG", "P_TEC"]

    penalizado = next(r for r in com_penalidade if r.professor_id == "P_TEC")
    assert penalizado.score < 0.9
    assert any("penalidade de carga" in reason for reason in penalizado.reasons)


def test_penalidade_de_carga_tem_teto():
    """A penalidade não pode zerar um candidato excelente só por ele orientar muito."""
    weights = get_weights("orientai")
    policy = RerankingPolicy(load_penalty_per_orientation=0.03, max_load_penalty=0.15)
    muito_carregado = AvailabilityProfile(
        professor_id="P_TEC", capacity=30, current_orientations=20
    )
    candidates = [(TECHNICAL_PROFESSOR, DimensionScores(theme=0.9), 0.9)]
    result = rerank(
        candidates, weights, availabilities={"P_TEC": muito_carregado}, policy=policy
    )
    assert result[0].score == pytest.approx(0.75)  # 0.90 - teto de 0.15


def test_bonus_de_preferencia_declarada():
    """§11 fase 5: preferência do grupo é bônus, não garantia (coerente com o FAQ do RAG)."""
    from app.models.project import ProjectProfile

    weights = get_weights("orientai")
    project = ProjectProfile(
        project_id="PR1",
        group_id="G_TEC",
        title="Proposta",
        preferred_professor_id="P_NEG",
    )
    candidates = [
        (TECHNICAL_PROFESSOR, DimensionScores(theme=0.9), 0.60),
        (BUSINESS_PROFESSOR, DimensionScores(theme=0.9), 0.58),
    ]
    result = rerank(candidates, weights, project=project)
    preferido = next(r for r in result if r.professor_id == "P_NEG")
    assert preferido.score > 0.58
    assert any("preferência declarada" in reason for reason in preferido.reasons)
    # Bônus pequeno não deve virar garantia: a diferença era de apenas 0,02.
    assert result[0].professor_id == "P_NEG"


def test_rerank_corta_score_minimo():
    weights = get_weights("orientai")
    policy = RerankingPolicy(min_score_to_recommend=0.5)
    candidates = [(TECHNICAL_PROFESSOR, DimensionScores(theme=0.1), 0.1)]
    assert rerank(candidates, weights, policy=policy) == []


def test_rerank_reindexa_rank_apos_corte():
    weights = get_weights("orientai")
    policy = RerankingPolicy(min_score_to_recommend=0.5)
    candidates = [
        (TECHNICAL_PROFESSOR, DimensionScores(theme=0.9), 0.2),
        (BUSINESS_PROFESSOR, DimensionScores(theme=0.9), 0.9),
    ]
    result = rerank(candidates, weights, policy=policy)
    assert [r.rank for r in result] == list(range(1, len(result) + 1))


# ------------------------------------------------------------- otimização


def test_hungarian_encontra_o_otimo():
    # Custo mínimo: linha0→col1 (1) e linha1→col0 (1), total 2 — não a diagonal (total 8).
    cost = [[4.0, 1.0], [1.0, 4.0]]
    assignment = hungarian(cost)
    assert assignment == [1, 0]


def test_hungarian_com_matriz_vazia():
    assert hungarian([]) == []


def test_alocacao_respeita_capacidade():
    data = AllocationInput(
        group_ids=["G1", "G2", "G3"],
        professor_ids=["P1"],
        scores={("G1", "P1"): 0.9, ("G2", "P1"): 0.8, ("G3", "P1"): 0.7},
        capacity={"P1": 2},
    )
    plan = solve_allocation(data)
    assert len(plan.assignments) == 2
    assert len(plan.unassigned_groups) == 1
    assert all(a.professor_id == "P1" for a in plan.assignments)


def test_alocacao_global_nao_sai_aprovada():
    """§39: nenhum plano automático pode nascer em estado efetivado."""
    data = AllocationInput(
        group_ids=["G1"],
        professor_ids=["P1"],
        scores={("G1", "P1"): 0.9},
        capacity={"P1": 1},
    )
    plan = solve_allocation(data)
    assert plan.assignments[0].state.value == "REVIEW_REQUIRED"
    assert plan.assignments[0].approved_by is None


def test_alocacao_ignora_par_abaixo_do_score_minimo():
    data = AllocationInput(
        group_ids=["G1"],
        professor_ids=["P1"],
        scores={("G1", "P1"): 0.05},
        capacity={"P1": 1},
        min_score=0.15,
    )
    plan = solve_allocation(data)
    assert plan.assignments == []
    assert plan.unassigned_groups == ["G1"]


def test_otimo_global_pode_diferir_do_melhor_individual():
    """§13: o resultado global pode não dar a cada grupo o seu melhor par."""
    data = AllocationInput(
        group_ids=["G1", "G2"],
        professor_ids=["P1", "P2"],
        scores={
            ("G1", "P1"): 0.90,
            ("G1", "P2"): 0.85,
            ("G2", "P1"): 0.80,
            ("G2", "P2"): 0.20,
        },
        capacity={"P1": 1, "P2": 1},
    )
    plan = solve_allocation(data)
    pairs = {a.group_id: a.professor_id for a in plan.assignments}
    # G1 prefere P1 (0.90), mas o total é maior dando P2 a G1 (0.85+0.80=1.65 > 0.90+0.20).
    assert pairs == {"G1": "P2", "G2": "P1"}
    assert plan.total_score == pytest.approx(1.65)


def test_guloso_nunca_supera_o_otimo():
    data = AllocationInput(
        group_ids=["G1", "G2"],
        professor_ids=["P1", "P2"],
        scores={
            ("G1", "P1"): 0.90,
            ("G1", "P2"): 0.85,
            ("G2", "P1"): 0.80,
            ("G2", "P2"): 0.20,
        },
        capacity={"P1": 1, "P2": 1},
    )
    assert greedy_allocation(data).total_score <= solve_allocation(data).total_score


def test_alocacao_sem_capacidade():
    data = AllocationInput(
        group_ids=["G1"], professor_ids=["P1"], scores={("G1", "P1"): 0.9}, capacity={"P1": 0}
    )
    plan = solve_allocation(data)
    assert plan.unassigned_groups == ["G1"]
    assert plan.metrics["reason"] == "no_capacity"
