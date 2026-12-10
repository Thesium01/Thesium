"""Business guardrails: elegibilidade, capacidade, curso, conflito, status, período.

Espec. §17 (business guardrails) e §11 fase 7. Executados DEPOIS do ranking, como
verificação independente — não confiamos que a fase de elegibilidade foi aplicada.
"""

from __future__ import annotations

from dataclasses import dataclass, field

from ..models.match import MatchingResult, Recommendation
from ..models.professor import AvailabilityProfile
from ..models.project import CoursePolicy
from ..models.student import GroupProfile


@dataclass
class GuardrailReport:
    passed: bool = True
    violations: list[str] = field(default_factory=list)
    warnings: list[str] = field(default_factory=list)

    def violate(self, message: str) -> None:
        self.passed = False
        self.violations.append(message)

    def warn(self, message: str) -> None:
        self.warnings.append(message)

    def messages(self) -> list[str]:
        return [f"VIOLATION: {v}" for v in self.violations] + [f"WARNING: {w}" for w in self.warnings]


def validate_recommendation(
    recommendation: Recommendation,
    group: GroupProfile,
    availability: AvailabilityProfile | None,
    policy: CoursePolicy,
    eligible_ids: set[str],
) -> GuardrailReport:
    """§11 fase 7: candidato é elegível, score válido, evidência existe, regra não violada."""
    report = GuardrailReport()

    if recommendation.professor_id not in eligible_ids:
        report.violate(
            f"Professor {recommendation.professor_id} recomendado sem constar na lista de elegíveis"
        )

    if not 0.0 <= recommendation.score <= 1.0:
        report.violate(f"Score fora de [0,1]: {recommendation.score}")

    for name, value in recommendation.scores.as_dict().items():
        if not 0.0 <= value <= 1.0:
            report.violate(f"Score de dimensão '{name}' fora de [0,1]: {value}")

    if not recommendation.reasons:
        report.violate(
            f"Recomendação de {recommendation.professor_id} sem justificativa das dimensões"
        )

    if group.has_advisor:
        report.violate(f"Grupo {group.group_id} já possui orientador; matching não deveria rodar")

    if availability is None:
        report.violate(f"Disponibilidade de {recommendation.professor_id} desconhecida")
    else:
        if not availability.active:
            report.violate(f"Professor {recommendation.professor_id} inativo")
        if not availability.accepts_orientation:
            report.violate(f"Professor {recommendation.professor_id} não aceita orientação")
        if availability.capacity_reached:
            report.violate(f"Professor {recommendation.professor_id} sem vagas")
        if availability.current_orientations >= policy.max_orientations_per_professor:
            if policy.allow_over_capacity_with_approval:
                report.warn(
                    f"Professor {recommendation.professor_id} acima do limite institucional; "
                    "exige aprovação explícita do coordenador"
                )
            else:
                report.violate(
                    f"Professor {recommendation.professor_id} acima do limite institucional"
                )

    return report


def validate_matching_result(
    result: MatchingResult,
    group: GroupProfile,
    availabilities: dict[str, AvailabilityProfile],
    policy: CoursePolicy,
    eligible_ids: set[str],
) -> GuardrailReport:
    """Valida o resultado inteiro, incluindo monotonicidade do ranking."""
    report = GuardrailReport()

    if policy.require_submitted_proposal and not result.recommendations:
        report.warn("Nenhuma recomendação gerada; verifique se a proposta foi submetida")

    previous_score = 1.0
    for index, recommendation in enumerate(result.recommendations, start=1):
        if recommendation.rank != index:
            report.violate(
                f"Ranking inconsistente: posição {index} tem rank {recommendation.rank}"
            )
        if recommendation.score > previous_score + 1e-9:
            report.violate(
                f"Ranking não monotônico em rank {recommendation.rank}: "
                f"{recommendation.score} > {previous_score}"
            )
        previous_score = recommendation.score

        partial = validate_recommendation(
            recommendation,
            group,
            availabilities.get(recommendation.professor_id),
            policy,
            eligible_ids,
        )
        report.violations.extend(partial.violations)
        report.warnings.extend(partial.warnings)
        if not partial.passed:
            report.passed = False

    if sum(result.weights.values()) and abs(sum(result.weights.values()) - 1.0) > 1e-6:
        report.violate(f"Pesos não somam 1: {sum(result.weights.values())}")

    return report


def validate_assignment_preconditions(
    group: GroupProfile,
    availability: AvailabilityProfile | None,
    policy: CoursePolicy,
) -> GuardrailReport:
    """Pré-condições para efetivar uma alocação. Bloqueio antes de qualquer escrita."""
    report = GuardrailReport()
    if group.has_advisor:
        report.violate(f"Grupo {group.group_id} já orientado")
    if not group.is_complete or len(group.member_ids) < policy.min_group_members:
        report.violate(f"Grupo {group.group_id} incompleto")
    if availability is None:
        report.violate("Disponibilidade do professor desconhecida")
        return report
    if availability.capacity_reached:
        report.violate("Professor sem vaga disponível")
    if availability.current_orientations >= policy.max_orientations_per_professor:
        if policy.allow_over_capacity_with_approval:
            report.warn("Alocação acima do limite institucional: requer aprovação registrada")
        else:
            report.violate("Alocação excede limite institucional")
    return report
