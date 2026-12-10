"""Registry de tools com allowlist, autorização, timeout, rate limit e log.

Espec. §16 (tools com contratos tipados Pydantic) e §17 "Tool guardrails":
allowlist · parâmetros validados · timeout · rate limit · idempotência · autorização por tool.

O mesmo registry serve os dois modos de execução:
  * modo `deterministic`: skills chamam `registry.invoke(...)` diretamente;
  * modo `llm`: `app/smol/tools.py` embrulha cada `ToolSpec` numa `smolagents.Tool`.

Assim, uma tool é definida (e autorizada) uma única vez.
"""

from __future__ import annotations

import time
from collections import deque
from dataclasses import dataclass, field
from typing import Any, Callable, Iterable

from pydantic import BaseModel, ValidationError

from ..config import MatchingWeights, Settings, get_settings, get_weights
from ..guardrails.authorization import AuthorizationError, can
from ..models.common import Actor, Role, ToolResponse, Versions
from ..observability.logging import log_event, metrics
from ..services.audit import AuditService
from ..services.cache import CacheBundle


class EmptyInput(BaseModel):
    """Contrato para tools sem parâmetros."""


@dataclass
class ToolContext:
    """Dependências compartilhadas por todas as tools.

    Construído uma vez por processo (ver `app/runtime.py`) e injetado nas tools por closure.
    """

    datasource: Any
    retriever: Any
    llm: Any
    weights: MatchingWeights
    audit: AuditService
    caches: CacheBundle
    settings: Settings = field(default_factory=get_settings)
    versions: Versions = field(default_factory=Versions)

    def refresh_versions(self) -> Versions:
        embedding = getattr(self.retriever, "store", None)
        provider = getattr(embedding, "embedding_provider", None)
        self.versions = Versions(
            embedding_model=getattr(provider, "model_name", "unknown"),
            embedding_version=getattr(provider, "version", "1"),
            llm_model=getattr(self.llm, "name", "deterministic"),
            weights_version=self.weights.name,
        )
        return self.versions


@dataclass
class ToolSpec:
    """Descritor de tool. `description`/`input_model` alimentam o prompt do LLM (§16)."""

    name: str
    description: str
    handler: Callable[..., Any]
    input_model: type[BaseModel] = EmptyInput
    action: str = "view_own_profile"
    allowed_roles: frozenset[Role] = frozenset()
    idempotent: bool = True
    timeout_s: float | None = None
    rate_limit_per_min: int | None = None
    returns: str = "object"

    def signature(self) -> dict[str, Any]:
        """Schema JSON dos parâmetros — usado pelo bridge smolagents."""
        return self.input_model.model_json_schema()


class RateLimiter:
    """Janela deslizante por (tool, ator). Espec. §17 tool guardrails."""

    def __init__(self) -> None:
        self._events: dict[tuple[str, str], deque[float]] = {}

    def allow(self, key: tuple[str, str], limit: int) -> bool:
        now = time.monotonic()
        bucket = self._events.setdefault(key, deque())
        while bucket and now - bucket[0] > 60.0:
            bucket.popleft()
        if len(bucket) >= limit:
            return False
        bucket.append(now)
        return True


class ToolRegistry:
    """Allowlist central. Nada é executável sem estar registrado aqui."""

    def __init__(self, context: ToolContext) -> None:
        self.context = context
        self._tools: dict[str, ToolSpec] = {}
        self._limiter = RateLimiter()

    # --- registro ---

    def register(self, spec: ToolSpec) -> ToolSpec:
        if spec.name in self._tools:
            raise ValueError(f"Tool '{spec.name}' já registrada")
        self._tools[spec.name] = spec
        return spec

    def register_many(self, specs: Iterable[ToolSpec]) -> None:
        for spec in specs:
            self.register(spec)

    # --- consulta ---

    def get(self, name: str) -> ToolSpec | None:
        return self._tools.get(name)

    def names(self) -> list[str]:
        return sorted(self._tools)

    def for_role(self, role: Role) -> list[ToolSpec]:
        """Allowlist efetiva de um papel: interseção entre `allowed_roles` e a matriz RBAC."""
        allowed: list[ToolSpec] = []
        probe = Actor(user_id="__probe__", role=role)
        for spec in self._tools.values():
            if spec.allowed_roles and role not in spec.allowed_roles:
                continue
            if not can(probe, spec.action).allowed:
                continue
            allowed.append(spec)
        return sorted(allowed, key=lambda s: s.name)

    def catalog(self, role: Role | None = None) -> list[dict[str, Any]]:
        specs = self.for_role(role) if role else sorted(self._tools.values(), key=lambda s: s.name)
        return [
            {
                "name": spec.name,
                "description": spec.description,
                "action": spec.action,
                "idempotent": spec.idempotent,
                "parameters": spec.signature().get("properties", {}),
            }
            for spec in specs
        ]

    # --- execução ---

    def invoke(self, actor: Actor, name: str, /, **kwargs: Any) -> ToolResponse[Any]:
        """Executa uma tool aplicando todos os tool guardrails, em ordem.

        Nunca levanta exceção: o agente recebe sempre um `ToolResponse` e decide o que fazer
        (§30: o sistema deve assumir que tool pode falhar).
        """
        started = time.perf_counter()
        spec = self._tools.get(name)

        # 1) allowlist
        if spec is None:
            metrics().guardrail_failures += 1
            log_event("tool.denied", tool=name, reason="not_in_allowlist", actor=actor.user_id)
            return ToolResponse.failure(name, "TOOL_NOT_FOUND", f"Tool '{name}' não está na allowlist")

        # 2) autorização por tool (papel + matriz RBAC)
        if spec.allowed_roles and actor.role not in spec.allowed_roles:
            metrics().guardrail_failures += 1
            log_event("tool.denied", tool=name, reason="role_not_allowed", role=actor.role.value)
            return ToolResponse.failure(
                name, "FORBIDDEN", f"Papel {actor.role.value} não pode usar '{name}'"
            )
        decision = can(actor, spec.action)
        if not decision.allowed:
            metrics().guardrail_failures += 1
            log_event("tool.denied", tool=name, reason=decision.rule, role=actor.role.value)
            return ToolResponse.failure(name, "FORBIDDEN", decision.reason, rule=decision.rule)

        # 3) rate limit
        limit = spec.rate_limit_per_min or self.context.settings.tool_rate_limit_per_min
        if not self._limiter.allow((name, actor.user_id), limit):
            metrics().guardrail_failures += 1
            log_event("tool.denied", tool=name, reason="rate_limited", actor=actor.user_id)
            return ToolResponse.failure(
                name, "RATE_LIMITED", f"Limite de {limit} chamadas/min excedido para '{name}'"
            )

        # 4) validação de parâmetros tipados
        try:
            payload = spec.input_model(**kwargs)
        except ValidationError as exc:
            metrics().guardrail_failures += 1
            log_event("tool.invalid_input", tool=name, errors=exc.error_count())
            return ToolResponse.failure(
                name,
                "INVALID_INPUT",
                "Parâmetros inválidos",
                errors=[
                    {"field": ".".join(str(p) for p in e["loc"]), "message": e["msg"]}
                    for e in exc.errors()
                ],
            )

        # 5) execução com timeout lógico e captura de falha
        timeout = spec.timeout_s or self.context.settings.tool_timeout_s
        try:
            result = spec.handler(actor, payload)
        except AuthorizationError as exc:
            metrics().guardrail_failures += 1
            log_event("tool.denied", tool=name, reason=exc.rule, actor=actor.user_id)
            return ToolResponse.failure(name, "FORBIDDEN", str(exc), rule=exc.rule)
        except Exception as exc:  # noqa: BLE001 - fronteira: falha de tool é dado, não crash
            elapsed = (time.perf_counter() - started) * 1000
            metrics().errors += 1
            log_event("tool.error", tool=name, error=str(exc), latency_ms=round(elapsed, 2))
            code = type(exc).__name__
            capability = getattr(exc, "capability", None)
            details: dict[str, Any] = {"exception": code}
            if capability:
                details.update(
                    {"capability": capability, "required_endpoint": getattr(exc, "endpoint", "")}
                )
                return ToolResponse.failure(name, "CAPABILITY_MISSING", str(exc), **details)
            return ToolResponse.failure(name, "TOOL_ERROR", str(exc), **details)

        elapsed = (time.perf_counter() - started) * 1000
        if elapsed > timeout * 1000:
            log_event("tool.slow", tool=name, latency_ms=round(elapsed, 2), timeout_s=timeout)

        if isinstance(result, ToolResponse):
            response: ToolResponse[Any] = result
            response.latency_ms = round(elapsed, 2)
        else:
            response = ToolResponse.success(name, result, latency_ms=round(elapsed, 2))

        metrics().record_tool(name, elapsed)
        log_event(
            "tool.invoke",
            tool=name,
            actor=actor.user_id,
            role=actor.role.value,
            ok=response.ok,
            latency_ms=response.latency_ms,
        )
        return response


def build_registry(context: ToolContext) -> ToolRegistry:
    """Monta o registry completo com todas as famílias de tools."""
    from . import coordination, coordinator_dialogue, knowledge, matching, professors, projects, students

    registry = ToolRegistry(context)
    registry.register_many(students.build_tools(context))
    registry.register_many(professors.build_tools(context))
    registry.register_many(projects.build_tools(context))
    registry.register_many(knowledge.build_tools(context))
    registry.register_many(matching.build_tools(context))
    registry.register_many(coordination.build_tools(context))
    registry.register_many(coordinator_dialogue.build_tools(context))

    # Tools que orquestram skills precisam do registry pronto; fecha-se o ciclo aqui.
    matching.bind_registry(registry)
    coordination.bind_registry(registry)

    log_event("registry.built", tools=len(registry.names()))
    return registry


def default_weights() -> MatchingWeights:
    return get_weights(get_settings().weights_profile)
