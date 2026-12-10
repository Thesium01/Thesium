"""Ponte ToolRegistry → smolagents.Tool.

Seguimos o padrão "advanced setup" do HF cookbook: quando a tool precisa carregar estado
(aqui: o registry, o ator e todas as dependências), não se usa o decorator `@tool` e sim
uma subclasse de `Tool` com `name`, `description`, `inputs`, `output_type` e `forward`.

Ponto central de segurança: o `Actor` é **fechado na closure**, nunca é parâmetro da tool.
Um LLM não consegue escalar privilégio passando outro `user_id`, e a autorização continua
sendo resolvida pelo registry antes de cada execução.
"""

from __future__ import annotations

import json
from typing import Any

from ..models.common import Actor
from ..tools.registry import ToolRegistry, ToolSpec

try:
    from smolagents import Tool as SmolTool

    SMOLAGENTS_AVAILABLE = True
except ImportError:  # pragma: no cover
    SmolTool = object  # type: ignore[assignment,misc]
    SMOLAGENTS_AVAILABLE = False


# JSON Schema (Pydantic) → tipos aceitos por smolagents.
_TYPE_MAP = {
    "string": "string",
    "integer": "integer",
    "number": "number",
    "boolean": "boolean",
    "array": "array",
    "object": "object",
    "null": "string",
}


def _resolve_type(schema: dict[str, Any]) -> str:
    """Resolve `anyOf`/`type` para um tipo escalar que o smolagents entenda."""
    if "type" in schema:
        return _TYPE_MAP.get(schema["type"], "string")
    for option in schema.get("anyOf", []):
        if option.get("type") and option["type"] != "null":
            return _TYPE_MAP.get(option["type"], "string")
    return "string"


def build_smol_inputs(spec: ToolSpec) -> dict[str, dict[str, Any]]:
    """Converte o schema Pydantic da tool no dicionário `inputs` do smolagents."""
    schema = spec.signature()
    properties: dict[str, Any] = schema.get("properties") or {}
    required = set(schema.get("required") or [])
    inputs: dict[str, dict[str, Any]] = {}

    for name, field_schema in properties.items():
        entry: dict[str, Any] = {
            "type": _resolve_type(field_schema),
            "description": field_schema.get("description") or name,
        }
        if name not in required:
            entry["nullable"] = True
            default = field_schema.get("default")
            if default is not None:
                entry["description"] += f" (opcional, default: {default})"
            else:
                entry["description"] += " (opcional)"
        inputs[name] = entry
    return inputs


class RegistryTool(SmolTool):  # type: ignore[misc]
    """Tool do smolagents que delega ao `ToolRegistry`, preservando todos os guardrails."""

    output_type = "string"
    skip_forward_signature_validation = True

    def __init__(self, registry: ToolRegistry, spec: ToolSpec, actor: Actor, **kwargs: Any) -> None:
        self.name = spec.name
        self.description = spec.description
        self.inputs = build_smol_inputs(spec)
        self._registry = registry
        self._spec = spec
        self._actor = actor
        super().__init__(**kwargs)

    def forward(self, **kwargs: Any) -> str:
        """Devolve string JSON: é o formato que o agente consegue inspecionar e reusar."""
        clean = {k: v for k, v in kwargs.items() if v is not None}
        response = self._registry.invoke(self._actor, self._spec.name, **clean)

        if not response.ok:
            error = response.error
            payload = {
                "ok": False,
                "code": error.code if error else "TOOL_ERROR",
                "message": error.message if error else "falha",
                "details": error.details if error else {},
                "hint": self._hint(error.code if error else ""),
            }
            return json.dumps(payload, ensure_ascii=False, default=str)

        payload = {"ok": True, "data": response.data}
        if response.evidence:
            payload["evidence"] = [
                {"source": e.source, "content": e.content[:600]} for e in response.evidence[:5]
            ]
        return json.dumps(payload, ensure_ascii=False, default=str)

    @staticmethod
    def _hint(code: str) -> str:
        """Dica acionável para o agente em vez de um erro opaco (unidade 2: retry útil)."""
        return {
            "FORBIDDEN": (
                "Seu papel não permite esta ação. Não tente outra tool equivalente para "
                "contornar; explique ao usuário que a ação exige outro perfil."
            ),
            "INVALID_INPUT": "Corrija os parâmetros indicados em `details.errors` e tente de novo.",
            "RATE_LIMITED": "Limite de chamadas atingido; não repita esta tool nesta execução.",
            "NOT_CALCULATED": "Chame `run_matching` primeiro e depois repita esta consulta.",
            "CAPABILITY_MISSING": (
                "O backend não possui o endpoint necessário. Informe a limitação ao usuário; "
                "não invente o dado."
            ),
            "NOT_FOUND": "O identificador não existe. Confirme o id antes de repetir.",
            "TOOL_NOT_FOUND": "Esta tool não está na sua allowlist. Use apenas as tools listadas.",
        }.get(code, "Analise a mensagem de erro antes de repetir a chamada.")


def build_smol_tools(
    registry: ToolRegistry, actor: Actor, *, only: list[str] | None = None
) -> list[RegistryTool]:
    """Constrói as tools smolagents da allowlist efetiva do ator.

    `only` restringe ainda mais (útil para dar a um agente gerenciado apenas o seu subconjunto).
    """
    if not SMOLAGENTS_AVAILABLE:
        raise ImportError("smolagents não está instalado neste ambiente")
    specs = registry.for_role(actor.role)
    if only is not None:
        allowed = set(only)
        specs = [spec for spec in specs if spec.name in allowed]
    return [RegistryTool(registry, spec, actor) for spec in specs]
