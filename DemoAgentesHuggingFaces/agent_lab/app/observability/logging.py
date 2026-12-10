"""Logging estruturado e métricas. Espec. §27 (observabilidade)."""

from __future__ import annotations

import json
import logging
import sys
import time
from contextlib import contextmanager
from dataclasses import dataclass, field
from typing import Any, Iterator

from ..config import get_settings

_LOGGER_NAME = "agent_lab"
_configured = False


class _JsonFormatter(logging.Formatter):
    def format(self, record: logging.LogRecord) -> str:
        payload: dict[str, Any] = {
            "ts": self.formatTime(record, "%Y-%m-%dT%H:%M:%S%z"),
            "level": record.levelname,
            "event": record.getMessage(),
        }
        extra = getattr(record, "fields", None)
        if isinstance(extra, dict):
            payload.update(extra)
        return json.dumps(payload, ensure_ascii=False, default=str)


def get_logger() -> logging.Logger:
    global _configured
    logger = logging.getLogger(_LOGGER_NAME)
    if not _configured:
        handler = logging.StreamHandler(sys.stderr)
        handler.setFormatter(_JsonFormatter())
        logger.addHandler(handler)
        logger.setLevel(getattr(logging, get_settings().log_level.upper(), logging.INFO))
        logger.propagate = False
        _configured = True
    return logger


def log_event(event: str, **fields: Any) -> None:
    get_logger().info(event, extra={"fields": fields})


@dataclass
class Metrics:
    """Métricas do espec. §27. Acumuladas em memória; exportáveis para CloudWatch depois."""

    llm_calls: int = 0
    tool_calls: int = 0
    retrieval_calls: int = 0
    retrieval_hits: int = 0
    retrieved_chunks: int = 0
    token_input: int = 0
    token_output: int = 0
    errors: int = 0
    guardrail_failures: int = 0
    human_interventions: int = 0
    latency_ms: float = 0.0
    per_tool_latency_ms: dict[str, float] = field(default_factory=dict)

    @property
    def retrieval_hit_rate(self) -> float:
        return self.retrieval_hits / self.retrieval_calls if self.retrieval_calls else 0.0

    def record_tool(self, tool: str, latency_ms: float) -> None:
        self.tool_calls += 1
        self.latency_ms += latency_ms
        self.per_tool_latency_ms[tool] = self.per_tool_latency_ms.get(tool, 0.0) + latency_ms

    def snapshot(self) -> dict[str, Any]:
        return {
            "llm_calls": self.llm_calls,
            "tool_calls": self.tool_calls,
            "retrieval_calls": self.retrieval_calls,
            "retrieval_hit_rate": round(self.retrieval_hit_rate, 4),
            "retrieved_chunks": self.retrieved_chunks,
            "token_input": self.token_input,
            "token_output": self.token_output,
            "errors": self.errors,
            "guardrail_failures": self.guardrail_failures,
            "human_interventions": self.human_interventions,
            "latency_ms": round(self.latency_ms, 2),
        }


_METRICS = Metrics()


def metrics() -> Metrics:
    return _METRICS


def reset_metrics() -> None:
    global _METRICS
    _METRICS = Metrics()


@contextmanager
def timed(event: str, **fields: Any) -> Iterator[dict[str, Any]]:
    """Mede latência e emite log estruturado ao final."""
    started = time.perf_counter()
    result: dict[str, Any] = {}
    try:
        yield result
    except Exception as exc:  # noqa: BLE001 - registrado e repropagado
        _METRICS.errors += 1
        log_event(
            event,
            status="error",
            error=str(exc),
            latency_ms=round((time.perf_counter() - started) * 1000, 2),
            **fields,
        )
        raise
    else:
        elapsed = (time.perf_counter() - started) * 1000
        result["latency_ms"] = round(elapsed, 2)
        log_event(event, status="ok", latency_ms=result["latency_ms"], **fields)


def estimate_tokens(text: str) -> int:
    """Estimativa grosseira (~4 chars/token) suficiente para métricas de custo (§27)."""
    return max(1, len(text) // 4)
