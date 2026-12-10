"""Provider DeepSeek-V4.1-Flash e catálogo de tiers. Sem rede."""

from __future__ import annotations

import json

import pytest

from app.config import Settings
from app.llm_catalog import chat_model_ids, interpretation_default, load_catalog
from app.services.llm import DeepSeekProvider, LLMError, build_llm_provider


class _Body:
    def __init__(self, payload: dict) -> None:
        self._raw = json.dumps(payload).encode("utf-8")

    def read(self) -> bytes:
        return self._raw

    def __enter__(self) -> "_Body":
        return self

    def __exit__(self, *args: object) -> bool:
        return False


def test_catalogo_separa_interpretacao_de_tool_calling() -> None:
    spec = interpretation_default()
    assert spec.id == "deepseek-flash"
    assert spec.provider == "deepseek"
    assert "V4.1" in spec.notes
    ids = chat_model_ids()
    assert ids[0] == "deepseek-flash"
    assert "nomic-embed-text" not in ids
    tool = [item.id for item in load_catalog() if item.tier == "tool-calling"]
    assert "qwen2.5:3b-instruct" in tool
    assert "deepseek-flash" not in tool


def test_deepseek_desliga_thinking_e_nao_vaza_chave(monkeypatch: pytest.MonkeyPatch) -> None:
    captured: dict = {}

    def fake_urlopen(request, timeout=0):  # noqa: ANN001
        captured["url"] = request.full_url
        captured["body"] = json.loads(request.data.decode("utf-8"))
        captured["auth"] = request.get_header("Authorization")
        return _Body({"choices": [{"message": {"content": "aderência temática alta"}}]})

    monkeypatch.setattr("urllib.request.urlopen", fake_urlopen)
    provider = DeepSeekProvider(
        Settings(deepseek_api_key="sk-test", deepseek_model="deepseek-flash")
    )
    text = provider.generate("explique o match", system="seja breve", max_tokens=32)
    assert text == "aderência temática alta"
    assert captured["url"].endswith("/chat/completions")
    assert captured["body"]["model"] == "deepseek-flash"
    assert captured["body"]["thinking"] == {"type": "disabled"}
    assert captured["auth"] == "Bearer sk-test"
    assert "sk-test" not in json.dumps(captured["body"])


def test_deepseek_json_mode(monkeypatch: pytest.MonkeyPatch) -> None:
    def fake_urlopen(request, timeout=0):  # noqa: ANN001
        body = json.loads(request.data.decode("utf-8"))
        assert body["response_format"] == {"type": "json_object"}
        assert body["thinking"]["type"] == "disabled"
        return _Body({"choices": [{"message": {"content": '{"intent":"UNKNOWN"}'}}]})

    monkeypatch.setattr("urllib.request.urlopen", fake_urlopen)
    provider = DeepSeekProvider(Settings(deepseek_api_key="sk-test"))
    parsed = provider.structured_output("classifique", schema={"type": "object"})
    assert parsed["intent"] == "UNKNOWN"


def test_dev_mantem_baseline_offline() -> None:
    provider = build_llm_provider(Settings(llm_provider="deterministic", environment="dev"))
    assert provider.name == "deterministic"


def test_prod_recusa_deterministic() -> None:
    with pytest.raises(LLMError, match="deterministic"):
        build_llm_provider(Settings(llm_provider="deterministic", environment="prod"))


def test_prod_recusa_provider_desconhecido() -> None:
    with pytest.raises(LLMError, match="desconhecido"):
        build_llm_provider(Settings(llm_provider="nao-existe", environment="production"))


def test_prod_recusa_deepseek_sem_chave() -> None:
    with pytest.raises(LLMError, match="produção"):
        build_llm_provider(Settings(llm_provider="deepseek", deepseek_api_key=None, environment="prod"))
    with pytest.raises(LLMError, match="DEEPSEEK_API_KEY"):
        DeepSeekProvider(Settings(deepseek_api_key=None))


def test_fabrica_embrulha_deepseek(monkeypatch: pytest.MonkeyPatch) -> None:
    def fake_urlopen(request, timeout=0):  # noqa: ANN001
        return _Body({"choices": [{"message": {"content": "ok"}}]})

    monkeypatch.setattr("urllib.request.urlopen", fake_urlopen)
    provider = build_llm_provider(
        Settings(llm_provider="deepseek", deepseek_api_key="sk-test", deepseek_model="deepseek-flash")
    )
    assert "deepseek:deepseek-flash" in provider.name
    assert provider.generate("ping") == "ok"


def test_dev_marca_fallback_e_prod_recusa() -> None:
    from app.services.llm import FallbackProvider

    class Boom(DeepSeekProvider):
        def generate(self, prompt: str, **kwargs):  # noqa: ANN003
            raise LLMError("down")

    dev = FallbackProvider(Boom(Settings(deepseek_api_key="sk-test", environment="dev")))
    text = dev.generate("explique")
    assert dev.degraded is True
    assert dev.engine_used == "deterministic"
    assert text

    prod = FallbackProvider(Boom(Settings(deepseek_api_key="sk-test", environment="prod")))
    with pytest.raises(LLMError, match="silencioso"):
        prod.generate("explique")


def test_ativar_deepseek_nao_puxa_ollama(monkeypatch: pytest.MonkeyPatch) -> None:
    from app.chat import models as chat_models

    def boom(*args, **kwargs):  # noqa: ANN002, ANN003
        raise AssertionError("Ollama não deve ser chamado para deepseek-flash")

    monkeypatch.setattr(chat_models, "_post_json", boom)
    monkeypatch.setattr(chat_models, "_get_json", boom)
    monkeypatch.setattr(chat_models, "persist_via_api", lambda name: None)
    result = chat_models.activate_model("deepseek-flash")
    assert result["provider"] == "deepseek"
    assert result["active"] == "deepseek-flash"
    assert result["tier"] == "interpretation"
