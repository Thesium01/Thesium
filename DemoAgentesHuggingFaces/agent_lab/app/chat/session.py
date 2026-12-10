"""Memória curta da sessão de chat: grupo da tela, ranking recente e confirmação HITL."""

from __future__ import annotations

import re
import unicodedata
from dataclasses import dataclass, field
from threading import Lock
from time import time
from typing import Any


@dataclass
class RankPick:
    rank: int
    professor_id: str
    professor_name: str = ""
    score: float | None = None
    suggestion_id: str | None = None


@dataclass
class PendingPair:
    group_id: str
    group_title: str = ""
    theme: str = ""
    professor_id: str = ""
    professor_name: str = ""
    suggestion_id: str | None = None
    alternatives: list[RankPick] = field(default_factory=list)


@dataclass
class PendingConfirm:
    intent: str
    group_id: str | None = None
    group_title: str | None = None
    professor_id: str | None = None
    professor_name: str | None = None
    suggestion_id: str | None = None
    pairs: list[PendingPair] = field(default_factory=list)


@dataclass
class ChatTurn:
    role: str
    content: str


_MAX_EXCHANGES = 6
_MAX_TURN_CHARS = 700
_GROUP_ANAPHORA = (
    "esse grupo",
    "este grupo",
    "desse grupo",
    "deste grupo",
    "nesse grupo",
    "neste grupo",
    "naquele grupo",
    "aquele grupo",
    "o mesmo grupo",
    "esse tema",
    "este tema",
    "desse tema",
    "neste tema",
    "nesse tema",
)
_SHORT_FOLLOWUP = re.compile(
    r"^(?:e\s+)?"
    r"(?:qual(?:\s+[eé])?\s+|me\s+d[eê]\s+|mostra(?:r)?\s+|mostre\s+)?"
    r"(?:o|a)\s+"
    r"(?:status|orientador|orientadora|tema|integrantes|proposta)"
    r"(?:\s+(?:disso|dele|dela))?"
    r"\s*[?.!]?\s*$",
    re.I,
)


@dataclass
class ChatSession:
    session_id: str
    group_id: str | None = None
    group_title: str | None = None
    professor_id: str | None = None
    professor_name: str | None = None
    ranking: list[RankPick] = field(default_factory=list)
    pending: PendingConfirm | None = None
    last_intent: str | None = None
    turns: list[ChatTurn] = field(default_factory=list)
    updated_at: float = field(default_factory=time)

    def append_exchange(self, user_message: str, assistant_message: str) -> None:
        user = _clip_turn(user_message)
        assistant = _clip_turn(assistant_message)
        if user:
            self.turns.append(ChatTurn(role="user", content=user))
        if assistant:
            self.turns.append(ChatTurn(role="assistant", content=assistant))
        extra = len(self.turns) - (_MAX_EXCHANGES * 2)
        if extra > 0:
            self.turns = self.turns[extra:]
        self.updated_at = time()

    def transcript(self, *, limit: int = 6) -> str:
        lines: list[str] = []
        for turn in self.turns[-limit:]:
            who = "Usuário" if turn.role == "user" else "Assistente"
            lines.append(f"{who}: {turn.content}")
        return "\n".join(lines)

    def history_messages(self, *, limit: int = 6) -> list[dict[str, str]]:
        items = [
            {"role": turn.role, "content": turn.content}
            for turn in self.turns[-limit:]
        ]
        if items and items[0]["role"] == "assistant":
            items = items[1:]
        return items

    def refers_to_current_group(self, message: str) -> bool:
        text = (message or "").lower()
        return bool(self.group_id and any(phrase in text for phrase in _GROUP_ANAPHORA))

    def followup_targets_current_group(self, message: str) -> bool:
        if not self.group_id:
            return False
        if self.refers_to_current_group(message):
            return True
        return bool(_SHORT_FOLLOWUP.match((message or "").strip()))


class SessionStore:
    def __init__(self, ttl_s: float = 3600.0) -> None:
        self._ttl = ttl_s
        self._lock = Lock()
        self._items: dict[str, ChatSession] = {}

    def get(self, session_id: str) -> ChatSession:
        now = time()
        with self._lock:
            self._gc(now)
            session = self._items.get(session_id)
            if session is None:
                session = ChatSession(session_id=session_id)
                self._items[session_id] = session
            session.updated_at = now
            return session

    def remember_from_answer(self, session: ChatSession, answer_data: dict[str, Any], intent: str) -> None:
        session.last_intent = intent
        session.updated_at = time()
        group_id = (
            answer_data.get("group_id")
            or answer_data.get("groupId")
            or (answer_data.get("assignment") or {}).get("group_id")
        )
        group_title = answer_data.get("group_title") or answer_data.get("groupTitle")
        if group_id:
            session.group_id = str(group_id)
        if group_title:
            session.group_title = str(group_title)

        ranking = self._ranking_from(answer_data)
        if ranking:
            session.ranking = ranking
            first = ranking[0]
            session.professor_id = first.professor_id
            session.professor_name = first.professor_name

        if intent == "PROFESSOR_DETAIL":
            professor = answer_data.get("professor") or answer_data.get("profile") or answer_data
            pid = professor.get("professor_id") or professor.get("professorId")
            pname = professor.get("name") or professor.get("nome")
            if pid:
                session.professor_id = str(pid)
            if pname:
                session.professor_name = str(pname)

        pending = answer_data.get("pending")
        if isinstance(pending, PendingConfirm):
            session.pending = pending
        elif pending is None and answer_data.get("clear_pending"):
            session.pending = None

    @staticmethod
    def _ranking_from(data: dict[str, Any]) -> list[RankPick]:
        raw = data.get("suggestions") or data.get("leads") or data.get("recommendations") or []
        if not isinstance(raw, list):
            return []
        picks: list[RankPick] = []
        for index, item in enumerate(raw, start=1):
            if not isinstance(item, dict):
                continue
            professor_id = str(
                item.get("professor_id")
                or item.get("professorId")
                or ""
            )
            if not professor_id:
                continue
            name = str(
                item.get("professor_name")
                or item.get("professorNome")
                or item.get("professor")
                or professor_id
            )
            score_raw = item.get("score")
            try:
                score = float(score_raw) if score_raw is not None else None
            except (TypeError, ValueError):
                score = None
            rank_raw = item.get("ranking") or item.get("rank") or index
            try:
                rank = int(rank_raw)
            except (TypeError, ValueError):
                rank = index
            suggestion_id = item.get("id") or item.get("suggestionId") or item.get("sugestaoId")
            picks.append(
                RankPick(
                    rank=rank,
                    professor_id=professor_id,
                    professor_name=name,
                    score=score,
                    suggestion_id=str(suggestion_id) if suggestion_id else None,
                )
            )
        return picks

    def _gc(self, now: float) -> None:
        expired = [key for key, item in self._items.items() if now - item.updated_at > self._ttl]
        for key in expired:
            self._items.pop(key, None)


def _clip_turn(text: str) -> str:
    cleaned = (text or "").strip()
    if len(cleaned) <= _MAX_TURN_CHARS:
        return cleaned
    return cleaned[: _MAX_TURN_CHARS - 1] + "…"


def _fold(text: str) -> str:
    normalized = unicodedata.normalize("NFKD", text or "")
    without_marks = "".join(ch for ch in normalized if not unicodedata.combining(ch))
    return re.sub(r"[^a-z0-9\s]", " ", without_marks.lower())


def _group_id_of(item: dict[str, Any]) -> str:
    return str(item.get("group_id") or item.get("groupId") or "").strip()


def _title_of(item: dict[str, Any]) -> str:
    return str(
        item.get("title")
        or item.get("titulo")
        or item.get("group_title")
        or item.get("groupTitle")
        or ""
    ).strip()


def _collect_groups(payload: Any) -> list[dict[str, Any]]:
    if isinstance(payload, list):
        return [
            item
            for item in payload
            if isinstance(item, dict) and (_group_id_of(item) or _title_of(item))
        ]
    if not isinstance(payload, dict):
        return []
    for key in ("grupos", "groups"):
        raw = payload.get(key)
        if isinstance(raw, list) and raw:
            return [item for item in raw if isinstance(item, dict)]
    nested: list[dict[str, Any]] = []
    for student in payload.get("students") or []:
        if not isinstance(student, dict):
            continue
        nested.extend(group for group in (student.get("groups") or []) if isinstance(group, dict))
    if nested:
        return nested
    if _group_id_of(payload) or _title_of(payload):
        return [payload]
    return []


def _unique_mention(groups: list[dict[str, Any]], folded_answer: str) -> dict[str, Any] | None:
    if len(groups) == 1:
        return groups[0]
    hits: list[dict[str, Any]] = []
    seen: set[str] = set()
    for group in groups:
        key = _group_id_of(group) or _title_of(group)
        labels = (
            " ".join(_fold(_title_of(group)).split()),
            " ".join(_fold(str(group.get("theme") or group.get("tema") or "")).split()),
        )
        if key in seen:
            continue
        if any(len(label) >= 12 and label in folded_answer for label in labels):
            hits.append(group)
            seen.add(key)
    if len(hits) == 1:
        return hits[0]
    return None


_SINGLE_GROUP_ACTIONS = {
    "get_group_profile",
    "get_my_group",
    "get_active_project",
    "get_matching_results",
    "run_matching",
    "get_backend_suggestions",
    "generate_backend_suggestions",
    "list_group_members",
    "list_group_projects",
    "explain_match",
}


def focus_group(calls: list[dict[str, Any]], answer_text: str) -> tuple[str, str | None] | None:
    """Um grupo só entra na sessão quando a tool ou a resposta final o identifica."""
    focus: tuple[str, str | None] | None = None
    folded_answer = " ".join(_fold(answer_text).split())
    for call in calls:
        action = str(call.get("action") or "")
        arguments = call.get("arguments") if isinstance(call.get("arguments"), dict) else {}
        groups = _collect_groups(call.get("payload"))
        arg_id = str(arguments.get("group_id") or arguments.get("groupId") or "").strip()
        if action in _SINGLE_GROUP_ACTIONS or arg_id:
            group_id = arg_id or (_group_id_of(groups[0]) if len(groups) == 1 else "")
            title = ""
            if len(groups) == 1:
                title = _title_of(groups[0])
            elif group_id:
                title = next((_title_of(item) for item in groups if _group_id_of(item) == group_id), "")
            if group_id:
                focus = (group_id, title or None)
            continue
        picked = _unique_mention(groups, folded_answer)
        if not picked:
            continue
        group_id = _group_id_of(picked)
        if group_id:
            focus = (group_id, _title_of(picked) or None)
    return focus


_STORE = SessionStore()


def get_session_store() -> SessionStore:
    return _STORE
