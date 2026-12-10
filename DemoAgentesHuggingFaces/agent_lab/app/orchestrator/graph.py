"""Orquestrador manual. Espec. §14 e §54 etapa 8.

A espec. manda implementar primeiro uma versão manual para entender o conceito e migrar
para LangGraph depois. `MatchingGraph` executa a sequência de nós, para no primeiro erro,
registra o histórico e devolve o estado — mesma semântica de um `StateGraph` linear.

`to_langgraph()` mostra a migração: como os nós já têm assinatura `(state) -> state`, a
tradução é mecânica.
"""

from __future__ import annotations

from typing import Any, Iterable

from ..models.common import Actor
from ..observability.logging import log_event, metrics
from ..tools.registry import ToolContext
from .nodes import WORKFLOW, Node, NodeDeps
from .state import MatchingState, Stage


class MatchingGraph:
    """Workflow reproduzível com estado persistido durante a execução (§57)."""

    def __init__(self, context: ToolContext, workflow: Iterable[Node] | None = None) -> None:
        self.deps = NodeDeps(context=context)
        self.workflow: tuple[Node, ...] = tuple(workflow or WORKFLOW)

    def run(
        self,
        actor: Actor,
        group_id: str,
        *,
        top_n: int = 5,
        explain: bool = True,
        weights_profile: str | None = None,
    ) -> MatchingState:
        state = MatchingState(
            actor=actor,
            group_id=group_id,
            top_n=top_n,
            explain=explain,
            weights_profile=weights_profile,
        )
        log_event(
            "orchestrator.start",
            request_id=state.request_id,
            trace_id=state.trace_id,
            actor=actor.user_id,
            role=actor.role.value,
            group_id=group_id,
        )

        for node in self.workflow:
            state = node(state, self.deps)
            if state.failed:
                metrics().errors += 1
                log_event(
                    "orchestrator.failed",
                    request_id=state.request_id,
                    stage=state.stage.value,
                    errors=state.errors,
                )
                return state

        state.enter(Stage.END)
        state.record(Stage.END, ok=True)
        log_event(
            "orchestrator.completed",
            request_id=state.request_id,
            recommendations=len(state.scores),
            requires_human_review=state.requires_human_review,
            stages=len(state.history),
        )
        return state

    def replay(self, state: MatchingState) -> dict[str, Any]:
        """Reprodução auditável: versões exatas + histórico de estágios (§24, §43)."""
        return {
            "request_id": state.request_id,
            "versions": state.versions.model_dump(mode="json"),
            "weights": state.final_result.weights if state.final_result else {},
            "stages": [
                {"stage": r.stage.value, "ok": r.ok, "latency_ms": r.latency_ms, **r.detail}
                for r in state.history
            ],
            "evidence_sources": [e.source for e in state.retrieved_evidence],
            "eligible": state.eligible_candidates,
            "rejected": [
                {"professor_id": r.professor_id, "reasons": r.blocking_reasons}
                for r in state.rejected
            ],
        }

    @staticmethod
    def to_langgraph_blueprint() -> dict[str, Any]:
        """Plano de migração para LangGraph (§14, §54 etapa 8).

        Os nós de `nodes.py` já são funções `(state, deps) -> state`. Com
        `functools.partial(node, deps=deps)` cada um se torna um nó válido de `StateGraph`,
        e `MatchingState` (Pydantic) serve como schema de estado direto.
        """
        return {
            "state_schema": "app.orchestrator.state.MatchingState",
            "entry_point": Stage.AUTHENTICATE.value,
            "nodes": [node.__wrapped__.__name__ if hasattr(node, "__wrapped__") else node.__name__ for node in WORKFLOW],
            "edges": [
                (Stage.AUTHENTICATE.value, Stage.VALIDATE_INPUT.value),
                (Stage.VALIDATE_INPUT.value, Stage.LOAD_CONTEXT.value),
                (Stage.LOAD_CONTEXT.value, Stage.RETRIEVE_KNOWLEDGE.value),
                (Stage.RETRIEVE_KNOWLEDGE.value, Stage.APPLY_HARD_CONSTRAINTS.value),
                (Stage.APPLY_HARD_CONSTRAINTS.value, Stage.RETRIEVE_CANDIDATES.value),
                (Stage.RETRIEVE_CANDIDATES.value, Stage.CALCULATE_SCORES.value),
                (Stage.CALCULATE_SCORES.value, Stage.RERANK.value),
                (Stage.RERANK.value, Stage.GENERATE_EXPLANATIONS.value),
                (Stage.GENERATE_EXPLANATIONS.value, Stage.GUARDRAILS.value),
                (Stage.GUARDRAILS.value, Stage.HUMAN_REVIEW.value),
                (Stage.HUMAN_REVIEW.value, Stage.PERSIST_RESULT.value),
                (Stage.PERSIST_RESULT.value, "END"),
            ],
            "conditional_edges": {
                Stage.GUARDRAILS.value: {
                    "requires_human_review == True": Stage.HUMAN_REVIEW.value,
                    "requires_human_review == False": Stage.PERSIST_RESULT.value,
                }
            },
            "note": (
                "Migração: `StateGraph(MatchingState)` + "
                "`graph.add_node(name, partial(node, deps=deps))`. A lógica dos nós não muda."
            ),
        }
