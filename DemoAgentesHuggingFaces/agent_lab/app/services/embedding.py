"""Abstração de embeddings. Espec. §9, §10 (múltiplos embeddings), §42 (cache).

`TfidfEmbeddingProvider` é o default porque a máquina da POC não tem
`sentence-transformers`/`torch`/`faiss`. Ele constrói um espaço vetorial esparso
(TF-IDF com n-gramas de caractere + palavra) ajustado ao corpus do domínio — suficiente
para medir proximidade semântica em português sem correspondência textual literal, que é
exatamente o objetivo descrito no §9.

Trocar por `sentence-transformers`/Ollama/Bedrock não exige mudança em matching, RAG ou
agentes: todos dependem apenas de `EmbeddingProvider`.
"""

from __future__ import annotations

import hashlib
import math
import re
import unicodedata
from abc import ABC, abstractmethod
from collections import Counter
from typing import Iterable, Sequence

from ..config import Settings, get_settings
from ..observability.logging import log_event
from .cache import LruCache

_TOKEN_RE = re.compile(r"[a-z0-9]+")

_STOPWORDS = {
    # artigos, preposições e conjunções
    "a", "ao", "aos", "as", "com", "como", "da", "das", "de", "do", "dos", "e", "em", "na",
    "nas", "no", "nos", "o", "os", "ou", "para", "pela", "pelo", "por", "que", "se", "sem",
    "um", "uma", "sobre", "entre", "apos", "ate", "mas", "tambem", "quando", "onde",
    # possessivos e demonstrativos: nunca discriminam documento
    "meu", "meus", "minha", "minhas", "nosso", "nossos", "nossa", "nossas", "seu", "seus",
    "sua", "suas", "este", "esta", "esse", "essa", "isso", "aquele", "aquela",
    # verbos auxiliares e de alta frequência
    "ser", "sao", "eh", "foi", "esta", "estao", "tem", "ter", "tenho", "temos", "havia",
    "pode", "podem", "posso", "podemos", "deve", "devem", "fazer", "faz",
    # inglês (documentação técnica ocasional)
    "the", "of", "and", "for", "to", "in", "on", "with", "is", "are", "be", "can", "will",
}


def normalize_text(text: str) -> str:
    """Normalização compartilhada por embeddings e retrieval (§49 query normalization)."""
    lowered = unicodedata.normalize("NFKD", text.lower())
    stripped = "".join(ch for ch in lowered if not unicodedata.combining(ch))
    return stripped


def tokenize(text: str, *, keep_stopwords: bool = False) -> list[str]:
    tokens = _TOKEN_RE.findall(normalize_text(text))
    if keep_stopwords:
        return tokens
    return [t for t in tokens if t not in _STOPWORDS and len(t) > 1]


def char_ngrams(token: str, n: int = 4) -> list[str]:
    """N-gramas de caractere dão robustez a flexão e grafia (ex.: 'aprendizado'/'aprendizagem')."""
    if len(token) <= n:
        return [token]
    return [token[i : i + n] for i in range(len(token) - n + 1)]


# Ponte de concepção para o domínio do TCC.
#
# Um modelo neural de embeddings sabe que "aprendizado de máquina" e "inteligência
# artificial" são próximos. TF-IDF não sabe: sem sobreposição literal, o cosseno é zero — e
# a espec. §9 exige exatamente medir proximidade "sem depender de correspondência textual
# literal". Enquanto `sentence-transformers` não estiver disponível no ambiente, este léxico
# projeta termos de superfície em conceitos canônicos, que entram como features extras.
#
# É um paliativo consciente, não a solução final: trocar `AGENTLAB_EMBEDDING_PROVIDER` para
# `ollama` ou `bedrock` torna este léxico irrelevante, sem mudar nenhuma outra camada.
CONCEPT_LEXICON: dict[str, tuple[str, ...]] = {
    "ia": (
        "inteligencia artificial", "aprendizado de maquina", "machine learning", "ml",
        "aprendizado", "redes neurais", "deep learning", "modelo preditivo", "predicao",
        "previsao", "recomendacao", "classificacao", "pytorch", "scikit", "sklearn",
    ),
    "dados": (
        "ciencia de dados", "data science", "engenharia de dados", "analise de dados",
        "series temporais", "etl", "pipeline", "dataset", "analytics", "dashboard",
        "business intelligence", "power bi", "sql", "postgresql", "banco de dados",
    ),
    "software": (
        "engenharia de software", "arquitetura", "sistemas distribuidos", "microservicos",
        "qualidade de software", "escalabilidade", "observabilidade", "kafka", "docker",
        "spring", "java", "api", "fastapi", "backend",
    ),
    "seguranca": (
        "seguranca da informacao", "seguranca", "lgpd", "privacidade", "conformidade",
        "compliance", "auditoria", "criptografia", "hardening", "vulnerabilidade",
    ),
    "infra": (
        "infraestrutura", "nuvem", "cloud", "aws", "terraform", "iac",
        "infraestrutura como codigo", "kubernetes", "linux", "devops",
    ),
    "negocio": (
        "gestao", "negocio", "processos", "indicadores", "kpi", "roi", "viabilidade",
        "transformacao digital", "maturidade", "governanca", "estrategia", "economia",
        "mercado", "modelo de negocio", "custo",
    ),
    "ux": (
        "experiencia do usuario", "ux", "usabilidade", "acessibilidade", "interface",
        "interacao humano computador", "design", "figma", "frontend", "react",
    ),
    "pesquisa": (
        "metodologia", "estudo de caso", "survey", "experimental", "design science",
        "qualitativa", "quantitativa", "econometrica", "revisao de literatura",
    ),
    "varejo": ("varejo", "vendas", "estoque", "demanda", "comercio", "loja", "produto"),
}

# Índice invertido: expressão de superfície → conceitos. As chaves passam pelo MESMO
# tokenizador do texto, senão "aprendizado de maquina" nunca casaria com o texto tokenizado
# (que perde a stopword "de").
_CONCEPT_INDEX: dict[str, tuple[str, ...]] = {}
for _concept, _surfaces in CONCEPT_LEXICON.items():
    for _surface in _surfaces:
        _key = " ".join(tokenize(_surface))
        if not _key:
            continue
        _CONCEPT_INDEX[_key] = _CONCEPT_INDEX.get(_key, ()) + (_concept,)

# Tamanho máximo, em tokens, das expressões do léxico — limita a janela de busca.
_MAX_CONCEPT_NGRAM = max(len(key.split()) for key in _CONCEPT_INDEX)


def concepts_of(tokens: list[str]) -> list[str]:
    """Projeta tokens em conceitos canônicos, considerando expressões multi-palavra."""
    found: list[str] = []
    total = len(tokens)
    for start in range(total):
        for size in range(1, min(_MAX_CONCEPT_NGRAM, total - start) + 1):
            phrase = " ".join(tokens[start : start + size])
            for concept in _CONCEPT_INDEX.get(phrase, ()):
                found.append(concept)
    return found


def cosine_similarity(a: dict[str, float], b: dict[str, float]) -> float:
    """Cosseno entre vetores esparsos. Espec. §16 `calculate_similarity`."""
    if not a or not b:
        return 0.0
    smaller, larger = (a, b) if len(a) <= len(b) else (b, a)
    dot = sum(value * larger.get(key, 0.0) for key, value in smaller.items())
    if dot == 0.0:
        return 0.0
    norm_a = math.sqrt(sum(v * v for v in a.values()))
    norm_b = math.sqrt(sum(v * v for v in b.values()))
    if norm_a == 0.0 or norm_b == 0.0:
        return 0.0
    return max(0.0, min(1.0, dot / (norm_a * norm_b)))


def dense_cosine(a: Sequence[float], b: Sequence[float]) -> float:
    if not a or not b or len(a) != len(b):
        return 0.0
    dot = sum(x * y for x, y in zip(a, b))
    norm_a = math.sqrt(sum(x * x for x in a))
    norm_b = math.sqrt(sum(y * y for y in b))
    if norm_a == 0.0 or norm_b == 0.0:
        return 0.0
    return max(0.0, min(1.0, dot / (norm_a * norm_b)))


class EmbeddingProvider(ABC):
    """Contrato de embeddings. `model_name`/`version` entram em `Versions` (§43)."""

    model_name: str = "abstract"
    version: str = "1"
    sparse: bool = True

    @abstractmethod
    def embed_one(self, text: str) -> dict[str, float] | list[float]:
        ...

    def embed_many(self, texts: Sequence[str]) -> list[dict[str, float] | list[float]]:
        return [self.embed_one(t) for t in texts]

    def similarity(self, a: str, b: str) -> float:
        va, vb = self.embed_one(a), self.embed_one(b)
        if isinstance(va, dict) and isinstance(vb, dict):
            return cosine_similarity(va, vb)
        return dense_cosine(va, vb)  # type: ignore[arg-type]

    def fit(self, corpus: Iterable[str]) -> "EmbeddingProvider":
        """Providers que dependem do corpus (TF-IDF) sobrescrevem; os demais ignoram."""
        return self


class TfidfEmbeddingProvider(EmbeddingProvider):
    """TF-IDF esparso (palavra + n-grama de caractere) com IDF ajustado ao corpus."""

    model_name = "tfidf-local"
    version = "1"
    sparse = True

    def __init__(self, *, ngram: int = 4, cache_size: int = 512) -> None:
        self.ngram = ngram
        self._idf: dict[str, float] = {}
        self._documents = 0
        self._cache: LruCache[str, dict[str, float]] = LruCache(maxsize=cache_size)

    def _features(self, text: str) -> Counter[str]:
        """Palavra + n-grama de caractere + bigrama + conceito canônico.

        Os quatro níveis são complementares: palavra pega o termo exato, n-grama absorve
        flexão, bigrama captura expressões e conceito faz a ponte semântica entre termos
        diferentes do mesmo campo (ex.: "machine learning" ↔ "inteligência artificial").
        """
        features: Counter[str] = Counter()
        tokens = tokenize(text)
        for token in tokens:
            features[f"w:{token}"] += 1
            for gram in char_ngrams(token, self.ngram):
                features[f"c:{gram}"] += 1
        for first, second in zip(tokens, tokens[1:]):
            features[f"b:{first}_{second}"] += 1
        for concept in concepts_of(tokens):
            features[f"k:{concept}"] += 1
        return features

    def fit(self, corpus: Iterable[str]) -> "TfidfEmbeddingProvider":
        document_frequency: Counter[str] = Counter()
        total = 0
        for text in corpus:
            total += 1
            document_frequency.update(set(self._features(text)))
        self._documents = total
        self._idf = {
            term: math.log((1 + total) / (1 + freq)) + 1.0
            for term, freq in document_frequency.items()
        }
        self._cache.clear()
        log_event("embedding.fit", provider=self.model_name, documents=total, terms=len(self._idf))
        return self

    def _default_idf(self) -> float:
        return math.log((1 + self._documents) / 1) + 1.0 if self._documents else 1.0

    def embed_one(self, text: str) -> dict[str, float]:
        key = hashlib.sha1(text.encode("utf-8")).hexdigest()
        cached = self._cache.get(key)
        if cached is not None:
            return cached
        features = self._features(text)
        if not features:
            self._cache.put(key, {})
            return {}
        max_freq = max(features.values())
        default_idf = self._default_idf()
        vector = {
            term: (0.5 + 0.5 * freq / max_freq) * self._idf.get(term, default_idf)
            for term, freq in features.items()
        }
        self._cache.put(key, vector)
        return vector


class ProviderBackedEmbeddingProvider(EmbeddingProvider):
    """Embeddings densos delegados ao `LLMProvider` (Ollama/Bedrock)."""

    sparse = False

    def __init__(self, llm: "object", model_name: str, version: str = "1") -> None:
        self._llm = llm
        self.model_name = model_name
        self.version = version
        self._cache: LruCache[str, list[float]] = LruCache(maxsize=1024)

    def embed_one(self, text: str) -> list[float]:
        key = hashlib.sha1(text.encode("utf-8")).hexdigest()
        cached = self._cache.get(key)
        if cached is not None:
            return cached
        vector = self._llm.embed([text])[0]  # type: ignore[attr-defined]
        self._cache.put(key, vector)
        return vector

    def embed_many(self, texts: Sequence[str]) -> list[list[float]]:
        return self._llm.embed(list(texts))  # type: ignore[attr-defined,return-value]


def build_embedding_provider(settings: Settings | None = None) -> EmbeddingProvider:
    """Fábrica com degradação: se o provider remoto falhar, cai para TF-IDF local."""
    settings = settings or get_settings()
    kind = settings.embedding_provider.lower()
    if kind in {"tfidf", "local", ""}:
        return TfidfEmbeddingProvider()
    try:
        from .llm import BedrockProvider, OllamaProvider

        if kind == "ollama":
            provider = OllamaProvider(settings)
            provider.embed(["ping"])
            return ProviderBackedEmbeddingProvider(provider, settings.ollama_embedding_model)
        if kind == "bedrock":
            provider = BedrockProvider(settings)
            return ProviderBackedEmbeddingProvider(provider, settings.bedrock_embedding_model)
    except Exception as exc:  # noqa: BLE001
        log_event("embedding.init_failed", provider=kind, error=str(exc), using="tfidf-local")
    return TfidfEmbeddingProvider()
