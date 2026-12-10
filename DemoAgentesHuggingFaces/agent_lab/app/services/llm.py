"""Abstração de provider de LLM. Espec. §19 e §35 (provider-agnostic: Ollama → Bedrock).

A interface exigida pela espec. é exatamente:

    class LLMProvider:
        def generate(...)
        def structured_output(...)
        def embed(...)

Implementações:
  - `DeterministicProvider`: default. Zero rede, zero token. Gera explicações a partir dos
    scores e evidências já calculados — é o baseline obrigatório do §58 e garante que a
    pipeline inteira rode offline.
  - `OllamaProvider`: tool-calling local (§19). Modelos ≤3B não são o caminho de interpretação.
  - `DeepSeekProvider`: interpretação e justificativa via DeepSeek-V4.1-Flash (`deepseek-flash`).
  - `HuggingFaceProvider`: Inference API (usado pelos notebooks do HF cookbook).
  - `BedrockProvider`: evolução (§35).

Nenhum agente, skill, tool ou guardrail importa SDK de fornecedor direto (§35).
"""

from __future__ import annotations

import json
import os
import re
from abc import ABC, abstractmethod
from typing import Any, Mapping, Sequence

from ..config import Settings, get_settings
from ..observability.logging import estimate_tokens, log_event, metrics


class LLMError(RuntimeError):
    pass


def compose_chat_messages(
    prompt: str,
    *,
    system: str | None = None,
    history: Sequence[Mapping[str, str]] | None = None,
) -> list[dict[str, str]]:
    """system, turnos anteriores e a frase atual. Sem histórico, fica system + user."""
    messages: list[dict[str, str]] = []
    if system:
        messages.append({"role": "system", "content": system})
    for item in history or []:
        role = str(item.get("role") or "")
        content = str(item.get("content") or "").strip()
        if role in {"user", "assistant"} and content:
            messages.append({"role": role, "content": content})
    messages.append({"role": "user", "content": prompt})
    return messages


class LLMProvider(ABC):
    """Contrato mínimo. `name` entra no `Versions.llm_model` para auditoria (§43)."""

    name: str = "abstract"
    supports_embedding: bool = False

    @abstractmethod
    def generate(
        self,
        prompt: str,
        *,
        system: str | None = None,
        max_tokens: int = 512,
        temperature: float = 0.1,
        history: Sequence[Mapping[str, str]] | None = None,
    ) -> str:
        """Gera texto livre."""

    @abstractmethod
    def structured_output(
        self,
        prompt: str,
        *,
        schema: dict[str, Any],
        system: str | None = None,
        max_tokens: int = 512,
        history: Sequence[Mapping[str, str]] | None = None,
    ) -> dict[str, Any]:
        """Gera JSON aderente a `schema`. Sempre retorna dict (nunca texto solto)."""

    def embed(self, texts: Sequence[str]) -> list[list[float]]:
        raise NotImplementedError(f"Provider {self.name} não suporta embeddings")

    # --- utilitários compartilhados ---

    @staticmethod
    def _extract_json(raw: str) -> dict[str, Any]:
        """LLM pode devolver JSON inválido (§30). Extraímos o primeiro objeto plausível."""
        raw = raw.strip()
        if raw.startswith("```"):
            raw = re.sub(r"^```(?:json)?\s*|\s*```$", "", raw, flags=re.MULTILINE)
        try:
            parsed = json.loads(raw)
        except json.JSONDecodeError:
            match = re.search(r"\{.*\}", raw, flags=re.DOTALL)
            if not match:
                raise LLMError(f"Saída do LLM não contém JSON: {raw[:200]!r}") from None
            parsed = json.loads(match.group(0))
        if not isinstance(parsed, dict):
            raise LLMError("Saída do LLM não é um objeto JSON")
        return parsed

    def _account(self, prompt: str, output: str) -> None:
        m = metrics()
        m.llm_calls += 1
        m.token_input += estimate_tokens(prompt)
        m.token_output += estimate_tokens(output)


class DeterministicProvider(LLMProvider):
    """Baseline sem LLM (§58). Transforma dados em texto; nunca inventa evidência (§51)."""

    name = "deterministic"

    _DIMENSION_LABELS = {
        "theme": "aderência temática",
        "technical": "compatibilidade técnica",
        "business": "aderência de negócio",
        "methodology": "compatibilidade metodológica",
        "interest": "interesses em comum",
        "area": "área de pesquisa",
        "experience": "experiência",
        "availability": "disponibilidade",
        "balancing": "balanceamento de carga",
    }

    def generate(
        self,
        prompt: str,
        *,
        system: str | None = None,
        max_tokens: int = 512,
        temperature: float = 0.1,
        history: Sequence[Mapping[str, str]] | None = None,
    ) -> str:
        del history
        output = self._explain_from_prompt(prompt)
        self._account(prompt, output)
        return output

    def structured_output(
        self,
        prompt: str,
        *,
        schema: dict[str, Any],
        system: str | None = None,
        max_tokens: int = 512,
        history: Sequence[Mapping[str, str]] | None = None,
    ) -> dict[str, Any]:
        del history
        """Preenche o schema com o que foi passado no contexto, sem inferir nada novo."""
        context = self._parse_context(prompt)
        result: dict[str, Any] = {}
        for key, spec in (schema.get("properties") or {}).items():
            kind = spec.get("type")
            if key in context:
                result[key] = context[key]
            elif kind == "number":
                result[key] = float(context.get(key, 0.0))
            elif kind == "integer":
                result[key] = int(context.get(key, 0))
            elif kind == "array":
                result[key] = []
            elif kind == "object":
                result[key] = {}
            elif kind == "boolean":
                result[key] = False
            else:
                result[key] = ""
        if "reason" in result and not result["reason"]:
            result["reason"] = self._explain_from_prompt(prompt)
        self._account(prompt, json.dumps(result, ensure_ascii=False))
        return result

    # --- internos ---

    @staticmethod
    def _parse_context(prompt: str) -> dict[str, Any]:
        """O prompt estruturado carrega um bloco JSON `CONTEXT:`; reaproveitamos os números."""
        match = re.search(r"CONTEXT:\s*(\{.*?\})\s*(?:\n[A-Z_]+:|\Z)", prompt, flags=re.DOTALL)
        if not match:
            return {}
        try:
            data = json.loads(match.group(1))
        except json.JSONDecodeError:
            return {}
        flat: dict[str, Any] = {k: v for k, v in data.items() if not isinstance(v, (dict, list))}
        for key, value in (data.get("scores") or {}).items():
            flat[f"score:{key}"] = value
            flat[f"{key}_fit"] = value
        for key, value in (data.get("contributions") or {}).items():
            flat[f"contribution:{key}"] = value
        return flat

    def _explain_from_prompt(self, prompt: str) -> str:
        """Ordena por CONTRIBUIÇÃO (score × peso), não por score bruto.

        Uma dimensão com score alto e peso zero não influenciou o ranking; citá-la como
        motivo principal seria enganoso.
        """
        context = self._parse_context(prompt)
        contributions = {
            key.split(":", 1)[1]: float(value)
            for key, value in context.items()
            if key.startswith("contribution:") and isinstance(value, (int, float))
        }
        scores = {
            key.split(":", 1)[1]: float(value)
            for key, value in context.items()
            if key.startswith("score:") and isinstance(value, (int, float))
        }
        ranking_basis = contributions or scores
        if not ranking_basis:
            return (
                "Não há informação suficiente no contexto fornecido para produzir uma "
                "justificativa fundamentada."
            )

        ranked = sorted(ranking_basis.items(), key=lambda kv: kv[1], reverse=True)
        name = context.get("professor_name") or context.get("professor_id") or "O candidato"

        def label(dimension: str) -> str:
            readable = self._DIMENSION_LABELS.get(dimension, dimension)
            score = scores.get(dimension)
            return f"{readable} ({score:.2f})" if score is not None else readable

        strongest = [label(dimension) for dimension, value in ranked[:3] if value > 0]
        if not strongest:
            return (
                f"{name} não apresentou aderência relevante em nenhuma das dimensões "
                "consideradas pelos pesos vigentes."
            )
        parts = [f"{name} foi recomendado principalmente por {', '.join(strongest)}."]

        weakest = [
            label(dimension)
            for dimension, _ in ranked
            if scores.get(dimension, 1.0) < 0.35
        ][:2]
        if weakest:
            parts.append(f"Pontos de menor aderência: {', '.join(weakest)}.")
        return " ".join(parts)


class OllamaProvider(LLMProvider):
    """POC local (§19, §20). Nunca expor a porta 11434 publicamente (§55.8)."""

    name = "ollama"
    supports_embedding = True

    def __init__(self, settings: Settings | None = None) -> None:
        self.settings = settings or get_settings()
        self.model = self.settings.ollama_model
        self.base_url = self.settings.ollama_base_url.rstrip("/")
        self.name = f"ollama:{self.model}"

    def _post(self, path: str, payload: dict[str, Any]) -> dict[str, Any]:
        import urllib.error
        import urllib.request

        request = urllib.request.Request(
            f"{self.base_url}{path}",
            data=json.dumps(payload).encode("utf-8"),
            headers={"Content-Type": "application/json"},
            method="POST",
        )
        timeout = max(8.0, float(self.settings.llm_timeout_s))
        try:
            with urllib.request.urlopen(request, timeout=timeout) as resp:
                return json.loads(resp.read().decode("utf-8"))
        except TimeoutError as exc:
            raise LLMError(f"Ollama excedeu {timeout:.0f}s em {self.base_url}") from exc
        except urllib.error.URLError as exc:
            raise LLMError(f"Ollama indisponível em {self.base_url}: {exc}") from exc

    def _generate_options(self, *, max_tokens: int, temperature: float) -> dict[str, Any]:
        return {
            "temperature": temperature,
            "num_predict": max_tokens,
            "num_ctx": self.settings.llm_num_ctx,
            "num_thread": self.settings.llm_num_thread,
        }

    def _complete(
        self,
        prompt: str,
        *,
        system: str | None,
        max_tokens: int,
        temperature: float,
        history: Sequence[Mapping[str, str]] | None,
        json_mode: bool,
    ) -> str:
        options = self._generate_options(max_tokens=max_tokens, temperature=temperature)
        if history:
            payload: dict[str, Any] = {
                "model": self.model,
                "messages": compose_chat_messages(prompt, system=system, history=history),
                "stream": False,
                "keep_alive": self.settings.llm_keep_alive,
                "options": options,
            }
            if json_mode:
                payload["format"] = "json"
            raw = self._post("/api/chat", payload)
            return str((raw.get("message") or {}).get("content") or "")
        payload = {
            "model": self.model,
            "prompt": prompt,
            "stream": False,
            "keep_alive": self.settings.llm_keep_alive,
            "options": options,
        }
        if system:
            payload["system"] = system
        if json_mode:
            payload["format"] = "json"
        return str(self._post("/api/generate", payload).get("response", ""))

    def generate(
        self,
        prompt: str,
        *,
        system: str | None = None,
        max_tokens: int = 512,
        temperature: float = 0.1,
        history: Sequence[Mapping[str, str]] | None = None,
    ) -> str:
        output = self._complete(
            prompt,
            system=system,
            max_tokens=max_tokens,
            temperature=temperature,
            history=history,
            json_mode=False,
        )
        self._account(prompt, output)
        return output

    def structured_output(
        self,
        prompt: str,
        *,
        schema: dict[str, Any],
        system: str | None = None,
        max_tokens: int = 512,
        history: Sequence[Mapping[str, str]] | None = None,
    ) -> dict[str, Any]:
        del schema
        raw = self._complete(
            prompt,
            system=system,
            max_tokens=max_tokens,
            temperature=0.0,
            history=history,
            json_mode=True,
        )
        self._account(prompt, raw)
        return self._extract_json(raw)

    def embed(self, texts: Sequence[str]) -> list[list[float]]:
        vectors: list[list[float]] = []
        for text in texts:
            response = self._post(
                "/api/embeddings",
                {"model": self.settings.ollama_embedding_model, "prompt": text},
            )
            vectors.append([float(x) for x in response.get("embedding", [])])
        return vectors


class HuggingFaceProvider(LLMProvider):
    """Inference API da HF — mesma engine usada nos notebooks do cookbook."""

    name = "huggingface"

    def __init__(self, settings: Settings | None = None) -> None:
        self.settings = settings or get_settings()
        self.model = self.settings.hf_model
        self.name = f"huggingface:{self.model}"
        try:
            from huggingface_hub import InferenceClient
        except ImportError as exc:  # pragma: no cover
            raise LLMError("huggingface_hub não instalado") from exc
        self._client = InferenceClient(model=self.model, token=self.settings.hf_token)

    def _chat(
        self,
        prompt: str,
        system: str | None,
        max_tokens: int,
        temperature: float,
        history: Sequence[Mapping[str, str]] | None = None,
    ) -> str:
        messages = compose_chat_messages(prompt, system=system, history=history)
        response = self._client.chat_completion(
            messages, max_tokens=max_tokens, temperature=temperature
        )
        return response.choices[0].message.content or ""

    def generate(
        self,
        prompt: str,
        *,
        system: str | None = None,
        max_tokens: int = 512,
        temperature: float = 0.1,
        history: Sequence[Mapping[str, str]] | None = None,
    ) -> str:
        output = self._chat(prompt, system, max_tokens, temperature, history)
        self._account(prompt, output)
        return output

    def structured_output(
        self,
        prompt: str,
        *,
        schema: dict[str, Any],
        system: str | None = None,
        max_tokens: int = 512,
        history: Sequence[Mapping[str, str]] | None = None,
    ) -> dict[str, Any]:
        instruction = (
            f"{prompt}\n\nOUTPUT_SCHEMA:\n{json.dumps(schema, ensure_ascii=False)}\n"
            "Responda APENAS com JSON válido aderente ao schema."
        )
        raw = self._chat(instruction, system, max_tokens, 0.0, history)
        self._account(instruction, raw)
        return self._extract_json(raw)


class BedrockProvider(LLMProvider):
    """Evolução para AWS Bedrock (§35). Mesma interface, zero mudança nos agentes."""

    name = "bedrock"
    supports_embedding = True

    def __init__(self, settings: Settings | None = None) -> None:
        self.settings = settings or get_settings()
        self.model = self.settings.bedrock_model
        self.name = f"bedrock:{self.model}"
        try:
            import boto3
        except ImportError as exc:  # pragma: no cover
            raise LLMError("boto3 não instalado") from exc
        self._client = boto3.client("bedrock-runtime", region_name=self.settings.aws_region)

    def _invoke(
        self,
        prompt: str,
        system: str | None,
        max_tokens: int,
        temperature: float,
        history: Sequence[Mapping[str, str]] | None = None,
    ) -> str:
        body: dict[str, Any] = {
            "anthropic_version": "bedrock-2023-05-31",
            "max_tokens": max_tokens,
            "temperature": temperature,
            "messages": compose_chat_messages(prompt, history=history),
        }
        if system:
            body["system"] = system
        response = self._client.invoke_model(modelId=self.model, body=json.dumps(body))
        payload = json.loads(response["body"].read())
        blocks = payload.get("content") or []
        return "".join(block.get("text", "") for block in blocks)

    def generate(
        self,
        prompt: str,
        *,
        system: str | None = None,
        max_tokens: int = 512,
        temperature: float = 0.1,
        history: Sequence[Mapping[str, str]] | None = None,
    ) -> str:
        output = self._invoke(prompt, system, max_tokens, temperature, history)
        self._account(prompt, output)
        return output

    def structured_output(
        self,
        prompt: str,
        *,
        schema: dict[str, Any],
        system: str | None = None,
        max_tokens: int = 512,
        history: Sequence[Mapping[str, str]] | None = None,
    ) -> dict[str, Any]:
        instruction = (
            f"{prompt}\n\nOUTPUT_SCHEMA:\n{json.dumps(schema, ensure_ascii=False)}\n"
            "Responda APENAS com JSON válido."
        )
        raw = self._invoke(instruction, system, max_tokens, 0.0, history)
        self._account(instruction, raw)
        return self._extract_json(raw)

    def embed(self, texts: Sequence[str]) -> list[list[float]]:
        vectors: list[list[float]] = []
        for text in texts:
            response = self._client.invoke_model(
                modelId=self.settings.bedrock_embedding_model,
                body=json.dumps({"inputText": text}),
            )
            payload = json.loads(response["body"].read())
            vectors.append([float(x) for x in payload.get("embedding", [])])
        return vectors


class DeepSeekProvider(LLMProvider):
    """API OpenAI-compatível da DeepSeek. Modelo de interpretação: `deepseek-flash` (V4.1-Flash).

    Thinking fica desligado: a resposta precisa ser curta e, no JSON, livre de chain-of-thought.
    A chave vem só de `DEEPSEEK_API_KEY`. Este provider não faz embeddings.
    """

    name = "deepseek"

    def __init__(self, settings: Settings | None = None) -> None:
        self.settings = settings or get_settings()
        self.model = self.settings.deepseek_model
        self.base_url = self.settings.deepseek_base_url.rstrip("/")
        token = (self.settings.deepseek_api_key or "").strip()
        if not token:
            raise LLMError("DEEPSEEK_API_KEY ausente")
        self._api_key = token
        self.name = f"deepseek:{self.model}"

    def _chat(
        self,
        messages: list[dict[str, str]],
        *,
        max_tokens: int,
        temperature: float,
        json_mode: bool,
    ) -> str:
        import urllib.error
        import urllib.request

        body: dict[str, Any] = {
            "model": self.model,
            "messages": messages,
            "max_tokens": max_tokens,
            "temperature": temperature,
            "thinking": {"type": "disabled"},
        }
        if json_mode:
            body["response_format"] = {"type": "json_object"}
        request = urllib.request.Request(
            f"{self.base_url}/chat/completions",
            data=json.dumps(body).encode("utf-8"),
            headers={
                "Content-Type": "application/json",
                "Authorization": f"Bearer {self._api_key}",
            },
            method="POST",
        )
        timeout = max(8.0, float(self.settings.llm_timeout_s))
        try:
            with urllib.request.urlopen(request, timeout=timeout) as resp:
                payload = json.loads(resp.read().decode("utf-8"))
        except TimeoutError as exc:
            raise LLMError(f"DeepSeek excedeu {timeout:.0f}s") from exc
        except urllib.error.HTTPError as exc:
            detail = exc.read().decode("utf-8", errors="replace")[:180]
            raise LLMError(f"DeepSeek HTTP {exc.code}: {detail}") from exc
        except urllib.error.URLError as exc:
            raise LLMError(f"DeepSeek indisponível em {self.base_url}: {exc.reason}") from exc
        choices = payload.get("choices") or []
        message = (choices[0].get("message") if choices else None) or {}
        content = str(message.get("content") or "").strip()
        if not content:
            raise LLMError("DeepSeek devolveu conteúdo vazio")
        return content

    def generate(
        self,
        prompt: str,
        *,
        system: str | None = None,
        max_tokens: int = 512,
        temperature: float = 0.1,
        history: Sequence[Mapping[str, str]] | None = None,
    ) -> str:
        messages = compose_chat_messages(prompt, system=system, history=history)
        output = self._chat(messages, max_tokens=max_tokens, temperature=temperature, json_mode=False)
        self._account(prompt, output)
        return output

    def structured_output(
        self,
        prompt: str,
        *,
        schema: dict[str, Any],
        system: str | None = None,
        max_tokens: int = 512,
        history: Sequence[Mapping[str, str]] | None = None,
    ) -> dict[str, Any]:
        instruction = (
            f"{prompt}\n\nOUTPUT_SCHEMA:\n{json.dumps(schema, ensure_ascii=False)}\n"
            "Responda APENAS com JSON válido."
        )
        messages = compose_chat_messages(instruction, system=system, history=history)
        raw = self._chat(messages, max_tokens=max_tokens, temperature=0.0, json_mode=True)
        self._account(instruction, raw)
        return self._extract_json(raw)


class _UseFallback(Exception):
    pass


class FallbackProvider(LLMProvider):
    """Tenta o primário e, fora de produção, degrada para o determinístico (§30).

    Em produção a degradação não vira resultado: o chamador recebe erro.
    `engine_used` / `degraded` dizem qual caminho respondeu.
    """

    def __init__(self, primary: LLMProvider, fallback: LLMProvider | None = None) -> None:
        self.primary = primary
        self.fallback = fallback or DeterministicProvider()
        self.name = f"{primary.name}+fallback"
        self.engine_used = primary.name
        self.degraded = False
        self.degraded_reason: str | None = None
        self._failures = 0
        self._max_failures = 3

    @property
    def _open(self) -> bool:
        return self._failures >= self._max_failures

    def _active(self) -> LLMProvider:
        return self.fallback if self._open else self.primary

    def _locked(self) -> bool:
        settings = getattr(self.primary, "settings", None) or get_settings()
        env = str(getattr(settings, "environment", "dev")).lower()
        if env not in {"prod", "production"}:
            return False
        flag = os.getenv("AGENTLAB_ALLOW_SILENT_FALLBACK", "")
        return flag.lower() not in {"1", "true", "yes"}

    def _refuse_or_degrade(self, exc: Exception, provider: LLMProvider) -> str | dict[str, Any]:
        self._failures += 1
        log_event("llm.fallback", provider=provider.name, error=type(exc).__name__)
        if self._locked():
            raise LLMError(f"fallback silencioso recusado em produção ({provider.name})") from exc
        self.degraded = True
        self.degraded_reason = type(exc).__name__
        self.engine_used = self.fallback.name
        raise _UseFallback

    def generate(self, prompt: str, **kwargs: Any) -> str:
        provider = self._active()
        try:
            output = provider.generate(prompt, **kwargs)
        except Exception as exc:  # noqa: BLE001 - degradação controlada
            try:
                self._refuse_or_degrade(exc, provider)
            except _UseFallback:
                return self.fallback.generate(prompt, **kwargs)
        self.engine_used = provider.name
        self.degraded = provider is self.fallback
        if self.degraded and not self.degraded_reason:
            self.degraded_reason = "circuit_open"
        return output

    def structured_output(self, prompt: str, **kwargs: Any) -> dict[str, Any]:
        provider = self._active()
        try:
            output = provider.structured_output(prompt, **kwargs)
        except Exception as exc:  # noqa: BLE001
            try:
                self._refuse_or_degrade(exc, provider)
            except _UseFallback:
                return self.fallback.structured_output(prompt, **kwargs)
        self.engine_used = provider.name
        self.degraded = provider is self.fallback
        if self.degraded and not self.degraded_reason:
            self.degraded_reason = "circuit_open"
        return output

    def embed(self, texts: Sequence[str]) -> list[list[float]]:
        try:
            return self.primary.embed(texts)
        except Exception as exc:  # noqa: BLE001
            log_event("llm.embed_fallback", provider=self.primary.name, error=str(exc))
            raise


_PROVIDERS: dict[str, type[LLMProvider]] = {
    "deterministic": DeterministicProvider,
    "ollama": OllamaProvider,
    "huggingface": HuggingFaceProvider,
    "hf": HuggingFaceProvider,
    "bedrock": BedrockProvider,
    "deepseek": DeepSeekProvider,
}


def build_llm_provider(settings: Settings | None = None) -> LLMProvider:
    """Fábrica. Provider remoto sempre vem embrulhado em `FallbackProvider` (§30).

    Em `environment=prod` o baseline offline não sobe: demo verde sem LLM não pode
    ser o processo que atende produção.
    """
    settings = settings or get_settings()
    key = settings.llm_provider.lower()
    prod = settings.environment.lower() in {"prod", "production"}
    if prod and key in {"", "deterministic", "none"}:
        raise LLMError(
            "environment=prod recusa AGENTLAB_LLM_PROVIDER=deterministic. "
            "Use deepseek para interpretação."
        )
    factory = _PROVIDERS.get(key)
    if factory is None:
        if prod:
            raise LLMError(f"provider desconhecido em produção: {key}")
        log_event("llm.unknown_provider", provider=key, using="deterministic")
        return DeterministicProvider()
    if factory is DeterministicProvider:
        return DeterministicProvider()
    try:
        return FallbackProvider(factory(settings))
    except Exception as exc:  # noqa: BLE001
        if prod:
            raise LLMError(f"falha ao iniciar o provider {key} em produção") from exc
        log_event("llm.init_failed", provider=key, error=str(exc), using="deterministic")
        return DeterministicProvider()
