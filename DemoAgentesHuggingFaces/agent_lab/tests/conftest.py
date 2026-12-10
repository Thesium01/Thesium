"""Fixtures compartilhadas. Espec. §29."""

from __future__ import annotations

import logging
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from app.models.common import Actor, Role  # noqa: E402
from app.observability.logging import get_logger, reset_metrics  # noqa: E402
from app.runtime import Runtime  # noqa: E402


@pytest.fixture(scope="session", autouse=True)
def _quiet_logs() -> None:
    get_logger().setLevel(logging.CRITICAL)


@pytest.fixture(scope="module")
def runtime() -> Runtime:
    reset_metrics()
    return Runtime.build()


@pytest.fixture
def student() -> Actor:
    return Actor(
        user_id="U201",
        role=Role.STUDENT,
        name="Alice Moreira",
        course_id="SIS",
        student_id="A001",
        group_ids=("G001",),
    )


@pytest.fixture
def other_student() -> Actor:
    return Actor(
        user_id="U203",
        role=Role.STUDENT,
        name="Camila Duarte",
        course_id="SIS",
        student_id="A003",
        group_ids=("G002",),
    )


@pytest.fixture
def professor() -> Actor:
    return Actor(
        user_id="U103",
        role=Role.PROFESSOR,
        name="Prof. Carla Menezes",
        course_id="SIS",
        professor_id="P003",
    )


@pytest.fixture
def coordinator() -> Actor:
    return Actor(user_id="U001", role=Role.COORDINATOR, name="Coordenação", course_id="SIS")
