"""Catálogo único de modelos (`catalog/llm-models.json` na raiz do repositório).

Interpretação textual usa o tier `interpretation` (API). Modelos locais ≤3B ficam em
`tool-calling`. Embeddings não entram na allowlist de chat.
"""

from __future__ import annotations

import json
import os
from dataclasses import dataclass
from functools import lru_cache
from pathlib import Path


class CatalogError(RuntimeError):
    pass


@dataclass(frozen=True)
class LlmModelSpec:
    id: str
    provider: str
    tier: str
    notes: str = ""


def catalog_path() -> Path:
    override = os.getenv("LLM_CATALOG_PATH", "").strip()
    if override:
        return Path(override)
    here = Path(__file__).resolve()
    for parent in here.parents:
        candidate = parent / "catalog" / "llm-models.json"
        if candidate.is_file():
            return candidate
    raise CatalogError("catalog/llm-models.json não encontrado")


@lru_cache(maxsize=1)
def load_catalog() -> tuple[LlmModelSpec, ...]:
    path = catalog_path()
    try:
        document = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        raise CatalogError(f"Catálogo ilegível em {path}") from exc
    rows = document.get("models")
    if not isinstance(rows, list) or not rows:
        raise CatalogError("Catálogo sem modelos")
    specs: list[LlmModelSpec] = []
    seen: set[str] = set()
    for row in rows:
        model_id = str(row.get("id") or "").strip()
        provider = str(row.get("provider") or "").strip()
        tier = str(row.get("tier") or "").strip()
        if not model_id or not provider or not tier:
            raise CatalogError(f"Entrada incompleta no catálogo: {row!r}")
        if model_id in seen:
            raise CatalogError(f"Modelo duplicado no catálogo: {model_id}")
        seen.add(model_id)
        specs.append(
            LlmModelSpec(
                id=model_id,
                provider=provider,
                tier=tier,
                notes=str(row.get("notes") or ""),
            )
        )
    return tuple(specs)


def get_model(model_id: str) -> LlmModelSpec | None:
    key = model_id.strip()
    for spec in load_catalog():
        if spec.id == key:
            return spec
    return None


def chat_model_ids() -> list[str]:
    """Allowlist de chat: interpretação + tool-calling. Embeddings ficam de fora."""
    return [spec.id for spec in load_catalog() if spec.tier in {"interpretation", "tool-calling"}]


def interpretation_default() -> LlmModelSpec:
    for spec in load_catalog():
        if spec.tier == "interpretation":
            return spec
    raise CatalogError("Catálogo sem modelo de interpretação")
