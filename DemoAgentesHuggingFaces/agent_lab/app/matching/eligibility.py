"""Fase 2 do matching: hard constraints. Espec. §11, §46, §55.2, §55.5.

Tudo aqui é código. O LLM nunca decide elegibilidade, capacidade ou colisão de agenda.
Similaridade vetorial **não** substitui hard constraint (§55.5).
"""

from __future__ import annotations

from ..models.match import ConstraintResult, EligibilityResult
from ..models.professor import AvailabilityProfile, ProfessorProfile, TimeSlot
from ..models.project import CoursePolicy
from ..models.student import GroupProfile


def check_schedule_conflict(
    professor_slots: list[TimeSlot], required_slots: list[TimeSlot]
) -> bool:
    """Retorna True se NÃO há nenhuma janela em comum. Cálculo determinístico (§46)."""
    if not required_slots:
        return False
    if not professor_slots:
        return True
    return not any(p.overlaps(r) for p in professor_slots for r in required_slots)


def evaluate_professor(
    professor: ProfessorProfile,
    availability: AvailabilityProfile,
    group: GroupProfile,
    policy: CoursePolicy,
    *,
    required_slots: list[TimeSlot] | None = None,
) -> EligibilityResult:
    """Avalia todas as hard constraints do §11 fase 2 e devolve o laudo completo.

    O laudo inclui as constraints que passaram: é isso que permite ao agente explicar
    "houve alguma restrição?" (§25 item 4) sem precisar de LLM.
    """
    constraints: list[ConstraintResult] = []

    constraints.append(
        ConstraintResult(
            rule="professor.active",
            passed=availability.active,
            reason="" if availability.active else "Professor inativo.",
        )
    )
    constraints.append(
        ConstraintResult(
            rule="professor.accepts_orientation",
            passed=availability.accepts_orientation,
            reason=""
            if availability.accepts_orientation
            else "Professor não está aceitando novas orientações.",
        )
    )
    capacity_ok = not availability.capacity_reached
    constraints.append(
        ConstraintResult(
            rule="professor.capacity",
            passed=capacity_ok,
            reason=""
            if capacity_ok
            else (
                f"Capacidade atingida: {availability.current_orientations}/"
                f"{availability.capacity} orientações."
            ),
        )
    )
    policy_limit_ok = availability.current_orientations < policy.max_orientations_per_professor
    constraints.append(
        ConstraintResult(
            rule="policy.max_orientations",
            passed=policy_limit_ok,
            reason=""
            if policy_limit_ok
            else (
                f"Limite institucional de {policy.max_orientations_per_professor} "
                "orientações por professor já alcançado."
            ),
            # Quando a política permite exceção mediante aprovação, a violação deixa de ser
            # bloqueante e passa a exigir human-in-the-loop (§39).
            blocking=not policy.allow_over_capacity_with_approval,
        )
    )
    not_blocked = professor.professor_id not in policy.blocked_professor_ids
    constraints.append(
        ConstraintResult(
            rule="policy.not_blocked",
            passed=not_blocked,
            reason="" if not_blocked else "Professor com impedimento institucional registrado.",
        )
    )

    course_ok = True
    if policy.require_same_course and group.course_id and professor.course_ids:
        course_ok = group.course_id in professor.course_ids
    constraints.append(
        ConstraintResult(
            rule="policy.same_course",
            passed=course_ok,
            reason="" if course_ok else "Professor não pertence ao curso do grupo.",
        )
    )

    # O mínimo efetivo é o mais restritivo entre a política do curso e o do próprio grupo.
    minimum_members = max(policy.min_group_members, group.min_members)
    group_complete = len(group.member_ids) >= minimum_members
    constraints.append(
        ConstraintResult(
            rule="group.complete",
            passed=group_complete,
            reason=""
            if group_complete
            else (
                f"Grupo incompleto: {len(group.member_ids)} de {minimum_members} "
                "integrante(s) necessários."
            ),
        )
    )
    group_size_ok = len(group.member_ids) <= policy.max_group_members
    constraints.append(
        ConstraintResult(
            rule="group.max_members",
            passed=group_size_ok,
            reason=""
            if group_size_ok
            else f"Grupo excede o máximo de {policy.max_group_members} integrantes.",
        )
    )
    no_advisor = not group.has_advisor
    constraints.append(
        ConstraintResult(
            rule="group.without_advisor",
            passed=no_advisor,
            reason="" if no_advisor else "Grupo já possui orientador atribuído.",
        )
    )

    schedule_conflict = check_schedule_conflict(availability.available_slots, required_slots or [])
    constraints.append(
        ConstraintResult(
            rule="schedule.compatible",
            passed=not schedule_conflict,
            reason="" if not schedule_conflict else "Conflito de agenda: nenhuma janela em comum.",
        )
    )

    eligible = all(c.passed for c in constraints if c.blocking)
    return EligibilityResult(
        professor_id=professor.professor_id, eligible=eligible, constraints=constraints
    )


def filter_eligible(
    professors: list[ProfessorProfile],
    availabilities: dict[str, AvailabilityProfile],
    group: GroupProfile,
    policy: CoursePolicy,
    *,
    required_slots: list[TimeSlot] | None = None,
) -> tuple[list[ProfessorProfile], list[EligibilityResult]]:
    """Fase 2: separa elegíveis de rejeitados. Rejeitados nunca chegam ao LLM (§18.2)."""
    eligible: list[ProfessorProfile] = []
    rejected: list[EligibilityResult] = []
    for professor in professors:
        availability = availabilities.get(professor.professor_id) or professor.availability
        if availability is None:
            rejected.append(
                EligibilityResult(
                    professor_id=professor.professor_id,
                    eligible=False,
                    constraints=[
                        ConstraintResult(
                            rule="professor.availability_known",
                            passed=False,
                            reason="Disponibilidade não informada — inelegível por precaução.",
                        )
                    ],
                )
            )
            continue
        result = evaluate_professor(
            professor, availability, group, policy, required_slots=required_slots
        )
        if result.eligible:
            eligible.append(professor)
        else:
            rejected.append(result)
    return eligible, rejected
