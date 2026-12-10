"""Configuração central e pesos do matching.

Espec. §44 (pesos nunca hardcodados e espalhados; `sum(weights) == 1`), §19 (estratégia de
modelos), §35 (provider-agnostic).
"""

from __future__ import annotations

import os
from dataclasses import dataclass, field
from functools import lru_cache
from pathlib import Path
from typing import Any

import yaml

BASE_DIR = Path(__file__).resolve().parent.parent
CONFIG_DIR = BASE_DIR / "config"
DATA_DIR = BASE_DIR / "data"
KNOWLEDGE_DIR = DATA_DIR / "knowledge"

WEIGHT_KEYS = (
    "theme",
    "technical",
    "business",
    "methodology",
    "interests",
    "availability",
    "balancing",
    "area",
    "experience",
)


class WeightsError(ValueError):
    pass


@dataclass(frozen=True)
class MatchingWeights:
    """Pesos validados. A soma tem de ser 1 (§44)."""

    name: str
    values: dict[str, float]
    tolerance: float = 1e-6

    def __post_init__(self) -> None:
        unknown = set(self.values) - set(WEIGHT_KEYS)
        if unknown:
            raise WeightsError(f"Pesos desconhecidos no perfil '{self.name}': {sorted(unknown)}")
        total = sum(self.values.values())
        if abs(total - 1.0) > self.tolerance:
            raise WeightsError(
                f"Perfil de pesos '{self.name}' soma {total:.6f}; esperado 1.0. "
                "Corrija config/weights.yaml."
            )

    def get(self, key: str) -> float:
        return float(self.values.get(key, 0.0))

    def as_dict(self) -> dict[str, float]:
        return dict(self.values)


@dataclass
class Settings:
    """Configuração por ambiente. Todo default roda offline."""

    # fonte de dados
    datasource: str = field(default_factory=lambda: os.getenv("ORIENTAI_DATASOURCE", "mock"))
    api_base_url: str = field(
        default_factory=lambda: os.getenv("ORIENTAI_API_BASE_URL", "http://localhost:5000/api")
    )
    api_token: str | None = field(default_factory=lambda: os.getenv("ORIENTAI_API_TOKEN"))
    api_timeout_s: float = field(
        default_factory=lambda: float(os.getenv("ORIENTAI_API_TIMEOUT", "10"))
    )

    # LLM
    llm_provider: str = field(
        default_factory=lambda: os.getenv("AGENTLAB_LLM_PROVIDER", "deterministic")
    )
    ollama_base_url: str = field(
        default_factory=lambda: os.getenv("AGENTLAB_OLLAMA_URL", "http://localhost:11434")
    )
    ollama_model: str = field(
        default_factory=lambda: os.getenv("AGENTLAB_OLLAMA_MODEL", "qwen2.5:3b-instruct")
    )
    ollama_embedding_model: str = field(
        default_factory=lambda: os.getenv("AGENTLAB_OLLAMA_EMBED_MODEL", "nomic-embed-text")
    )
    hf_model: str = field(
        default_factory=lambda: os.getenv("AGENTLAB_HF_MODEL", "Qwen/Qwen2.5-Coder-32B-Instruct")
    )
    hf_token: str | None = field(
        default_factory=lambda: os.getenv("HF_TOKEN") or os.getenv("HUGGINGFACEHUB_API_TOKEN")
    )
    bedrock_model: str = field(
        default_factory=lambda: os.getenv(
            "AGENTLAB_BEDROCK_MODEL", "anthropic.claude-3-haiku-20240307-v1:0"
        )
    )
    bedrock_embedding_model: str = field(
        default_factory=lambda: os.getenv("AGENTLAB_BEDROCK_EMBED_MODEL", "amazon.titan-embed-text-v2:0")
    )
    aws_region: str = field(default_factory=lambda: os.getenv("AWS_REGION", "us-east-1"))
    # Interpretação textual (DeepSeek-V4.1-Flash). A chave nunca tem default no código.
    deepseek_api_key: str | None = field(
        default_factory=lambda: os.getenv("DEEPSEEK_API_KEY") or os.getenv("AGENTLAB_DEEPSEEK_API_KEY")
    )
    deepseek_base_url: str = field(
        default_factory=lambda: os.getenv("DEEPSEEK_BASE_URL", "https://api.deepseek.com").rstrip("/")
    )
    deepseek_model: str = field(
        default_factory=lambda: os.getenv("DEEPSEEK_MODEL")
        or os.getenv("AGENTLAB_DEEPSEEK_MODEL", "deepseek-flash")
    )
    environment: str = field(
        default_factory=lambda: os.getenv("AGENTLAB_ENVIRONMENT", "dev")
    )

    # embeddings
    embedding_provider: str = field(
        default_factory=lambda: os.getenv("AGENTLAB_EMBEDDING_PROVIDER", "tfidf")
    )
    vector_db: str = field(default_factory=lambda: os.getenv("AGENTLAB_VECTOR_DB", "memory"))
    qdrant_url: str = field(
        default_factory=lambda: os.getenv("AGENTLAB_QDRANT_URL", "http://localhost:6333")
    )
    qdrant_knowledge_collection: str = field(
        default_factory=lambda: os.getenv("AGENTLAB_QDRANT_KNOWLEDGE", "knowledge_chunks")
    )
    qdrant_matching_collection: str = field(
        default_factory=lambda: os.getenv("AGENTLAB_QDRANT_MATCHING", "matching_professors")
    )

    # agentes
    agent_mode: str = field(default_factory=lambda: os.getenv("AGENTLAB_AGENT_MODE", "deterministic"))
    weights_profile: str = field(
        default_factory=lambda: os.getenv("AGENTLAB_WEIGHTS_PROFILE", "orientai")
    )

    # limites de contexto e tokens (§18)
    candidate_pool_size: int = field(
        default_factory=lambda: int(os.getenv("AGENTLAB_CANDIDATE_POOL", "20"))
    )
    scoring_pool_size: int = field(
        default_factory=lambda: int(os.getenv("AGENTLAB_SCORING_POOL", "10"))
    )
    explanation_pool_size: int = field(
        default_factory=lambda: int(os.getenv("AGENTLAB_EXPLANATION_POOL", "3"))
    )
    retrieval_top_k: int = field(default_factory=lambda: int(os.getenv("AGENTLAB_RETRIEVAL_K", "5")))
    # Piso de relevância do retriever: abaixo disso o chunk é descartado, para o agente
    # poder dizer honestamente que não encontrou (§51) em vez de exibir o menos pior.
    #
    # Calibrado no corpus atual com o provider TF-IDF local, em 17 consultas legítimas e 10
    # fora de domínio (script em `tests/test_rag.py::test_piso_*`). Com 0,20 e a porta de
    # termo discriminativo do retriever: 0 falso negativo e 1 falso positivo — a consulta
    # "regras sobre estacionamento no campus", cujo único termo presente no corpus é a
    # palavra genérica "regras". Um retriever lexical não distingue "regras de
    # estacionamento" de "regras de TCC" sem entender a semântica de "estacionamento"; é a
    # limitação que um modelo neural de embeddings remove.
    # RECALIBRAR ao trocar o provider de embeddings ou ampliar a base.
    retrieval_min_score: float = field(
        default_factory=lambda: float(os.getenv("AGENTLAB_RETRIEVAL_MIN_SCORE", "0.20"))
    )
    # Acima deste score a evidência é considerada forte. Entre o piso e este valor, o agente
    # responde MAS avisa que a correspondência é fraca — o usuário precisa saber disso.
    retrieval_confident_score: float = field(
        default_factory=lambda: float(os.getenv("AGENTLAB_RETRIEVAL_CONFIDENT_SCORE", "0.32"))
    )
    max_context_chars: int = field(
        default_factory=lambda: int(os.getenv("AGENTLAB_MAX_CONTEXT_CHARS", "3000"))
    )

    # guardrails
    max_input_chars: int = field(
        default_factory=lambda: int(os.getenv("AGENTLAB_MAX_INPUT_CHARS", "4000"))
    )
    llm_max_tokens: int = field(
        default_factory=lambda: int(os.getenv("AGENTLAB_LLM_MAX_TOKENS", "160"))
    )
    llm_num_ctx: int = field(
        default_factory=lambda: int(os.getenv("AGENTLAB_LLM_NUM_CTX", "2048"))
    )
    llm_num_thread: int = field(
        default_factory=lambda: int(os.getenv("AGENTLAB_LLM_NUM_THREAD", "2"))
    )
    llm_timeout_s: float = field(
        default_factory=lambda: float(os.getenv("AGENTLAB_LLM_TIMEOUT", "40"))
    )
    llm_keep_alive: str = field(
        default_factory=lambda: os.getenv("AGENTLAB_LLM_KEEP_ALIVE", "30m")
    )
    tool_timeout_s: float = field(
        default_factory=lambda: float(os.getenv("AGENTLAB_TOOL_TIMEOUT", "15"))
    )
    tool_rate_limit_per_min: int = field(
        default_factory=lambda: int(os.getenv("AGENTLAB_TOOL_RATE_LIMIT", "120"))
    )
    max_retries: int = field(default_factory=lambda: int(os.getenv("AGENTLAB_MAX_RETRIES", "2")))

    log_level: str = field(default_factory=lambda: os.getenv("AGENTLAB_LOG_LEVEL", "INFO"))

    @property
    def use_api(self) -> bool:
        return self.datasource.lower() == "api"

    @property
    def llm_enabled(self) -> bool:
        return self.llm_provider.lower() != "deterministic"


@lru_cache(maxsize=1)
def get_settings() -> Settings:
    return Settings()


def _weights_file() -> Path:
    return CONFIG_DIR / "weights.yaml"


@lru_cache(maxsize=1)
def _load_weights_document() -> dict[str, Any]:
    path = _weights_file()
    if not path.exists():
        raise WeightsError(f"Arquivo de pesos ausente: {path}")
    with path.open("r", encoding="utf-8") as handle:
        return yaml.safe_load(handle) or {}


def get_weights(profile: str | None = None) -> MatchingWeights:
    """Carrega e valida um perfil de pesos.

    Os perfis vivem em `config/weights.yaml`. `orientai` mantém paridade com o
    `MatchScoreCalculator` do backend .NET; `spec` segue a espec. §10.
    """
    document = _load_weights_document()
    profiles = document.get("matching", {}).get("profiles", {})
    name = profile or document.get("matching", {}).get("default") or "orientai"
    if name not in profiles:
        raise WeightsError(f"Perfil de pesos '{name}' não existe. Disponíveis: {sorted(profiles)}")
    raw = profiles[name]
    values = {k: float(v) for k, v in (raw.get("weights") or {}).items()}
    return MatchingWeights(name=name, values=values)


def get_policy_defaults() -> dict[str, Any]:
    document = _load_weights_document()
    return dict(document.get("policy", {}) or {})
