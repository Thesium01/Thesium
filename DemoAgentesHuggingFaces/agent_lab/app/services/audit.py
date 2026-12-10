"""Trilha de auditoria. Espec. §24 (persistência do matching) e §27 (observabilidade)."""

from __future__ import annotations

import json
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

from ..models.common import Actor, new_id, utc_now
from ..models.match import MatchingResult, MatchRecord
from ..observability.logging import log_event


@dataclass
class AuditEntry:
    entry_id: str
    request_id: str
    actor_id: str
    actor_role: str
    action: str
    entity: str
    entity_id: str | None
    details: dict[str, Any]
    timestamp: str

    def as_dict(self) -> dict[str, Any]:
        return {
            "entry_id": self.entry_id,
            "request_id": self.request_id,
            "actor_id": self.actor_id,
            "actor_role": self.actor_role,
            "action": self.action,
            "entity": self.entity,
            "entity_id": self.entity_id,
            "details": self.details,
            "timestamp": self.timestamp,
        }


@dataclass
class AuditService:
    """Guarda entradas em memória e, opcionalmente, em JSONL.

    O espec. §24 é explícito: nunca armazenar apenas o resultado final. Por isso
    `record_matching` expande o resultado em um `MatchRecord` por par (grupo, professor),
    com constraints, scores, pesos, documentos recuperados e versões.
    """

    sink_path: Path | None = None
    entries: list[AuditEntry] = field(default_factory=list)
    match_records: list[MatchRecord] = field(default_factory=list)

    def log(
        self,
        actor: Actor,
        action: str,
        entity: str,
        entity_id: str | None = None,
        request_id: str | None = None,
        **details: Any,
    ) -> AuditEntry:
        entry = AuditEntry(
            entry_id=new_id("audit"),
            request_id=request_id or new_id("req"),
            actor_id=actor.user_id,
            actor_role=actor.role.value,
            action=action,
            entity=entity,
            entity_id=entity_id,
            details=details,
            timestamp=utc_now().isoformat(),
        )
        self.entries.append(entry)
        log_event("audit", **entry.as_dict())
        self._flush(entry.as_dict())
        return entry

    def record_matching(self, result: MatchingResult, retrieved: list[str] | None = None) -> None:
        documents = retrieved or []
        for recommendation in result.recommendations:
            self.match_records.append(
                MatchRecord(
                    request_id=result.request_id,
                    group_id=result.group_id,
                    professor_id=recommendation.professor_id,
                    eligibility_result=True,
                    hard_constraints=recommendation.constraints,
                    scores=recommendation.scores,
                    weights=result.weights,
                    retrieved_documents=documents,
                    guardrail_results=result.guardrail_results,
                    final_score=recommendation.score,
                    rank=recommendation.rank,
                    versions=result.versions,
                )
            )
        for rejected in result.rejected:
            self.match_records.append(
                MatchRecord(
                    request_id=result.request_id,
                    group_id=result.group_id,
                    professor_id=rejected.professor_id,
                    eligibility_result=False,
                    hard_constraints=rejected.constraints,
                    weights=result.weights,
                    retrieved_documents=documents,
                    versions=result.versions,
                )
            )

    def records_for(self, group_id: str) -> list[MatchRecord]:
        return [r for r in self.match_records if r.group_id == group_id]

    def tail(self, limit: int = 20) -> list[dict[str, Any]]:
        return [e.as_dict() for e in self.entries[-limit:]]

    def _flush(self, payload: dict[str, Any]) -> None:
        if self.sink_path is None:
            return
        self.sink_path.parent.mkdir(parents=True, exist_ok=True)
        with self.sink_path.open("a", encoding="utf-8") as handle:
            handle.write(json.dumps(payload, ensure_ascii=False, default=str) + "\n")
