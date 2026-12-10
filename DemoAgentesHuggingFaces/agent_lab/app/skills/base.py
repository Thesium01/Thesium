"""Contrato de Skill. Espec. §15 — skill é capacidade composta, não uma tool.

O §15 exige que toda skill possua: nome, descrição, entrada, saída, pré-condições, tools,
permissões, tratamento de erro, limites de uso e logs. O `SkillSpec` abaixo materializa
esses dez itens, e `Skill.run` garante que pré-condições e permissões sejam avaliadas antes
de qualquer efeito.
"""

from __future__ import annotations

import time
from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from typing import Any, Generic, TypeVar

from pydantic import BaseModel

from ..guardrails.authorization import AuthorizationError, require
from ..models.common import Actor, Role, new_id
from ..observability.logging import log_event
from ..tools.registry import ToolContext, ToolRegistry

InputT = TypeVar("InputT", bound=BaseModel)
OutputT = TypeVar("OutputT", bound=BaseModel)


@dataclass(frozen=True)
class SkillSpec:
    name: str
    description: str
    input_schema: str
    output_schema: str
    preconditions: tuple[str, ...] = ()
    tools: tuple[str, ...] = ()
    permissions: tuple[Role, ...] = ()
    action: str = "view_own_profile"
    max_calls_per_request: int = 5
    error_strategy: str = "fail_fast_with_partial_result"


class SkillError(RuntimeError):
    def __init__(self, message: str, *, code: str = "SKILL_ERROR", **details: Any) -> None:
        self.code = code
        self.details = details
        super().__init__(message)


class PreconditionFailed(SkillError):
    def __init__(self, message: str, **details: Any) -> None:
        super().__init__(message, code="PRECONDITION_FAILED", **details)


@dataclass
class SkillResult(Generic[OutputT]):
    ok: bool
    output: OutputT | None = None
    errors: list[str] = field(default_factory=list)
    warnings: list[str] = field(default_factory=list)
    used_tools: list[str] = field(default_factory=list)
    latency_ms: float = 0.0
    request_id: str = field(default_factory=lambda: new_id("skill"))


class Skill(ABC, Generic[InputT, OutputT]):
    """Base com autorização, logging e contabilização de tools usadas."""

    spec: SkillSpec

    def __init__(self, context: ToolContext, registry: ToolRegistry) -> None:
        self.context = context
        self.registry = registry

    @abstractmethod
    def execute(self, actor: Actor, payload: InputT, result: SkillResult[OutputT]) -> OutputT:
        """Lógica da skill. Registre tools usadas em `result.used_tools`."""

    def run(self, actor: Actor, payload: InputT) -> SkillResult[OutputT]:
        started = time.perf_counter()
        result: SkillResult[OutputT] = SkillResult(ok=True)

        if self.spec.permissions and actor.role not in self.spec.permissions:
            result.ok = False
            result.errors.append(
                f"Papel {actor.role.value} não pode executar a skill '{self.spec.name}'"
            )
            log_event("skill.denied", skill=self.spec.name, role=actor.role.value)
            return result

        try:
            require(actor, self.spec.action)
        except AuthorizationError as exc:
            result.ok = False
            result.errors.append(str(exc))
            log_event("skill.denied", skill=self.spec.name, rule=exc.rule)
            return result

        try:
            result.output = self.execute(actor, payload, result)
        except PreconditionFailed as exc:
            result.ok = False
            result.errors.append(str(exc))
            log_event("skill.precondition_failed", skill=self.spec.name, error=str(exc))
        except SkillError as exc:
            result.ok = False
            result.errors.append(str(exc))
            log_event("skill.error", skill=self.spec.name, code=exc.code, error=str(exc))
        except Exception as exc:  # noqa: BLE001 - fronteira da skill
            result.ok = False
            result.errors.append(f"{type(exc).__name__}: {exc}")
            log_event("skill.unexpected_error", skill=self.spec.name, error=str(exc))

        result.latency_ms = round((time.perf_counter() - started) * 1000, 2)
        log_event(
            "skill.run",
            skill=self.spec.name,
            ok=result.ok,
            actor=actor.user_id,
            used_tools=result.used_tools,
            latency_ms=result.latency_ms,
        )
        return result

    # --- helper para consumir tools respeitando o registry ---

    def call(self, actor: Actor, result: SkillResult[Any], tool: str, /, **kwargs: Any) -> Any:
        """Invoca uma tool pelo registry e propaga a falha como `SkillError`."""
        if self.spec.tools and tool not in self.spec.tools:
            raise SkillError(
                f"Skill '{self.spec.name}' não declara a tool '{tool}'", code="TOOL_NOT_DECLARED"
            )
        response = self.registry.invoke(actor, tool, **kwargs)
        result.used_tools.append(tool)
        if not response.ok:
            error = response.error
            raise SkillError(
                error.message if error else f"Falha na tool '{tool}'",
                code=error.code if error else "TOOL_ERROR",
                tool=tool,
            )
        return response.data

    def try_call(self, actor: Actor, result: SkillResult[Any], tool: str, /, **kwargs: Any) -> Any:
        """Variante tolerante: registra warning e devolve None em vez de abortar (§30)."""
        try:
            return self.call(actor, result, tool, **kwargs)
        except SkillError as exc:
            result.warnings.append(f"{tool}: {exc}")
            return None
