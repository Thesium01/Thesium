"""Validation/Evaluation Agent. Espec. §5.3, §28 (avaliação) e §29 (testes).

Usado em desenvolvimento e auditoria. Responsabilidades do §5.3: validar formato, detectar
justificativa sem evidência, comparar decisão contra regras, avaliar qualidade e gerar
métricas. **Não substitui guardrails determinísticos** — ele os audita.

Métricas do §28: Precision@K, Recall@K, MRR, NDCG@K, acceptance rate, human agreement.
"""

from __future__ import annotations

import json
import math
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

from ..config import DATA_DIR
from ..models.match import MatchingResult
from ..observability.logging import log_event
from ..tools.registry import ToolContext


@dataclass
class EvalCase:
    """Caso do dataset de avaliação (§28: grupo, professor, relevância esperada, label humano).

    Um dataset de matching precisa de três tipos de expectativa, não só de relevância:

    * `relevant_professor_ids` — quem deveria aparecer (métricas de ranking);
    * `must_not_appear_professor_ids` — quem NÃO pode aparecer por restrição obrigatória.
      Sem isso, o dataset pune o comportamento correto: se o especialista natural do tema
      está sem vaga, excluí-lo é acerto, não erro;
    * `expects_blocked` — casos em que a resposta certa é o matching nem rodar (ex.: grupo
      incompleto). Contabilizar isso como falha de execução esconderia uma regra funcionando.
    """

    group_id: str
    relevant_professor_ids: list[str]
    expected_top1: str | None = None
    must_not_appear_professor_ids: list[str] = field(default_factory=list)
    expects_blocked: bool = False
    human_label: str | None = None
    notes: str = ""


@dataclass
class RankingMetrics:
    precision_at_k: float = 0.0
    recall_at_k: float = 0.0
    mrr: float = 0.0
    ndcg_at_k: float = 0.0
    top1_hit: bool = False
    k: int = 3

    def as_dict(self) -> dict[str, Any]:
        return {
            "k": self.k,
            "precision_at_k": round(self.precision_at_k, 4),
            "recall_at_k": round(self.recall_at_k, 4),
            "mrr": round(self.mrr, 4),
            "ndcg_at_k": round(self.ndcg_at_k, 4),
            "top1_hit": self.top1_hit,
        }


@dataclass
class ValidationFindings:
    format_errors: list[str] = field(default_factory=list)
    ungrounded_justifications: list[str] = field(default_factory=list)
    rule_conflicts: list[str] = field(default_factory=list)
    missing_evidence: list[str] = field(default_factory=list)

    @property
    def clean(self) -> bool:
        return not (
            self.format_errors
            or self.ungrounded_justifications
            or self.rule_conflicts
            or self.missing_evidence
        )

    def as_dict(self) -> dict[str, Any]:
        return {
            "clean": self.clean,
            "format_errors": self.format_errors,
            "ungrounded_justifications": self.ungrounded_justifications,
            "rule_conflicts": self.rule_conflicts,
            "missing_evidence": self.missing_evidence,
        }


class EvaluationAgent:
    """Auditor do pipeline. Puramente determinístico — auditar com LLM seria circular."""

    name = "evaluation_agent"

    def __init__(self, context: ToolContext) -> None:
        self.context = context

    # ------------------------------------------------------------- validação

    def validate(self, result: MatchingResult) -> ValidationFindings:
        findings = ValidationFindings()

        if not result.group_id:
            findings.format_errors.append("MatchingResult sem group_id")
        if abs(sum(result.weights.values()) - 1.0) > 1e-6 and result.weights:
            findings.format_errors.append(
                f"Pesos somam {sum(result.weights.values()):.6f}, esperado 1.0"
            )

        # O ranking tem de ser exatamente 1..N, em ordem, com scores não crescentes. Checar
        # apenas duplicidade deixaria passar rank fora de sequência (ex.: 99 na 1ª posição).
        ranks = [r.rank for r in result.recommendations]
        expected_ranks = list(range(1, len(result.recommendations) + 1))
        if ranks != expected_ranks:
            findings.format_errors.append(
                f"Sequência de rank inválida: esperado {expected_ranks}, veio {ranks}"
            )

        previous_score = 1.0
        for recommendation in result.recommendations:
            label = recommendation.professor_id
            if recommendation.score > previous_score + 1e-9:
                findings.format_errors.append(
                    f"{label}: ranking não monotônico "
                    f"({recommendation.score} acima do anterior {previous_score})"
                )
            previous_score = recommendation.score

            if not 0.0 <= recommendation.score <= 1.0:
                findings.format_errors.append(f"{label}: score fora de [0,1]")
            for name, value in recommendation.scores.as_dict().items():
                if not 0.0 <= value <= 1.0:
                    findings.format_errors.append(f"{label}: dimensão {name} fora de [0,1]")

            if recommendation.explanation and not recommendation.evidence:
                findings.ungrounded_justifications.append(
                    f"{label}: explicação textual sem evidência anexada"
                )
            if not recommendation.reasons:
                findings.missing_evidence.append(f"{label}: sem reasons por dimensão")

            blocking = [c for c in recommendation.constraints if not c.passed and c.blocking]
            if blocking:
                findings.rule_conflicts.append(
                    f"{label}: recomendado apesar de violar {[c.rule for c in blocking]}"
                )

        violations = [g for g in result.guardrail_results if g.startswith("VIOLATION")]
        findings.rule_conflicts.extend(violations)

        log_event(
            "evaluation.validate",
            group_id=result.group_id,
            clean=findings.clean,
            format_errors=len(findings.format_errors),
            rule_conflicts=len(findings.rule_conflicts),
        )
        return findings

    # --------------------------------------------------------------- métricas

    @staticmethod
    def ranking_metrics(result: MatchingResult, case: EvalCase, k: int = 3) -> RankingMetrics:
        predicted = [r.professor_id for r in result.recommendations[:k]]
        relevant = set(case.relevant_professor_ids)
        if not relevant:
            return RankingMetrics(k=k)

        hits = [p for p in predicted if p in relevant]
        precision = len(hits) / len(predicted) if predicted else 0.0
        recall = len(hits) / len(relevant)

        mrr = 0.0
        for position, professor_id in enumerate(predicted, start=1):
            if professor_id in relevant:
                mrr = 1.0 / position
                break

        dcg = sum(
            1.0 / math.log2(position + 1)
            for position, professor_id in enumerate(predicted, start=1)
            if professor_id in relevant
        )
        ideal = sum(
            1.0 / math.log2(position + 1)
            for position in range(1, min(len(relevant), k) + 1)
        )
        ndcg = dcg / ideal if ideal else 0.0

        return RankingMetrics(
            precision_at_k=precision,
            recall_at_k=recall,
            mrr=mrr,
            ndcg_at_k=ndcg,
            top1_hit=bool(predicted) and predicted[0] == (case.expected_top1 or predicted[0])
            and (case.expected_top1 is not None),
            k=k,
        )

    # ------------------------------------------------------------- dataset

    @staticmethod
    def load_dataset(path: Path | None = None) -> list[EvalCase]:
        target = path or DATA_DIR / "eval" / "matching_eval.json"
        if not target.exists():
            return []
        with target.open("r", encoding="utf-8") as handle:
            raw = json.load(handle)
        return [EvalCase(**item) for item in raw]

    def evaluate_dataset(
        self,
        runner: Any,
        actor: Any,
        *,
        k: int = 3,
        path: Path | None = None,
    ) -> dict[str, Any]:
        """Roda o dataset e agrega as métricas do §28.

        `runner(actor, group_id) -> MatchingResult | None` desacopla a avaliação da forma
        como o matching é disparado (skill, tool, API ou baseline).
        """
        cases = self.load_dataset(path)
        if not cases:
            return {"cases": 0, "note": "Dataset de avaliação ausente ou vazio."}

        per_case: list[dict[str, Any]] = []
        aggregate = {"precision_at_k": 0.0, "recall_at_k": 0.0, "mrr": 0.0, "ndcg_at_k": 0.0}
        clean_count = 0
        top1_hits = 0
        top1_applicable = 0
        ranked_cases = 0
        constraint_checked = 0
        constraint_respected = 0
        blocked_expected = 0
        blocked_correct = 0

        for case in cases:
            result = runner(actor, case.group_id)

            if case.expects_blocked:
                blocked_expected += 1
                correct = result is None or not result.recommendations
                if correct:
                    blocked_correct += 1
                per_case.append(
                    {
                        "group_id": case.group_id,
                        "kind": "constraint_block",
                        "expected": "matching barrado por pré-condição",
                        "observed": "barrado" if correct else "recomendações produzidas",
                        "passed": correct,
                    }
                )
                continue

            if result is None:
                per_case.append(
                    {
                        "group_id": case.group_id,
                        "kind": "ranking",
                        "error": "matching não produzido, mas o caso esperava recomendações",
                        "passed": False,
                    }
                )
                continue

            predicted = [r.professor_id for r in result.recommendations[:k]]
            findings = self.validate(result)
            entry: dict[str, Any] = {
                "group_id": case.group_id,
                "kind": "ranking",
                "predicted": predicted,
                "relevant": case.relevant_professor_ids,
                "validation": findings.as_dict(),
            }

            if case.must_not_appear_professor_ids:
                constraint_checked += 1
                all_recommended = {r.professor_id for r in result.recommendations}
                leaked = sorted(all_recommended & set(case.must_not_appear_professor_ids))
                entry["constraint_violations"] = leaked
                if not leaked:
                    constraint_respected += 1

            if case.relevant_professor_ids:
                ranked_cases += 1
                metrics = self.ranking_metrics(result, case, k=k)
                entry["metrics"] = metrics.as_dict()
                for key in aggregate:
                    aggregate[key] += getattr(metrics, key)
                if case.expected_top1 is not None:
                    top1_applicable += 1
                    if metrics.top1_hit:
                        top1_hits += 1
                clean_count += 1 if findings.clean else 0

            per_case.append(entry)

        if ranked_cases:
            for key in aggregate:
                aggregate[key] = round(aggregate[key] / ranked_cases, 4)

        summary = {
            "cases": len(cases),
            "ranking_cases": ranked_cases,
            "k": k,
            **aggregate,
            # Só entra na acurácia de top-1 o caso que declara um top-1 esperado. Quando dois
            # candidatos são igualmente aceitáveis, exigir uma ordem específica seria ruído.
            "top1_accuracy": round(top1_hits / top1_applicable, 4) if top1_applicable else None,
            "top1_applicable_cases": top1_applicable,
            "clean_rate": round(clean_count / ranked_cases, 4) if ranked_cases else 0.0,
            "constraint_compliance": (
                round(constraint_respected / constraint_checked, 4) if constraint_checked else None
            ),
            "constraint_cases": constraint_checked,
            "blocking_accuracy": (
                round(blocked_correct / blocked_expected, 4) if blocked_expected else None
            ),
            "blocking_cases": blocked_expected,
            "per_case": per_case,
        }
        log_event("evaluation.dataset", **{k: v for k, v in summary.items() if k != "per_case"})
        return summary

    @staticmethod
    def compare_configurations(results: dict[str, dict[str, Any]]) -> dict[str, Any]:
        """Comparação exigida pelo §58: baseline vs embedding vs embedding+LLM vs agentic."""
        ordered = sorted(
            results.items(), key=lambda kv: kv[1].get("ndcg_at_k", 0.0), reverse=True
        )
        best = ordered[0][0] if ordered else None
        return {
            "ranking": [
                {
                    "configuration": name,
                    "ndcg_at_k": payload.get("ndcg_at_k"),
                    "precision_at_k": payload.get("precision_at_k"),
                    "mrr": payload.get("mrr"),
                    "clean_rate": payload.get("clean_rate"),
                }
                for name, payload in ordered
            ],
            "best": best,
            "note": (
                "Se o ganho da configuração agêntica sobre o baseline determinístico não for "
                "material, a espec. §58 recomenda manter a solução mais simples."
            ),
        }
