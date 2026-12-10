"""Chunking semântico. Espec. §48 (evitar chunks arbitrariamente grandes).

Estratégia: quebrar por seção Markdown (`#`..`####`), depois por regra/pergunta-resposta e,
somente se ainda estiver grande, por parágrafo — mantendo a trilha de títulos na metadata
para reconstruir contexto.
"""

from __future__ import annotations

import hashlib
import re

from ..models.knowledge import ChunkMetadata, KnowledgeChunk

_HEADING_RE = re.compile(r"^(#{1,6})\s+(.*)$")
_RULE_RE = re.compile(r"^\s*(?:[-*]|\d+[.)])\s+")

DEFAULT_MAX_CHARS = 900
DEFAULT_MIN_CHARS = 80


def _chunk_id(source: str, section: str, index: int, content: str) -> str:
    digest = hashlib.sha1(f"{source}|{section}|{content}".encode("utf-8")).hexdigest()[:10]
    return f"{source}#{index}-{digest}"


def _split_sections(text: str) -> list[tuple[str, str]]:
    """Retorna [(trilha_de_titulos, corpo)] preservando a hierarquia."""
    sections: list[tuple[str, str]] = []
    trail: list[str] = []
    buffer: list[str] = []

    def flush() -> None:
        body = "\n".join(buffer).strip()
        if body:
            sections.append((" > ".join(trail) or "(sem seção)", body))
        buffer.clear()

    for line in text.splitlines():
        match = _HEADING_RE.match(line)
        if match:
            flush()
            level = len(match.group(1))
            title = match.group(2).strip()
            trail = trail[: level - 1]
            while len(trail) < level - 1:
                trail.append("")
            trail.append(title)
        else:
            buffer.append(line)
    flush()
    return sections


def _split_body(body: str, max_chars: int) -> list[str]:
    """Quebra o corpo preferindo fronteiras semânticas antes de fronteiras de tamanho."""
    if len(body) <= max_chars:
        return [body]

    blocks: list[str] = []
    current: list[str] = []
    for line in body.splitlines():
        starts_rule = bool(_RULE_RE.match(line))
        candidate_len = sum(len(item) + 1 for item in current) + len(line)
        if current and (starts_rule and candidate_len > max_chars * 0.6 or candidate_len > max_chars):
            blocks.append("\n".join(current).strip())
            current = [line]
        else:
            current.append(line)
    if current:
        blocks.append("\n".join(current).strip())

    # Último recurso: quebra por sentença dentro de blocos ainda grandes.
    final: list[str] = []
    for block in blocks:
        if len(block) <= max_chars:
            final.append(block)
            continue
        sentences = re.split(r"(?<=[.!?])\s+", block)
        acc: list[str] = []
        for sentence in sentences:
            if acc and sum(len(s) + 1 for s in acc) + len(sentence) > max_chars:
                final.append(" ".join(acc).strip())
                acc = [sentence]
            else:
                acc.append(sentence)
        if acc:
            final.append(" ".join(acc).strip())
    return [b for b in final if b]


def chunk_document(
    text: str,
    metadata: ChunkMetadata,
    *,
    max_chars: int = DEFAULT_MAX_CHARS,
    min_chars: int = DEFAULT_MIN_CHARS,
) -> list[KnowledgeChunk]:
    """Chunking com metadata por chunk (§48: manter metadata suficiente p/ reconstruir contexto)."""
    chunks: list[KnowledgeChunk] = []
    index = 0
    pending: tuple[str, str] | None = None

    for section, body in _split_sections(text):
        for piece in _split_body(body, max_chars):
            # Fragmentos curtos são fundidos ao anterior da mesma seção, evitando ruído.
            if pending is not None:
                prev_section, prev_body = pending
                if len(prev_body) < min_chars and prev_section == section:
                    piece = f"{prev_body}\n{piece}"
                else:
                    chunks.append(
                        _make_chunk(prev_section, prev_body, metadata, index)
                    )
                    index += 1
                pending = None
            pending = (section, piece)

    if pending is not None:
        chunks.append(_make_chunk(pending[0], pending[1], metadata, index))
    return chunks


def _make_chunk(
    section: str, body: str, metadata: ChunkMetadata, index: int
) -> KnowledgeChunk:
    chunk_metadata = metadata.model_copy(update={"section": section})
    content = f"[{section}]\n{body}" if section != "(sem seção)" else body
    return KnowledgeChunk(
        chunk_id=_chunk_id(metadata.source, section, index, body),
        content=content,
        metadata=chunk_metadata,
        token_estimate=max(1, len(content) // 4),
    )
