"""Catálogo e troca do modelo conversacional.

A allowlist vem de `catalog/llm-models.json`. `deepseek-flash` (V4.1-Flash) é o tier de
interpretação e não passa pelo Ollama. Modelos locais ≤3B continuam só para tool-calling:
esses sim são puxados no Ollama e, se `CHAT_SWAP_AWS=1`, via `swap-llm.sh`.
"""

from __future__ import annotations

import json
import os
import subprocess
import urllib.error
import urllib.request
from pathlib import Path
from typing import Any

from ..llm_catalog import chat_model_ids, get_model


def allowed_models() -> list[str]:
    raw = os.getenv("CHAT_ALLOWED_MODELS", "")
    if raw.strip():
        return [item.strip() for item in raw.split(",") if item.strip()]
    return chat_model_ids()


def ollama_base() -> str:
    return os.getenv("AGENTLAB_OLLAMA_URL", "http://127.0.0.1:11434").rstrip("/")


def list_models() -> dict[str, Any]:
    installed: list[str] = []
    try:
        payload = _get_json(f"{ollama_base()}/api/tags")
        for item in (payload or {}).get("models") or []:
            name = item.get("name") or item.get("model")
            if name:
                installed.append(str(name))
    except Exception:
        installed = []
    provider = os.getenv("AGENTLAB_LLM_PROVIDER", "deterministic")
    if provider == "deepseek":
        active = os.getenv("DEEPSEEK_MODEL") or os.getenv("AGENTLAB_DEEPSEEK_MODEL") or "deepseek-flash"
    else:
        active = os.getenv("AGENTLAB_OLLAMA_MODEL") or ""
    return {
        "active": active,
        "installed": installed,
        "allowed": allowed_models(),
        "provider": provider,
    }


def activate_model(name: str, *, apply_aws: bool = False) -> dict[str, Any]:
    candidate = name.strip()
    if not candidate:
        raise ValueError("modelo vazio")
    allowed = allowed_models()
    catalog = list_models()
    installed = catalog["installed"]
    spec = get_model(candidate)
    if candidate not in allowed and candidate not in installed and spec is None:
        raise ValueError(
            f"Modelo '{candidate}' fora da allowlist. Permitidos: {', '.join(allowed)}"
        )
    if spec is not None and spec.provider == "deepseek":
        os.environ["DEEPSEEK_MODEL"] = candidate
        os.environ["AGENTLAB_LLM_PROVIDER"] = "deepseek"
        os.environ["AGENTLAB_AGENT_MODE"] = os.getenv("AGENTLAB_AGENT_MODE") or "llm"
        persist_via_api(candidate)
        return {"active": candidate, "aws": None, "tier": spec.tier, **list_models()}
    if candidate not in installed:
        _post_json(f"{ollama_base()}/api/pull", {"name": candidate, "stream": False}, timeout=600)

    os.environ["AGENTLAB_OLLAMA_MODEL"] = candidate
    os.environ["AGENTLAB_LLM_PROVIDER"] = "ollama"
    os.environ["AGENTLAB_AGENT_MODE"] = os.getenv("AGENTLAB_AGENT_MODE") or "llm"

    aws_ok: str | None = None
    if apply_aws or os.getenv("CHAT_SWAP_AWS") == "1":
        aws_ok = _swap_aws(candidate)

    persist_via_api(candidate)
    return {"active": candidate, "aws": aws_ok, **list_models()}


def persist_via_api(name: str) -> None:
    """Grava ChatModel no OrientAI para a tela de pesos/IA refletir o mesmo valor."""
    base = (os.getenv("ORIENTAI_API_BASE_URL") or "").rstrip("/")
    token = os.getenv("ORIENTAI_API_TOKEN") or ""
    if not base or not token:
        return
    body = json.dumps(
        {
            "chave": "ChatModel",
            "valorJson": json.dumps({"model": name}),
            "descricao": "Modelo conversacional (Ollama)",
        }
    ).encode("utf-8")
    req = urllib.request.Request(
        f"{base}/admin/config",
        data=body,
        method="PUT",
        headers={
            "Authorization": f"Bearer {token}",
            "Content-Type": "application/json",
            "Accept": "application/json",
        },
    )
    try:
        urllib.request.urlopen(req, timeout=15).read()
    except Exception:
        return


def _swap_aws(name: str) -> str:
    root = os.getenv("NF_INFRA_ROOT")
    if not root:
        here = Path(__file__).resolve()
        guessed = here.parents[4] / "Thesium" / "OrientAI" / "NF-infra"
        root = str(guessed if guessed.is_dir() else "")
    script = Path(root) / "swap-llm.sh" if root else None
    if not script or not script.is_file():
        return "swap-llm.sh não encontrado"
    completed = subprocess.run(
        ["bash", str(script), name],
        capture_output=True,
        text=True,
        timeout=900,
    )
    if completed.returncode != 0:
        tail = (completed.stderr or completed.stdout or "")[-400:]
        raise RuntimeError(f"swap-llm.sh falhou: {tail}")
    return "ok"


def _get_json(url: str) -> dict[str, Any]:
    with urllib.request.urlopen(url, timeout=8) as resp:
        return json.loads(resp.read().decode("utf-8") or "{}")


def _post_json(url: str, payload: dict[str, Any], timeout: float) -> dict[str, Any]:
    data = json.dumps(payload).encode("utf-8")
    req = urllib.request.Request(url, data=data, method="POST", headers={"Content-Type": "application/json"})
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        raw = resp.read().decode("utf-8")
        return json.loads(raw) if raw.strip() else {}
