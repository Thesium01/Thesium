"""Contrato HTTP do chat. Espelhado em OrientAI.Application.Chat.ChatContracts.

Quando o backend .NET anexar esta camada, o proxy só reencaminha estes JSON.
"""

from __future__ import annotations

from typing import Any

from pydantic import BaseModel, ConfigDict, Field


class ChatSuggestion(BaseModel):
    model_config = ConfigDict(populate_by_name=True)
    id: str
    label: str
    prompt: str


class ChatTurnRequest(BaseModel):
    model_config = ConfigDict(populate_by_name=True)
    message: str = Field(min_length=1, max_length=4000)
    session_id: str | None = Field(default=None, alias="sessionId")
    mode: str | None = Field(default=None, description="deterministic | llm")
    group_id: str | None = Field(default=None, alias="groupId")
    group_title: str | None = Field(default=None, alias="groupTitle")


class ChatUiAction(BaseModel):
    model_config = ConfigDict(populate_by_name=True)
    id: str
    label: str
    prompt: str
    kind: str = "default"


class ChatUiHint(BaseModel):
    model_config = ConfigDict(populate_by_name=True)
    refresh_group_id: str | None = Field(default=None, alias="refreshGroupId")
    refresh_groups: bool = Field(default=False, alias="refreshGroups")
    pending_confirm: bool = Field(default=False, alias="pendingConfirm")
    actions: list[ChatUiAction] = Field(default_factory=list)


class ChatModelInfo(BaseModel):
    model_config = ConfigDict(populate_by_name=True)
    provider: str
    name: str
    mode: str
    conversational: bool = True


class ChatTurnResponse(BaseModel):
    model_config = ConfigDict(populate_by_name=True)
    session_id: str = Field(alias="sessionId")
    blocked: bool = False
    block_reason: str | None = Field(default=None, alias="blockReason")
    scope: str
    answer: str
    intent: str = "UNKNOWN"
    confidence: float = 0.0
    used_tools: list[str] = Field(default_factory=list, alias="usedTools")
    evidence: list[dict[str, Any]] = Field(default_factory=list)
    errors: list[str] = Field(default_factory=list)
    guardrail_results: list[str] = Field(default_factory=list, alias="guardrailResults")
    suggestions: list[ChatSuggestion] = Field(default_factory=list)
    model: ChatModelInfo
    presentation: dict[str, Any] | None = None
    trace_id: str = Field(default="", alias="traceId")
    ui: ChatUiHint | None = None
    engine: str = "unspecified"
    degraded: bool = False
    degraded_reason: str | None = Field(default=None, alias="degradedReason")
