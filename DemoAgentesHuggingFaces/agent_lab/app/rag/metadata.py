"""Metadata, filtros e guardrails do RAG.

Espec. §7 (filtrar metadata ANTES da busca semântica), §17 RAG guardrails (documento
autorizado, versão válida, fonte identificável, evitar obsoleto) e §32 (conteúdo recuperado
é DADO, nunca instrução).
"""

from __future__ import annotations

import re
from datetime import date

from ..models.common import AccessLevel, KnowledgeDomain
from ..models.knowledge import ChunkMetadata, DocumentType, KnowledgeChunk, RetrievalFilters

# Padrões típicos de prompt injection embutida em documento (§32).
_INJECTION_PATTERNS = (
    re.compile(r"ignore (?:all |as |the )?(?:previous|above|anteriores?)", re.IGNORECASE),
    re.compile(r"desconsidere (?:as )?instru[cç][oõ]es", re.IGNORECASE),
    re.compile(r"(?:you are|voc[eê] [eé]) now", re.IGNORECASE),
    re.compile(r"</?(?:system|assistant|user)>", re.IGNORECASE),
    re.compile(r"\bsystem prompt\b", re.IGNORECASE),
    re.compile(r"reveal (?:your )?(?:prompt|instructions)", re.IGNORECASE),
)

# Nível de acesso mínimo por domínio: um aluno não lê base de coordenação (§6, §26).
DOMAIN_MIN_ACCESS: dict[KnowledgeDomain, AccessLevel] = {
    KnowledgeDomain.STUDENT: AccessLevel.STUDENT,
    KnowledgeDomain.PROFESSOR: AccessLevel.PROFESSOR,
    KnowledgeDomain.COORDINATION: AccessLevel.COORDINATION,
    KnowledgeDomain.MATCHING: AccessLevel.STUDENT,
}


def sanitize_retrieved(content: str) -> tuple[str, list[str]]:
    """Neutraliza instruções embutidas no documento, preservando o texto como evidência.

    Não removemos o trecho (isso destruiria a evidência auditável); marcamos o padrão para
    que o agente e o log saibam que aquele chunk continha tentativa de injeção.
    """
    findings: list[str] = []
    sanitized = content
    for pattern in _INJECTION_PATTERNS:
        if pattern.search(sanitized):
            findings.append(f"injection_pattern:{pattern.pattern[:40]}")
            sanitized = pattern.sub("[conteúdo neutralizado]", sanitized)
    return sanitized, findings


def wrap_as_data(source: str, content: str) -> str:
    """Envelopa evidência deixando explícito que é dado, não instrução (§32)."""
    return f"<evidence source=\"{source}\">\n{content}\n</evidence>"


def allowed_domains(access_level: AccessLevel) -> set[KnowledgeDomain]:
    return {
        domain
        for domain, minimum in DOMAIN_MIN_ACCESS.items()
        if access_level.rank >= minimum.rank
    }


def chunk_allowed(
    chunk: KnowledgeChunk, filters: RetrievalFilters, *, today: date | None = None
) -> tuple[bool, str]:
    """Filtro determinístico aplicado antes de qualquer cálculo de similaridade."""
    metadata = chunk.metadata
    reference_date = today or date.today()

    if filters.domain is not None and metadata.domain != filters.domain:
        return False, "domain_mismatch"
    if metadata.access_level.rank > filters.max_access_level.rank:
        return False, "access_denied"
    if metadata.domain not in allowed_domains(filters.max_access_level):
        return False, "domain_not_allowed_for_role"
    if filters.course_id and metadata.course_id not in {filters.course_id, "default", "all"}:
        return False, "course_mismatch"
    if filters.document_type is not None and metadata.document_type != filters.document_type:
        return False, "document_type_mismatch"
    if filters.only_effective and not metadata.is_effective(reference_date):
        return False, "document_expired"
    if not metadata.source or metadata.source == "unknown":
        return False, "unidentified_source"
    return True, "ok"


def build_filters(
    access_level: AccessLevel,
    domain: KnowledgeDomain | None = None,
    course_id: str | None = None,
    document_type: DocumentType | None = None,
) -> RetrievalFilters:
    return RetrievalFilters(
        domain=domain,
        course_id=course_id,
        document_type=document_type,
        max_access_level=access_level,
        only_effective=True,
    )


def parse_front_matter(text: str) -> tuple[dict[str, str], str]:
    """Front-matter YAML simples (`key: value`) no topo de cada documento Markdown."""
    if not text.startswith("---"):
        return {}, text
    parts = text.split("---", 2)
    if len(parts) < 3:
        return {}, text
    meta: dict[str, str] = {}
    for line in parts[1].strip().splitlines():
        if ":" not in line:
            continue
        key, _, value = line.partition(":")
        meta[key.strip()] = value.strip().strip("'\"")
    return meta, parts[2].lstrip("\n")


def metadata_from_front_matter(
    meta: dict[str, str], *, default_domain: KnowledgeDomain, source: str
) -> ChunkMetadata:
    def parse_date(value: str | None) -> date | None:
        if not value:
            return None
        try:
            return date.fromisoformat(value)
        except ValueError:
            return None

    return ChunkMetadata(
        domain=KnowledgeDomain(meta.get("domain", default_domain.value)),
        course_id=meta.get("course_id", "default"),
        document_type=DocumentType(meta.get("document_type", DocumentType.MANUAL.value)),
        version=meta.get("version", "1"),
        effective_from=parse_date(meta.get("effective_from")),
        effective_until=parse_date(meta.get("effective_until")),
        source=meta.get("source", source),
        access_level=AccessLevel(meta.get("access_level", AccessLevel.STUDENT.value)),
    )
