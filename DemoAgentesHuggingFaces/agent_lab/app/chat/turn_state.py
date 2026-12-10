"""Turno corrente, visível às tools chamadas pelo ciclo do modelo."""

from __future__ import annotations

from contextvars import ContextVar
from typing import Any

current_message: ContextVar[str] = ContextVar("thesium_turn_message", default="")
current_session: ContextVar[Any] = ContextVar("thesium_turn_session", default=None)
