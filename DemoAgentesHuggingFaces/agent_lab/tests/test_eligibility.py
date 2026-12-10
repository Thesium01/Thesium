"""Unit tests de elegibilidade. Espec. §29 (unit tests: eligibility)."""

from __future__ import annotations

import pytest

from app.matching.eligibility import check_schedule_conflict, evaluate_professor, filter_eligible
from app.models.professor import AvailabilityProfile, ProfessorProfile, TimeSlot, Weekday
from app.models.project import CoursePolicy
from app.models.student import GroupProfile


def make_professor(professor_id: str = "P1", **kwargs) -> ProfessorProfile:
    defaults = {
        "professor_id": professor_id,
        "name": "Prof. Teste",
        "course_ids": ["SIS"],
        "research_areas": ["Inteligência Artificial"],
        "technologies": ["Python"],
    }
    return ProfessorProfile(**{**defaults, **kwargs})


def make_availability(professor_id: str = "P1", **kwargs) -> AvailabilityProfile:
    defaults = {
        "professor_id": professor_id,
        "capacity": 3,
        "current_orientations": 0,
        "accepts_orientation": True,
        "active": True,
    }
    return AvailabilityProfile(**{**defaults, **kwargs})


def make_group(**kwargs) -> GroupProfile:
    defaults = {
        "group_id": "G1",
        "title": "Grupo teste",
        "theme": "Aprendizado de máquina",
        "course_id": "SIS",
        "member_ids": ["A1", "A2"],
        "min_members": 2,
    }
    return GroupProfile(**{**defaults, **kwargs})


POLICY = CoursePolicy(max_orientations_per_professor=3, min_group_members=2, max_group_members=5)


def test_professor_completo_e_elegivel():
    result = evaluate_professor(make_professor(), make_availability(), make_group(), POLICY)
    assert result.eligible
    assert result.blocking_reasons == []


def test_professor_inativo_e_inelegivel():
    result = evaluate_professor(
        make_professor(), make_availability(active=False), make_group(), POLICY
    )
    assert not result.eligible
    assert any("inativo" in reason for reason in result.blocking_reasons)


def test_professor_que_nao_aceita_orientacao_e_inelegivel():
    result = evaluate_professor(
        make_professor(), make_availability(accepts_orientation=False), make_group(), POLICY
    )
    assert not result.eligible


def test_capacidade_atingida_bloqueia():
    result = evaluate_professor(
        make_professor(),
        make_availability(capacity=2, current_orientations=2),
        make_group(),
        POLICY,
    )
    assert not result.eligible
    assert any("Capacidade atingida" in reason for reason in result.blocking_reasons)


def test_curso_diferente_bloqueia_quando_politica_exige():
    result = evaluate_professor(
        make_professor(course_ids=["ADM"]), make_availability(), make_group(), POLICY
    )
    assert not result.eligible
    assert any("curso" in reason for reason in result.blocking_reasons)


def test_curso_diferente_passa_quando_politica_nao_exige():
    policy = POLICY.model_copy(update={"require_same_course": False})
    result = evaluate_professor(
        make_professor(course_ids=["ADM"]), make_availability(), make_group(), policy
    )
    assert result.eligible


def test_grupo_incompleto_bloqueia_com_minimo_efetivo():
    group = make_group(member_ids=["A1"], min_members=2)
    result = evaluate_professor(make_professor(), make_availability(), group, POLICY)
    assert not result.eligible
    reason = next(r for r in result.blocking_reasons if "incompleto" in r)
    assert "1 de 2" in reason


def test_grupo_com_orientador_bloqueia():
    group = make_group(advisor_id="P9")
    result = evaluate_professor(make_professor(), make_availability(), group, POLICY)
    assert not result.eligible


def test_professor_bloqueado_por_impedimento():
    policy = POLICY.model_copy(update={"blocked_professor_ids": ["P1"]})
    result = evaluate_professor(make_professor(), make_availability(), make_group(), policy)
    assert not result.eligible


def test_limite_institucional_nao_bloqueia_quando_excecao_permitida():
    """A exceção do §39 transforma a violação em revisão humana, não em bloqueio."""
    policy = POLICY.model_copy(update={"allow_over_capacity_with_approval": True})
    result = evaluate_professor(
        make_professor(),
        make_availability(capacity=5, current_orientations=4),
        make_group(),
        policy,
    )
    assert result.eligible
    limit_constraint = next(c for c in result.constraints if c.rule == "policy.max_orientations")
    assert not limit_constraint.passed
    assert not limit_constraint.blocking


def test_limite_institucional_bloqueia_quando_excecao_proibida():
    policy = POLICY.model_copy(update={"allow_over_capacity_with_approval": False})
    result = evaluate_professor(
        make_professor(),
        make_availability(capacity=5, current_orientations=4),
        make_group(),
        policy,
    )
    assert not result.eligible


@pytest.mark.parametrize(
    "professor_slots,required_slots,expect_conflict",
    [
        ([], [], False),
        ([], [TimeSlot(day=Weekday.MONDAY, start="18:00", end="20:00")], True),
        (
            [TimeSlot(day=Weekday.MONDAY, start="18:00", end="20:00")],
            [TimeSlot(day=Weekday.MONDAY, start="19:00", end="21:00")],
            False,
        ),
        (
            [TimeSlot(day=Weekday.MONDAY, start="18:00", end="20:00")],
            [TimeSlot(day=Weekday.TUESDAY, start="18:00", end="20:00")],
            True,
        ),
        (
            [TimeSlot(day=Weekday.MONDAY, start="18:00", end="19:00")],
            [TimeSlot(day=Weekday.MONDAY, start="19:00", end="20:00")],
            True,
        ),
    ],
)
def test_conflito_de_agenda_e_deterministico(professor_slots, required_slots, expect_conflict):
    """§46: nunca usar LLM para decidir se duas agendas colidem."""
    assert check_schedule_conflict(professor_slots, required_slots) is expect_conflict


def test_filter_eligible_separa_e_explica():
    professors = [
        make_professor("P1"),
        make_professor("P2"),
        make_professor("P3", course_ids=["ADM"]),
    ]
    availabilities = {
        "P1": make_availability("P1"),
        "P2": make_availability("P2", capacity=1, current_orientations=1),
        "P3": make_availability("P3"),
    }
    eligible, rejected = filter_eligible(professors, availabilities, make_group(), POLICY)
    assert [p.professor_id for p in eligible] == ["P1"]
    assert {r.professor_id for r in rejected} == {"P2", "P3"}
    assert all(r.blocking_reasons for r in rejected)


def test_disponibilidade_desconhecida_e_inelegivel_por_precaucao():
    professors = [make_professor("P1")]
    eligible, rejected = filter_eligible(professors, {}, make_group(), POLICY)
    assert eligible == []
    assert rejected[0].professor_id == "P1"
