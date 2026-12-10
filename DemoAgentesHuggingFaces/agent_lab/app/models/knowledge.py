"""Contratos do RAG: metadata obrigatória, chunk e resultado de retrieval.

Espec. §7 (metadata mínima), §18.1 (não enviar contexto inteiro), §32 (conteúdo é dado).
"""

from __future__ import annotations

from datetime import date
from enum import Enum
from typing import Any

from pydantic import BaseModel, Field

from .common import AccessLevel, KnowledgeDomain


class DocumentType(str, Enum):
    REGULATION = "regulation"
    FAQ = "faq"
    MANUAL = "manual"
    POLICY = "policy"
    CALENDAR = "calendar"
    GLOSSARY = "glossary"


class ChunkMetadata(BaseModel):
    """Metadata mínima do espec. §7. O filtro é aplicado ANTES da busca semântica (§49)."""

    domain: KnowledgeDomain
    course_id: str = "default"
    document_type: DocumentType = DocumentType.MANUAL
    version: str = "1"
    effective_from: date | None = None
    effective_until: date | None = None
    source: str = "unknown"
    access_level: AccessLevel = AccessLevel.STUDENT
    section: str | None = None

    def is_effective(self, on: date) -> bool:
        if self.effective_from and on < self.effective_from:
            return False
        if self.effective_until and on > self.effective_until:
            return False
        return True


class KnowledgeChunk(BaseModel):
    chunk_id: str
    content: str
    metadata: ChunkMetadata
    token_estimate: int = 0


class RetrievalFilters(BaseModel):
    domain: KnowledgeDomain | None = None
    course_id: str | None = None
    document_type: DocumentType | None = None
    max_access_level: AccessLevel = AccessLevel.STUDENT
    only_effective: bool = True


class RetrievedChunk(BaseModel):
    chunk: KnowledgeChunk
    score: float
    lexical_score: float = 0.0
    semantic_score: float = 0.0


class RetrievalResult(BaseModel):
    query: str
    normalized_query: str = ""
    filters: RetrievalFilters = Field(default_factory=RetrievalFilters)
    chunks: list[RetrievedChunk] = Field(default_factory=list)
    compressed_context: str = ""
    stats: dict[str, Any] = Field(default_factory=dict)

    @property
    def hit(self) -> bool:
        return bool(self.chunks)
