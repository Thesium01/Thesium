"""Nós do workflow. Espec. §14.

Cada nó é uma função `(state, deps) -> state`, sem efeito colateral fora do estado e das
dependências injetadas. É essa assinatura que permite plugar em `StateGraph` do LangGraph
depois (§54 etapa 8) sem reescrever a lógica.
"""

from __future__ import annotations

import time
from dataclasses import dataclass
from typing import Callable

from ..guardrails import business_rules
from ..guardrails.authorization import AuthorizationError, require
from ..guardrails.input import validate_identifier, validate_top_n
from ..matching.eligibility import filter_eligible
from ..matching.ranking import RerankingPolicy, rerank
from ..matching.scoring import build_scoring_context, retrieve_candidates, score_pair, weighted_score
from ..models.common import KnowledgeDomain
from ..models.match import MatchingResult
from ..observability.logging import log_event
from ..rag.metadata import build_filters
from ..tools.registry import ToolContext
from .state import MatchingState, Stage


@dataclass
class NodeDeps:
    """Dependências dos nós. Separadas do estado para o estado permanecer serializável."""

    context: ToolContext

    @property
    def datasource(self):
        return self.context.datasource

    @property
    def retriever(self):
        return self.context.retriever


Node = Callable[[MatchingState, NodeDeps], MatchingState]


def _timed(node: Node) -> Node:
    """Envolve o nó medindo latência e registrando no histórico do estado (§27).

    O estágio registrado é o que o nó assume ao rodar (`state.stage` *depois* da execução),
    não o anterior — cada nó chama `state.enter(...)` como primeira ação.
    """

    def wrapper(state: MatchingState, deps: NodeDeps) -> MatchingState:
        started = time.perf_counter()
        entry_stage = state.stage
        try:
            result = node(state, deps)
        except Exception as exc:  # noqa: BLE001 - nó não derruba o workflow
            elapsed = (time.perf_counter() - started) * 1000
            stage = state.stage if state.stage is not entry_stage else entry_stage
            state.record(stage, ok=False, latency_ms=round(elapsed, 2), error=str(exc))
            log_event("orchestrator.node_error", stage=stage.value, error=str(exc))
            return state.fail(f"[{stage.value}] {type(exc).__name__}: {exc}")
        elapsed = (time.perf_counter() - started) * 1000
        if not result.failed:
            result.record(result.stage, ok=True, latency_ms=round(elapsed, 2))
        return result

    return wrapper


@_timed
def authenticate(state: MatchingState, deps: NodeDeps) -> MatchingState:
    """Autorização antes de qualquer acesso a dado (§26)."""
    state.enter(Stage.AUTHENTICATE)
    try:
        require(state.actor, "request_matching")
    except AuthorizationError as exc:
        return state.fail(str(exc))
    if state.actor.role.value == "STUDENT" and state.actor.group_ids:
        if state.group_id not in state.actor.group_ids:
            return state.fail(
                f"Aluno {state.actor.user_id} não pertence ao grupo {state.group_id}"
            )
    return state


@_timed
def validate_input(state: MatchingState, deps: NodeDeps) -> MatchingState:
    state.enter(Stage.VALIDATE_INPUT)
    ok, message = validate_identifier(state.group_id, field_name="group_id")
    if not ok:
        return state.fail(message)
    ok, message = validate_top_n(state.top_n)
    if not ok:
        return state.fail(message)
    return state


@_timed
def load_context(state: MatchingState, deps: NodeDeps) -> MatchingState:
    """Carrega fatos da fonte da verdade (§41)."""
    state.enter(Stage.LOAD_CONTEXT)
    state.group = deps.datasource.get_group(state.group_id)
    if state.group.has_advisor:
        return state.fail(f"Grupo {state.group_id} já possui orientador")

    projects = deps.datasource.list_projects_by_group(state.group_id)
    ordered = sorted(projects, key=lambda p: (p.submitted, p.version), reverse=True)
    state.project = ordered[0] if ordered else None

    state.policy = deps.datasource.get_course_policy(state.group.course_id)
    state.professors = deps.datasource.list_professors()

    for professor in state.professors:
        availability = professor.availability
        if availability is None:
            try:
                availability = deps.datasource.get_availability(professor.professor_id)
            except Exception as exc:  # noqa: BLE001
                state.warnings.append(f"{professor.professor_id}: disponibilidade ausente ({exc})")
                continue
        state.availabilities[professor.professor_id] = availability

    if not state.professors:
        return state.fail("Nenhum professor cadastrado na fonte de dados")
    return state


@_timed
def retrieve_knowledge(state: MatchingState, deps: NodeDeps) -> MatchingState:
    """Multi-step retrieval na base de matching, em forma afirmativa (Agentic RAG)."""
    state.enter(Stage.RETRIEVE_KNOWLEDGE)
    theme = (state.project.main_area if state.project else None) or (
        state.group.theme if state.group else ""
    )
    filters = build_filters(
        state.actor.access_level,
        domain=KnowledgeDomain.MATCHING,
        course_id=state.actor.course_id,
    )
    retrieval = deps.retriever.multi_step(
        [
            "pesos e critérios de compatibilidade entre grupo e orientador",
            f"aderência temática em {theme}" if theme else "aderência temática",
            "critérios de desempate no ranking de orientadores",
        ],
        filters,
        top_k=4,
    )
    state.retrieved_evidence = deps.retriever.to_evidence(retrieval)
    if not retrieval.hit:
        state.warnings.append(
            "Nenhuma evidência de metodologia recuperada; explicações ficarão sem fundamentação "
            "documental."
        )
    return state


@_timed
def apply_hard_constraints(state: MatchingState, deps: NodeDeps) -> MatchingState:
    """Fase 2: código elimina o impossível antes de qualquer semântica (§59)."""
    state.enter(Stage.APPLY_HARD_CONSTRAINTS)
    assert state.group is not None and state.policy is not None
    eligible, rejected = filter_eligible(
        state.professors, state.availabilities, state.group, state.policy
    )
    state.eligible_candidates = [p.professor_id for p in eligible]
    state.rejected = rejected
    if not eligible:
        # A mensagem precisa dizer QUAL restrição barrou, senão o coordenador não sabe se o
        # problema é o grupo (incompleto) ou a oferta (sem vagas) — ações completamente
        # diferentes. Agregamos os motivos mais frequentes.
        counter: dict[str, int] = {}
        for item in rejected:
            for reason in item.blocking_reasons:
                counter[reason] = counter.get(reason, 0) + 1
        top = sorted(counter.items(), key=lambda kv: kv[1], reverse=True)[:3]
        detail = "; ".join(f"{reason} ({count}x)" for reason, count in top)
        return state.fail(
            "Nenhum professor elegível após as restrições obrigatórias. "
            f"Motivos predominantes: {detail or 'não informado'}"
        )
    return state


@_timed
def retrieve_candidates_node(state: MatchingState, deps: NodeDeps) -> MatchingState:
    """Fase 3: busca vetorial reduz o pool (§18.2)."""
    state.enter(Stage.RETRIEVE_CANDIDATES)
    assert state.group is not None
    eligible = [p for p in state.professors if p.professor_id in set(state.eligible_candidates)]
    scoring_context = build_scoring_context(
        [state.group], eligible, [state.project] if state.project else None
    )
    candidates = retrieve_candidates(
        state.group,
        eligible,
        scoring_context,
        top_n=min(deps.context.settings.candidate_pool_size, len(eligible)),
        project=state.project,
    )
    state.candidate_pool = [professor.professor_id for professor, _ in candidates]
    deps.context.caches.matching.put(f"scoring_ctx:{state.request_id}", scoring_context)
    return state


@_timed
def calculate_scores(state: MatchingState, deps: NodeDeps) -> MatchingState:
    """Fase 4: multi-score por dimensão."""
    state.enter(Stage.CALCULATE_SCORES)
    assert state.group is not None
    weights = deps.context.weights
    if state.weights_profile:
        from ..config import get_weights

        weights = get_weights(state.weights_profile)

    scoring_context = deps.context.caches.matching.get(f"scoring_ctx:{state.request_id}")
    if scoring_context is None:
        eligible = [p for p in state.professors if p.professor_id in set(state.candidate_pool)]
        scoring_context = build_scoring_context(
            [state.group], eligible, [state.project] if state.project else None
        )

    by_id = {p.professor_id: p for p in state.professors}
    group_areas = (
        [state.project.main_area]
        if state.project and state.project.main_area
        else state.group.keywords
    )

    scored: list[tuple] = []
    for professor_id in state.candidate_pool[: deps.context.settings.scoring_pool_size]:
        professor = by_id[professor_id]
        dimension_scores = score_pair(
            state.group,
            professor,
            scoring_context,
            availability=state.availabilities.get(professor_id),
            project=state.project,
            group_areas=[a for a in group_areas if a],
        )
        scored.append((professor, dimension_scores, weighted_score(dimension_scores, weights)))

    deps.context.caches.matching.put(f"scored:{state.request_id}", scored)
    return state


@_timed
def rerank_node(state: MatchingState, deps: NodeDeps) -> MatchingState:
    """Fase 5: pesos, carga, preferência e corte por score mínimo."""
    state.enter(Stage.RERANK)
    weights = deps.context.weights
    if state.weights_profile:
        from ..config import get_weights

        weights = get_weights(state.weights_profile)
    scored = deps.context.caches.matching.get(f"scored:{state.request_id}") or []
    state.scores = rerank(
        scored,
        weights,
        availabilities=state.availabilities,
        project=state.project,
        policy=RerankingPolicy.from_config(),
        limit=state.top_n,
    )
    if not state.scores:
        state.warnings.append(
            "Nenhum candidato superou o score mínimo de recomendação; ranking vazio."
        )
    return state


@_timed
def generate_explanations(state: MatchingState, deps: NodeDeps) -> MatchingState:
    """Fase 6: LLM recebe apenas grupo, candidato, scores e evidências."""
    state.enter(Stage.GENERATE_EXPLANATIONS)
    if not state.explain or not state.scores:
        return state
    from ..skills.professor_recommendation import ProfessorRecommendationSkill
    from ..skills.base import SkillResult
    from ..tools.registry import ToolRegistry

    skill = ProfessorRecommendationSkill(deps.context, ToolRegistry(deps.context))
    holder: SkillResult = SkillResult(ok=True)
    assert state.group is not None
    for recommendation in state.scores[: deps.context.settings.explanation_pool_size]:
        skill._explain(recommendation, state.group, state.retrieved_evidence, holder)
    state.warnings.extend(holder.warnings)
    return state


@_timed
def guardrails_node(state: MatchingState, deps: NodeDeps) -> MatchingState:
    """Fase 7: validação independente do resultado."""
    state.enter(Stage.GUARDRAILS)
    assert state.group is not None and state.policy is not None
    weights = deps.context.weights
    if state.weights_profile:
        from ..config import get_weights

        weights = get_weights(state.weights_profile)

    state.versions = deps.context.refresh_versions().model_copy(
        update={
            "weights_version": weights.name,
            "policy_version": state.policy.policy_version,
        }
    )
    result = MatchingResult(
        request_id=state.request_id,
        group_id=state.group_id,
        recommendations=state.scores,
        eligible_count=len(state.eligible_candidates),
        rejected=state.rejected,
        weights=weights.as_dict(),
        versions=state.versions,
        mode="llm" if deps.context.settings.llm_enabled else "deterministic",
    )
    report = business_rules.validate_matching_result(
        result,
        state.group,
        state.availabilities,
        state.policy,
        set(state.eligible_candidates),
    )
    result.guardrail_results = report.messages()
    state.warnings.extend(report.warnings)

    if not report.passed:
        blocked = {
            r.professor_id
            for r in result.recommendations
            if any(r.professor_id in violation for violation in report.violations)
        }
        result.recommendations = [
            r for r in result.recommendations if r.professor_id not in blocked
        ]
        for index, recommendation in enumerate(result.recommendations, start=1):
            recommendation.rank = index
        state.scores = result.recommendations
        log_event(
            "orchestrator.guardrail_violation",
            group_id=state.group_id,
            removed=sorted(blocked),
        )

    state.final_result = result
    # Exceção de capacidade gera revisão humana obrigatória (§39).
    state.requires_human_review = bool(report.warnings) or not report.passed
    return state


@_timed
def human_review(state: MatchingState, deps: NodeDeps) -> MatchingState:
    """Nó de intervenção humana. Não decide — apenas marca e registra (§39)."""
    state.enter(Stage.HUMAN_REVIEW)
    if not state.requires_human_review:
        return state
    deps.context.audit.log(
        state.actor,
        "matching_requires_human_review",
        "GrupoTcc",
        state.group_id,
        request_id=state.request_id,
        warnings=state.warnings,
    )
    log_event(
        "orchestrator.human_review_required",
        group_id=state.group_id,
        request_id=state.request_id,
    )
    return state


@_timed
def persist_result(state: MatchingState, deps: NodeDeps) -> MatchingState:
    """Fase 8: persistência auditável de TODOS os pares (§24)."""
    state.enter(Stage.PERSIST_RESULT)
    if state.final_result is None:
        return state.fail("Sem resultado para persistir")
    deps.context.audit.record_matching(
        state.final_result, [e.source for e in state.retrieved_evidence]
    )
    deps.context.audit.log(
        state.actor,
        "persist_matching_result",
        "GrupoTcc",
        state.group_id,
        request_id=state.request_id,
        recommendations=len(state.final_result.recommendations),
        records=len(deps.context.audit.records_for(state.group_id)),
    )
    deps.context.caches.matching.put(f"group:{state.group_id}", state.final_result)
    # Limpa os artefatos intermediários desta execução.
    deps.context.caches.matching.invalidate(f"scoring_ctx:{state.request_id}")
    deps.context.caches.matching.invalidate(f"scored:{state.request_id}")
    # O estágio END é marcado pelo grafo, após o último nó: trocá-lo aqui faria o histórico
    # registrar "END" no lugar de "persist_result" e perderíamos o rastro desta fase.
    return state


WORKFLOW: tuple[Node, ...] = (
    authenticate,
    validate_input,
    load_context,
    retrieve_knowledge,
    apply_hard_constraints,
    retrieve_candidates_node,
    calculate_scores,
    rerank_node,
    generate_explanations,
    guardrails_node,
    human_review,
    persist_result,
)
