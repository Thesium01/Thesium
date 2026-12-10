"""Visualização simulada do raciocínio — fácil de arrancar.

Desligar:
  export CHAT_SIMULATED_RENDER=0
  # ou Chat:SimulatedRender=false no appsettings / Angular environment.simulatedChatRender

A versão anexada ao backend deve chamar `build_presentation(..., enabled=False)`
(ou omitir o campo) e renderizar só `answer` + `suggestions`.
"""

from __future__ import annotations

import os
from typing import Any

from ..models.match import AgentAnswer


def simulated_render_enabled(override: bool | None = None) -> bool:
    if override is not None:
        return override
    raw = os.getenv("CHAT_SIMULATED_RENDER", "1").strip().lower()
    return raw not in {"0", "false", "no", "off"}


def simulated_ui_enabled() -> bool:
    raw = os.getenv("CHAT_SIMULATED_UI", "1").strip().lower()
    return raw not in {"0", "false", "no", "off"}


def build_presentation(
    answer: AgentAnswer,
    *,
    scope: str,
    enabled: bool | None = None,
) -> dict[str, Any] | None:
    """Monta passos, chips visuais e fatias para a UI simulada.

    Retorna None quando desligada — o contrato HTTP permanece válido.
    """
    if not simulated_render_enabled(enabled):
        return None

    steps: list[dict[str, str]] = [
        {"id": "guardrails", "label": "Guardrails", "detail": _guardrail_detail(answer, scope)},
        {
            "id": "intent",
            "label": "Intenção",
            "detail": f"{answer.intent} ({answer.confidence:.0%})" if answer.intent else "—",
        },
    ]
    if answer.used_tools:
        steps.append(
            {
                "id": "tools",
                "label": "Ferramentas",
                "detail": ", ".join(answer.used_tools),
            }
        )
    if answer.evidence:
        sources = []
        for item in answer.evidence[:4]:
            source = getattr(item, "source", None) or (item.get("source") if isinstance(item, dict) else None)
            if source:
                sources.append(str(source))
        steps.append(
            {
                "id": "evidence",
                "label": "Evidências",
                "detail": ", ".join(sources) if sources else f"{len(answer.evidence)} trecho(s)",
            }
        )
    steps.append({"id": "answer", "label": "Resposta", "detail": "Texto grounded nas tools e na base institucional."})

    text = (answer.answer or "").strip()
    chunks = _chunk_text(text)
    return {
        "kind": "simulated_generation",
        "steps": steps,
        "streamChunks": chunks,
        "msPerChunk": 28,
    }


def _guardrail_detail(answer: AgentAnswer, scope: str) -> str:
    flags = [item for item in answer.guardrail_results if item]
    if flags:
        return f"escopo={scope}; " + "; ".join(flags[:4])
    return f"escopo={scope}; entrada aceita"


def _chunk_text(text: str, size: int = 48) -> list[str]:
    if not text:
        return []
    return [text[i : i + size] for i in range(0, len(text), size)]
