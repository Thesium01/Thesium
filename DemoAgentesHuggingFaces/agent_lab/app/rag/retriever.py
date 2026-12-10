"""Retriever híbrido com pipeline do espec. §49 e compressão do §50.

    query normalization → metadata filter → vector search → keyword/hybrid search
    → rerank → top N → context compression → LLM

Os parâmetros ficam expostos na tool (`domain`, `document_type`, `number_of_documents`),
seguindo o padrão do HF cookbook: dar ao agente controle do retriever habilita
query reformulation e self-query (Agentic RAG).
"""

from __future__ import annotations

import math
from collections import Counter
from dataclasses import dataclass, field

from ..config import Settings, get_settings
from ..models.common import Evidence
from ..models.knowledge import (
    KnowledgeChunk,
    RetrievalFilters,
    RetrievalResult,
    RetrievedChunk,
)
from ..observability.logging import log_event, metrics
from ..services.cache import LruCache
from ..services.embedding import concepts_of, tokenize
from .ingestion import VectorStore
from .metadata import chunk_allowed, sanitize_retrieved, wrap_as_data


# Constante de saturação do BM25 POR TERMO da consulta. Com k=2, uma força média de 2 por
# termo vale 0,5. Normalizar por termo torna consultas curtas e longas comparáveis: o BM25
# bruto cresce com o número de termos casados, então uma pergunta de 3 palavras nunca
# alcançaria o mesmo patamar de uma de 8, e um piso único não serviria para as duas.
_BM25_SATURATION_PER_TERM = 2.0


@dataclass
class _Bm25Index:
    """BM25 sobre o corpus. Busca lexical complementa a semântica (§49 hybrid search)."""

    k1: float = 1.5
    b: float = 0.75
    doc_tokens: dict[str, list[str]] = field(default_factory=dict)
    doc_freq: Counter[str] = field(default_factory=Counter)
    avg_len: float = 0.0

    def build(self, chunks: list[KnowledgeChunk]) -> None:
        self.doc_tokens = {c.chunk_id: tokenize(c.content) for c in chunks}
        self.doc_freq = Counter()
        for tokens in self.doc_tokens.values():
            self.doc_freq.update(set(tokens))
        lengths = [len(t) for t in self.doc_tokens.values()] or [1]
        self.avg_len = sum(lengths) / len(lengths)

    def discriminative_terms(self, query_tokens: list[str], *, max_share: float = 0.4) -> set[str]:
        """Termos da consulta que de fato distinguem documentos.

        Palavras que aparecem em boa parte do corpus ("regras", "professor", "grupo") não
        distinguem nada neste domínio: casá-las não é sinal de relevância. Termos ausentes do
        corpus também são descartados aqui — se "estacionamento" não existe em documento
        nenhum, não há o que casar.
        """
        total = max(1, len(self.doc_tokens))
        return {
            term
            for term in set(query_tokens)
            if 0 < self.doc_freq.get(term, 0) <= max_share * total
        }

    def score(self, query_tokens: list[str], chunk_id: str) -> float:
        tokens = self.doc_tokens.get(chunk_id)
        if not tokens:
            return 0.0
        total_docs = max(1, len(self.doc_tokens))
        frequencies = Counter(tokens)
        length = len(tokens)
        score = 0.0
        for term in query_tokens:
            tf = frequencies.get(term, 0)
            if tf == 0:
                continue
            df = self.doc_freq.get(term, 0)
            idf = math.log(1 + (total_docs - df + 0.5) / (df + 0.5))
            denominator = tf + self.k1 * (1 - self.b + self.b * length / (self.avg_len or 1))
            score += idf * tf * (self.k1 + 1) / denominator
        return score


class KnowledgeRetriever:
    """Módulo (não agente LLM), conforme recomendação da espec. §5.1.

    Responsabilidade: buscar, filtrar, devolver evidências. Não toma decisão de negócio.
    """

    def __init__(self, store: VectorStore, settings: Settings | None = None) -> None:
        self.store = store
        self.settings = settings or get_settings()
        self._bm25 = _Bm25Index()
        self._bm25.build(store.chunks)
        self._cache: LruCache[str, RetrievalResult] = LruCache(maxsize=256, ttl_s=300)
        self.injection_findings: list[str] = []

    def refresh(self) -> None:
        self.store.reindex()
        self._bm25.build(self.store.chunks)
        self._cache.clear()

    @staticmethod
    def normalize_query(query: str) -> str:
        """§49 query normalization. Perguntas viram forma afirmativa (dica do HF cookbook)."""
        cleaned = " ".join(query.strip().split())
        cleaned = cleaned.rstrip("?").strip()
        # Mais longos primeiro, senão "qual" consumiria o prefixo de "qual é".
        prefixes = (
            "quais sao", "quais são", "qual e", "qual é", "por que", "o que",
            "quantos", "quantas", "quanto", "quanta", "quais", "qual",
            "como", "onde", "quando", "quem",
        )
        lowered = cleaned.lower()
        for prefix in prefixes:
            if lowered.startswith(prefix + " "):
                cleaned = cleaned[len(prefix) :].strip()
                break
        return cleaned or query.strip()

    def retrieve(
        self,
        query: str,
        filters: RetrievalFilters,
        *,
        top_k: int | None = None,
        use_cache: bool = True,
    ) -> RetrievalResult:
        top_k = top_k or self.settings.retrieval_top_k
        normalized = self.normalize_query(query)
        cache_key = f"{normalized}|{filters.model_dump_json()}|{top_k}"
        m = metrics()
        m.retrieval_calls += 1

        if use_cache:
            cached = self._cache.get(cache_key)
            if cached is not None:
                if cached.hit:
                    m.retrieval_hits += 1
                return cached

        # 1) filtro de metadata ANTES da busca semântica (§7, §49)
        candidates: list[KnowledgeChunk] = []
        rejections: Counter[str] = Counter()
        for chunk in self.store.chunks:
            allowed, reason = chunk_allowed(chunk, filters)
            if allowed:
                candidates.append(chunk)
            else:
                rejections[reason] += 1

        if not candidates:
            result = RetrievalResult(
                query=query,
                normalized_query=normalized,
                filters=filters,
                chunks=[],
                compressed_context="",
                stats={"candidates": 0, "rejections": dict(rejections)},
            )
            self._cache.put(cache_key, result)
            log_event("rag.retrieve", hit=False, reason="no_candidate_after_filter")
            return result

        # 2) busca vetorial + 3) busca lexical BM25
        query_vector = self.store.embedding_provider.embed_one(normalized)
        query_tokens = tokenize(normalized)

        semantic_map = dict(
            self.store.search(
                query_vector,
                [chunk.chunk_id for chunk in candidates],
                top_k=len(candidates),
            )
        )
        scored: list[RetrievedChunk] = []
        for chunk in candidates:
            semantic = semantic_map.get(chunk.chunk_id, 0.0)
            lexical = self._bm25.score(query_tokens, chunk.chunk_id)
            scored.append(
                RetrievedChunk(chunk=chunk, score=0.0, lexical_score=lexical, semantic_score=semantic)
            )

        # 4) rerank: fusão + bônus por documento oficial
        #
        # O BM25 é convertido por saturação por termo, NÃO por divisão pelo máximo do lote.
        # Normalizar pelo máximo tornaria o score relativo ao conjunto recuperado: o melhor
        # candidato receberia crédito lexical total mesmo casando apenas uma palavra
        # genérica, e o piso de relevância nunca conseguiria rejeitá-lo. Com a saturação o
        # valor é absoluto e comparável entre consultas.
        term_count = max(1, len(query_tokens))
        for item in scored:
            per_term = item.lexical_score / term_count
            lexical_norm = per_term / (per_term + _BM25_SATURATION_PER_TERM)
            official_bonus = 0.05 if item.chunk.metadata.document_type.value in {
                "regulation",
                "policy",
            } else 0.0
            item.score = round(
                min(1.0, 0.6 * item.semantic_score + 0.4 * lexical_norm + official_bonus), 4
            )

        scored.sort(key=lambda i: i.score, reverse=True)

        # Dois critérios de relevância, complementares. Sem eles o retriever devolveria
        # sempre os `top_k` melhores, por piores que fossem, e o agente apresentaria trechos
        # irrelevantes como se respondessem à pergunta — o que o §51 proíbe.
        #
        # 1) Piso de score: descarta o que ficou fraco na fusão semântica + lexical.
        # 2) Porta de termo discriminativo: o trecho tem de conter ao menos um termo
        #    específico da consulta. É o critério que realmente separa "regras sobre
        #    estacionamento" (nenhum termo específico presente no corpus) de "limite de
        #    orientações" (termo específico presente), porque um limiar numérico sozinho
        #    deixa margem estreita demais entre as duas populações.
        floor = self.settings.retrieval_min_score
        discriminative = self._bm25.discriminative_terms(query_tokens)
        query_concepts = set(concepts_of(query_tokens))

        def relevant(item: RetrievedChunk) -> bool:
            if item.score < floor:
                return False
            if not discriminative and not query_concepts:
                # Consulta composta só de termos genéricos: o score decide sozinho.
                return True
            chunk_tokens = set(self._bm25.doc_tokens.get(item.chunk.chunk_id, []))
            if discriminative & chunk_tokens:
                return True
            # Conceito em comum também vale: cobre sinônimo sem sobreposição literal.
            return bool(query_concepts & set(concepts_of(list(chunk_tokens))))

        selected = [item for item in scored[:top_k] if relevant(item)]

        # 5) sanitização anti-injection: conteúdo é dado, não instrução (§32)
        findings: list[str] = []
        for item in selected:
            sanitized, chunk_findings = sanitize_retrieved(item.chunk.content)
            if chunk_findings:
                findings.extend(chunk_findings)
                item.chunk = item.chunk.model_copy(update={"content": sanitized})
        self.injection_findings = findings

        result = RetrievalResult(
            query=query,
            normalized_query=normalized,
            filters=filters,
            chunks=selected,
            compressed_context=self.compress(selected),
            stats={
                "candidates": len(candidates),
                "returned": len(selected),
                "rejections": dict(rejections),
                "injection_findings": findings,
                "max_score": selected[0].score if selected else 0.0,
                "best_rejected": (
                    round(scored[0].score, 4) if scored and not selected else None
                ),
                "min_score_floor": floor,
                "discriminative_terms": sorted(discriminative),
                "confidence": (
                    "high"
                    if selected and selected[0].score >= self.settings.retrieval_confident_score
                    else "low"
                ),
            },
        )
        if result.hit:
            m.retrieval_hits += 1
            m.retrieved_chunks += len(selected)
        self._cache.put(cache_key, result)
        log_event(
            "rag.retrieve",
            hit=result.hit,
            domain=filters.domain.value if filters.domain else "all",
            candidates=len(candidates),
            returned=len(selected),
            injection_findings=len(findings),
        )
        return result

    def compress(self, items: list[RetrievedChunk]) -> str:
        """§50: dedup, limite de N, prioriza oficial/recente e respeita orçamento de chars."""
        seen: set[str] = set()
        budget = self.settings.max_context_chars
        parts: list[str] = []
        used = 0

        ordered = sorted(
            items,
            key=lambda i: (
                0 if i.chunk.metadata.document_type.value in {"regulation", "policy"} else 1,
                -i.score,
            ),
        )
        for item in ordered:
            body = item.chunk.content.strip()
            fingerprint = body[:120]
            if fingerprint in seen:
                continue
            seen.add(fingerprint)
            block = wrap_as_data(
                f"{item.chunk.metadata.source}#{item.chunk.metadata.section or '-'}"
                f"@v{item.chunk.metadata.version}",
                body,
            )
            if used + len(block) > budget:
                remaining = budget - used
                if remaining < 200:
                    break
                block = block[:remaining] + "\n[...truncado]"
            parts.append(block)
            used += len(block)
        return "\n".join(parts)

    @staticmethod
    def to_evidence(result: RetrievalResult) -> list[Evidence]:
        """Formato do §32: `{source, content, metadata}` — sempre rastreável."""
        return [
            Evidence(
                source=(
                    f"{item.chunk.metadata.source}"
                    f"#{item.chunk.metadata.section or '-'}"
                    f"@v{item.chunk.metadata.version}"
                ),
                content=item.chunk.content.strip(),
                metadata=item.chunk.metadata.model_dump(mode="json"),
                score=item.score,
            )
            for item in result.chunks
        ]

    def multi_step(
        self,
        queries: list[str],
        filters: RetrievalFilters,
        *,
        top_k: int | None = None,
    ) -> RetrievalResult:
        """Multi-step retrieval (unidade 2.1): várias queries afirmativas, resultados fundidos.

        É o que sustenta query expansion/decomposition sem precisar de um agente LLM
        dedicado no modo determinístico.
        """
        merged: dict[str, RetrievedChunk] = {}
        stats: dict[str, object] = {"steps": []}
        for query in queries:
            partial = self.retrieve(query, filters, top_k=top_k)
            stats["steps"].append({"query": query, "returned": len(partial.chunks)})  # type: ignore[union-attr]
            for item in partial.chunks:
                existing = merged.get(item.chunk.chunk_id)
                if existing is None or item.score > existing.score:
                    merged[item.chunk.chunk_id] = item
        ordered = sorted(merged.values(), key=lambda i: i.score, reverse=True)
        limited = ordered[: (top_k or self.settings.retrieval_top_k)]
        return RetrievalResult(
            query=" | ".join(queries),
            normalized_query=" | ".join(self.normalize_query(q) for q in queries),
            filters=filters,
            chunks=limited,
            compressed_context=self.compress(limited),
            stats=stats,
        )
