"""Pipeline de ingestão: Loader → Parsing → Normalização → Chunking → Metadata → Embedding
→ Vector Store. Espec. §7.

Uma única infraestrutura vetorial com isolamento **lógico** por metadata/collection — a
espec. §8 proíbe explicitamente criar uma base física por agente sem necessidade.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path
from typing import Sequence

from ..config import KNOWLEDGE_DIR
from ..models.common import KnowledgeDomain
from ..models.knowledge import ChunkMetadata, KnowledgeChunk
from ..observability.logging import log_event
from ..services.embedding import (
    EmbeddingProvider,
    TfidfEmbeddingProvider,
    build_embedding_provider,
    dense_cosine,
    cosine_similarity,
)
from .chunking import chunk_document
from .metadata import metadata_from_front_matter, parse_front_matter


@dataclass
class VectorStore:
    """Store com isolamento lógico por `domain`.

    Em memória por default (testes offline). Com `AGENTLAB_VECTOR_DB=qdrant` a persistência
    e a busca semântica passam pelo Qdrant na VPC (§8), sem mudar o retriever.
    """

    embedding_provider: EmbeddingProvider
    chunks: list[KnowledgeChunk] = field(default_factory=list)
    vectors: dict[str, dict[str, float] | list[float]] = field(default_factory=dict)

    def add(self, chunks: list[KnowledgeChunk]) -> None:
        self.chunks.extend(chunks)

    def reindex(self) -> None:
        """(Re)ajusta o espaço vetorial ao corpus e materializa os vetores."""
        corpus = [c.content for c in self.chunks]
        self.embedding_provider.fit(corpus)
        self.vectors = {c.chunk_id: self.embedding_provider.embed_one(c.content) for c in self.chunks}
        log_event(
            "rag.reindex",
            chunks=len(self.chunks),
            provider=self.embedding_provider.model_name,
            domains=sorted({c.metadata.domain.value for c in self.chunks}),
        )

    def vector_of(self, chunk_id: str) -> dict[str, float] | list[float]:
        return self.vectors.get(chunk_id, {})

    def by_domain(self, domain: KnowledgeDomain) -> list[KnowledgeChunk]:
        return [c for c in self.chunks if c.metadata.domain == domain]

    def stats(self) -> dict[str, int]:
        counts: dict[str, int] = {}
        for chunk in self.chunks:
            counts[chunk.metadata.domain.value] = counts.get(chunk.metadata.domain.value, 0) + 1
        return counts

    def search(
        self,
        query_vector: dict[str, float] | list[float],
        candidate_ids: Sequence[str],
        *,
        top_k: int,
    ) -> list[tuple[str, float]]:
        """Busca por cosseno. Qdrant sobrescreve com ANN persistido."""
        sparse = isinstance(query_vector, dict)
        scored: list[tuple[str, float]] = []
        allowed = set(candidate_ids)
        for chunk_id, vector in self.vectors.items():
            if chunk_id not in allowed:
                continue
            if sparse and isinstance(vector, dict):
                score = cosine_similarity(query_vector, vector)
            elif not sparse and isinstance(vector, list):
                score = dense_cosine(query_vector, vector)  # type: ignore[arg-type]
            else:
                score = 0.0
            scored.append((chunk_id, score))
        scored.sort(key=lambda item: item[1], reverse=True)
        return scored[:top_k]


class QdrantVectorStore(VectorStore):
    """Persistência real no Qdrant. Os chunks continuam em memória para BM25/metadata."""

    def __init__(
        self,
        embedding_provider: EmbeddingProvider,
        *,
        url: str,
        collection: str,
        timeout_s: float = 30.0,
    ) -> None:
        super().__init__(embedding_provider=embedding_provider)
        from .qdrant_store import QdrantClient

        self.collection = collection
        self._client = QdrantClient(url, timeout_s=timeout_s)
        self._size = 0

    def reindex(self) -> None:
        super().reindex()
        if self.embedding_provider.sparse or not self.chunks:
            return
        sample = next((v for v in self.vectors.values() if isinstance(v, list) and v), None)
        if sample is None:
            return
        self._size = len(sample)
        from .qdrant_store import _point_id

        self._client.ensure_collection(self.collection, size=self._size)
        points = []
        for chunk in self.chunks:
            vector = self.vectors.get(chunk.chunk_id)
            if not isinstance(vector, list) or not vector:
                continue
            points.append(
                {
                    "id": _point_id(chunk.chunk_id),
                    "vector": vector,
                    "payload": {
                        "chunk_id": chunk.chunk_id,
                        "domain": chunk.metadata.domain.value,
                        "source": chunk.metadata.source,
                    },
                }
            )
        self._client.upsert(self.collection, points)
        log_event("qdrant.upsert_knowledge", collection=self.collection, points=len(points))

    def search(
        self,
        query_vector: dict[str, float] | list[float],
        candidate_ids: Sequence[str],
        *,
        top_k: int,
    ) -> list[tuple[str, float]]:
        if self.embedding_provider.sparse or not isinstance(query_vector, list):
            return super().search(query_vector, candidate_ids, top_k=top_k)
        from .qdrant_store import _point_id

        allowed = {_point_id(chunk_id): chunk_id for chunk_id in candidate_ids}
        hits = self._client.search(self.collection, query_vector, limit=max(top_k, len(candidate_ids)))
        ranked: list[tuple[str, float]] = []
        for hit in hits:
            payload = hit.get("payload") or {}
            chunk_id = str(payload.get("chunk_id") or "")
            if chunk_id not in candidate_ids:
                mapped = allowed.get(str(hit.get("id") or ""))
                if mapped is None:
                    continue
                chunk_id = mapped
            ranked.append((chunk_id, float(hit.get("score") or 0.0)))
        return ranked[:top_k]


def load_knowledge_base(
    knowledge_dir: Path | None = None,
    embedding_provider: EmbeddingProvider | None = None,
    settings: "Settings | None" = None,
) -> VectorStore:
    """Ingere `data/knowledge/<domain>/*.md`, com metadata vinda do front-matter."""
    from ..config import get_settings

    settings = settings or get_settings()
    root = knowledge_dir or KNOWLEDGE_DIR
    provider = embedding_provider or build_embedding_provider(settings)
    store: VectorStore = VectorStore(embedding_provider=provider)
    if settings.vector_db.lower() == "qdrant" and not provider.sparse:
        try:
            store = QdrantVectorStore(
                provider,
                url=settings.qdrant_url,
                collection=settings.qdrant_knowledge_collection,
                timeout_s=min(8.0, settings.tool_timeout_s),
            )
        except Exception as exc:  # noqa: BLE001 - sidecar não pode morrer no boot
            log_event("rag.qdrant_unavailable", error=str(exc), using="memory")
            store = VectorStore(embedding_provider=provider)

    for domain in KnowledgeDomain:
        domain_dir = root / domain.value
        if not domain_dir.exists():
            continue
        for path in sorted(domain_dir.glob("*.md")):
            raw = path.read_text(encoding="utf-8")
            front_matter, body = parse_front_matter(raw)
            metadata: ChunkMetadata = metadata_from_front_matter(
                front_matter, default_domain=domain, source=path.name
            )
            chunks = chunk_document(body, metadata)
            store.add(chunks)
            log_event(
                "rag.ingest",
                source=path.name,
                domain=metadata.domain.value,
                chunks=len(chunks),
                access_level=metadata.access_level.value,
                version=metadata.version,
            )

    try:
        store.reindex()
    except Exception as exc:  # noqa: BLE001 - Qdrant/Ollama no boot não derruba o chat
        log_event("rag.reindex_failed", error=str(exc), using="memory")
        fallback = VectorStore(embedding_provider=TfidfEmbeddingProvider() if not provider.sparse else provider)
        fallback.chunks = list(store.chunks)
        fallback.reindex()
        return fallback
    return store
