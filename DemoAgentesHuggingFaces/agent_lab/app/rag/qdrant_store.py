"""Cliente HTTP mínimo do Qdrant (stdlib). Espec. §8: uma base física, isolamento lógico.

Sem dependência `qdrant-client` para o lab continuar instalável só com o que já está no
requirements. A API REST 1.13 cobre create/upsert/search o bastante para RAG e ranking.
"""

from __future__ import annotations

import json
import uuid
from typing import Any, Sequence
from urllib.error import HTTPError, URLError
from urllib.request import Request, urlopen

from ..observability.logging import log_event


def _point_id(key: str) -> str:
    """Qdrant aceita UUID ou uint. Hash estável a partir de qualquer chunk_id/professor_id."""
    return str(uuid.uuid5(uuid.NAMESPACE_URL, key))


class QdrantClient:
    def __init__(self, base_url: str, timeout_s: float = 30.0) -> None:
        self.base_url = base_url.rstrip("/")
        self.timeout_s = timeout_s

    def _request(self, method: str, path: str, payload: dict[str, Any] | None = None) -> dict[str, Any]:
        data = None if payload is None else json.dumps(payload).encode("utf-8")
        request = Request(
            f"{self.base_url}{path}",
            data=data,
            method=method,
            headers={"Content-Type": "application/json"} if data is not None else {},
        )
        try:
            with urlopen(request, timeout=self.timeout_s) as response:
            raw = response.read().decode("utf-8")
            if not raw:
                return {}
            try:
                return json.loads(raw)
            except json.JSONDecodeError:
                return {"raw": raw}
        except HTTPError as exc:
            body = exc.read().decode("utf-8", errors="replace")
            raise RuntimeError(f"Qdrant {method} {path} → {exc.code}: {body}") from exc
        except URLError as exc:
            raise RuntimeError(f"Qdrant indisponível em {self.base_url}: {exc}") from exc

    def ready(self) -> bool:
        try:
            self._request("GET", "/readyz")
            return True
        except Exception:  # noqa: BLE001
            return False

    def ensure_collection(self, name: str, *, size: int, named: dict[str, int] | None = None) -> None:
        vectors: dict[str, Any]
        if named:
            vectors = {key: {"size": dim, "distance": "Cosine"} for key, dim in named.items()}
        else:
            vectors = {"size": size, "distance": "Cosine"}

        try:
            info = self._request("GET", f"/collections/{name}")
            existing = (
                info.get("result", {})
                .get("config", {})
                .get("params", {})
                .get("vectors", {})
            )
            if _vectors_match(existing, vectors):
                return
            log_event("qdrant.recreate_collection", collection=name, reason="schema_mismatch")
            self._request("DELETE", f"/collections/{name}")
        except RuntimeError as exc:
            if "404" not in str(exc):
                raise

        self._request("PUT", f"/collections/{name}", {"vectors": vectors})
        log_event("qdrant.collection_ready", collection=name)

    def upsert(self, collection: str, points: list[dict[str, Any]]) -> None:
        if not points:
            return
        self._request("PUT", f"/collections/{collection}/points?wait=true", {"points": points})

    def search(
        self,
        collection: str,
        vector: Sequence[float],
        *,
        limit: int,
        using: str | None = None,
        filter_payload: dict[str, Any] | None = None,
    ) -> list[dict[str, Any]]:
        body: dict[str, Any] = {
            "limit": max(1, limit),
            "with_payload": True,
            "with_vector": False,
        }
        if using:
            body["vector"] = {"name": using, "vector": list(vector)}
        else:
            body["vector"] = list(vector)
        if filter_payload:
            body["filter"] = filter_payload
        result = self._request("POST", f"/collections/{collection}/points/search", body)
        hits = result.get("result") or []
        return hits if isinstance(hits, list) else []


def _vectors_match(existing: Any, expected: dict[str, Any]) -> bool:
    if not isinstance(existing, dict):
        return False
    if "size" in expected:
        return int(existing.get("size") or 0) == int(expected["size"])
    if set(existing) != set(expected):
        return False
    return all(
        int(existing[name].get("size") or 0) == int(spec["size"])
        for name, spec in expected.items()
        if isinstance(existing.get(name), dict)
    )
