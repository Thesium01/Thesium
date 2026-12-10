"""A allowlist de chat tem uma fonte: catalog/llm-models.json."""

from __future__ import annotations

import json
from pathlib import Path

from app.llm_catalog import chat_model_ids

ROOT = Path(__file__).resolve().parents[3]


def test_copias_da_allowlist_foram_removidas() -> None:
    appsettings = json.loads((ROOT / "Thesium/OrientAI/src/OrientAI.API/appsettings.json").read_text())
    assert "AllowedModels" not in appsettings["Chat"]

    catalog_cs = (ROOT / "Thesium/OrientAI/src/OrientAI.Infrastructure/Chat/OllamaLlmCatalog.cs").read_text()
    assert "qwen2.5:1.5b" not in catalog_cs
    assert "LlmCatalogFile.ChatModelIds" in catalog_cs

    front = (
        ROOT / "Thesium/OrientAI/client-front/orientai-web/src/app/features/admin/config-ia.component.ts"
    ).read_text()
    assert "qwen2.5:3b-instruct" not in front

    ansible = (ROOT / "Thesium/OrientAI/NF-infra/tasks/backend-container.yml").read_text()
    assert "Chat__AllowedModels" not in ansible

    csproj = (ROOT / "Thesium/OrientAI/src/OrientAI.API/OrientAI.API.csproj").read_text()
    assert "catalog/llm-models.json" in csproj.replace("\\", "/")


def test_interpretacao_continua_no_catalogo() -> None:
    assert chat_model_ids()[0] == "deepseek-flash"
