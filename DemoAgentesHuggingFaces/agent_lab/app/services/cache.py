"""Caches do espec. §42 (embedding, profile summary, RAG, matching) com invalidação por chave."""

from __future__ import annotations

import time
from collections import OrderedDict
from dataclasses import dataclass
from typing import Generic, Hashable, TypeVar

K = TypeVar("K", bound=Hashable)
V = TypeVar("V")


class LruCache(Generic[K, V]):
    def __init__(self, maxsize: int = 256, ttl_s: float | None = None) -> None:
        self.maxsize = maxsize
        self.ttl_s = ttl_s
        self._store: OrderedDict[K, tuple[float, V]] = OrderedDict()
        self.hits = 0
        self.misses = 0

    def get(self, key: K) -> V | None:
        entry = self._store.get(key)
        if entry is None:
            self.misses += 1
            return None
        stored_at, value = entry
        if self.ttl_s is not None and time.monotonic() - stored_at > self.ttl_s:
            del self._store[key]
            self.misses += 1
            return None
        self._store.move_to_end(key)
        self.hits += 1
        return value

    def put(self, key: K, value: V) -> None:
        self._store[key] = (time.monotonic(), value)
        self._store.move_to_end(key)
        while len(self._store) > self.maxsize:
            self._store.popitem(last=False)

    def invalidate(self, key: K) -> None:
        self._store.pop(key, None)

    def invalidate_prefix(self, prefix: str) -> int:
        """Invalidação seletiva (§42: perfil muda → invalida só o que depende dele)."""
        doomed = [k for k in self._store if isinstance(k, str) and k.startswith(prefix)]
        for key in doomed:
            del self._store[key]
        return len(doomed)

    def clear(self) -> None:
        self._store.clear()

    def __len__(self) -> int:
        return len(self._store)

    @property
    def hit_rate(self) -> float:
        total = self.hits + self.misses
        return self.hits / total if total else 0.0


@dataclass
class CacheBundle:
    """Os quatro caches nomeados pelo espec. §42."""

    embeddings: LruCache[str, object]
    profile_summaries: LruCache[str, str]
    retrieval: LruCache[str, object]
    matching: LruCache[str, object]

    @classmethod
    def default(cls) -> "CacheBundle":
        return cls(
            embeddings=LruCache(maxsize=2048),
            profile_summaries=LruCache(maxsize=512),
            retrieval=LruCache(maxsize=256, ttl_s=300),
            matching=LruCache(maxsize=128, ttl_s=300),
        )

    def invalidate_group(self, group_id: str) -> None:
        self.matching.invalidate_prefix(f"group:{group_id}")
        self.profile_summaries.invalidate(f"group:{group_id}")

    def invalidate_professor(self, professor_id: str) -> None:
        self.profile_summaries.invalidate(f"professor:{professor_id}")
        self.matching.clear()  # disponibilidade mudou → todos os rankings caducam

    def invalidate_knowledge(self) -> None:
        self.retrieval.clear()

    def snapshot(self) -> dict[str, float]:
        return {
            "embeddings_hit_rate": round(self.embeddings.hit_rate, 4),
            "retrieval_hit_rate": round(self.retrieval.hit_rate, 4),
            "matching_hit_rate": round(self.matching.hit_rate, 4),
        }
