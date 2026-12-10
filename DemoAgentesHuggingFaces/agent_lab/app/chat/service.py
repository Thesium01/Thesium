"""ChatService: guardrails → escopo → Runtime.ask → apresentação opcional."""

from __future__ import annotations

import os
import uuid
from typing import Any

from ..guardrails.input import validate_user_input
from ..guardrails.scope import classify_scope
from ..models.common import Actor, Role
from ..models.match import AgentAnswer
from ..runtime import Runtime
from .contract import ChatModelInfo, ChatSuggestion, ChatTurnRequest, ChatTurnResponse, ChatUiAction, ChatUiHint
from .presentation import build_presentation, simulated_render_enabled
from .session import ChatSession, get_session_store


_HELP_TEXT = {
    Role.STUDENT: (
        "Sou o assistente de TCC. Posso falar do status do seu grupo, das regras "
        "institucionais e de quais professores combinam com o projeto. Não aloco orientador."
    ),
    Role.PROFESSOR: (
        "Posso mostrar seu perfil de orientação, carga e como o match usa suas áreas. "
        "Alocação continua sendo decisão da coordenação."
    ),
    Role.COORDINATOR: (
        "Posso listar grupos e pendências, gerar e explicar o ranking, mostrar os melhores "
        "leads para um tema (com restrições), consultar o perfil de um professor pelo nome, "
        "listar professores com vaga, simular alocação, consultar critérios, notificações, "
        "auditoria e o catálogo acadêmico. "
        "Nenhuma alocação é efetivada sem a sua aprovação explícita."
    ),
    Role.ADMIN: (
        "Posso operar no papel da coordenação: grupos, match, critérios e auditoria."
    ),
}


class ChatService:
    def __init__(self, runtime: Runtime) -> None:
        self.runtime = runtime
        self.sessions = get_session_store()

    def turn(self, actor: Actor, request: ChatTurnRequest) -> ChatTurnResponse:
        session_id = request.session_id or f"sess_{uuid.uuid4().hex[:12]}"
        session = self.sessions.get(session_id)
        if request.group_id:
            session.group_id = request.group_id
            session.group_title = request.group_title or session.group_title
        model = self._model_info()

        validation = validate_user_input(
            request.message,
            settings=self.runtime.settings,
            block_on_injection=True,
        )
        scope = classify_scope(validation.sanitized, injection_findings=validation.findings)

        if not validation.ok or not scope.allowed:
            empty = AgentAnswer(intent="BLOCKED", answer=scope.refusal or "Pedido recusado.")
            empty.guardrail_results.extend(validation.findings)
            empty.guardrail_results.extend(scope.findings)
            return self._pack(
                actor,
                session,
                empty,
                scope.scope,
                blocked=True,
                block_reason=scope.reason or "blocked",
                model=model,
                on_group=bool(request.group_id),
                user_message=validation.sanitized,
            )

        if scope.scope == "help":
            help_answer = AgentAnswer(
                intent="HELP",
                confidence=1.0,
                answer=_HELP_TEXT.get(actor.role, _HELP_TEXT[Role.STUDENT]),
            )
            return self._pack(
                actor,
                session,
                help_answer,
                scope.scope,
                model=model,
                on_group=bool(request.group_id),
                user_message=validation.sanitized,
            )

        mode = request.mode
        answer = self.runtime.ask(actor, validation.sanitized, mode=mode, session=session)
        answer.guardrail_results.append(f"SCOPE: {scope.scope}")
        self.sessions.remember_from_answer(session, answer.data or {}, answer.intent)
        return self._pack(
            actor,
            session,
            answer,
            scope.scope,
            model=model,
            on_group=bool(request.group_id),
            user_message=validation.sanitized,
        )

    def _pack(
        self,
        actor: Actor,
        session: ChatSession,
        answer: AgentAnswer,
        scope: str,
        *,
        blocked: bool = False,
        block_reason: str | None = None,
        model: ChatModelInfo,
        on_group: bool = False,
        user_message: str = "",
    ) -> ChatTurnResponse:
        if user_message.strip() or (answer.answer or "").strip():
            session.append_exchange(user_message, answer.answer or "")
        evidence: list[dict[str, Any]] = []
        for item in answer.evidence:
            if hasattr(item, "model_dump"):
                evidence.append(item.model_dump(mode="json"))
            elif isinstance(item, dict):
                evidence.append(item)
        llm = getattr(self.runtime.context, "llm", None)
        engine = str(getattr(llm, "engine_used", None) or getattr(llm, "name", "unspecified"))
        degraded = bool(getattr(llm, "degraded", False))
        degraded_reason = getattr(llm, "degraded_reason", None)
        return ChatTurnResponse(
            session_id=session.session_id,
            blocked=blocked,
            block_reason=block_reason,
            scope=scope,
            answer=answer.answer or "",
            intent=answer.intent,
            confidence=answer.confidence,
            used_tools=list(answer.used_tools),
            evidence=evidence,
            errors=list(answer.errors),
            guardrail_results=list(answer.guardrail_results),
            suggestions=suggestions_for(actor, scope, session, on_group=on_group),
            model=model,
            presentation=build_presentation(answer, scope=scope, enabled=simulated_render_enabled()),
            trace_id=answer.trace_id,
            ui=self._ui_hint(session, answer),
            engine=engine,
            degraded=degraded,
            degraded_reason=degraded_reason,
        )

    @staticmethod
    def _ui_hint(session: ChatSession, answer: AgentAnswer) -> ChatUiHint | None:
        raw = (answer.data or {}).get("ui") or {}
        pending = session.pending is not None or bool(raw.get("pendingConfirm") or raw.get("pending_confirm"))
        refresh_group = raw.get("refreshGroupId") or raw.get("refresh_group_id")
        refresh_groups = bool(raw.get("refreshGroups") or raw.get("refresh_groups"))
        actions_raw = raw.get("actions") or []
        actions = [
            ChatUiAction(
                id=str(item.get("id") or f"act-{index}"),
                label=str(item.get("label") or "Continuar"),
                prompt=str(item.get("prompt") or ""),
                kind=str(item.get("kind") or "default"),
            )
            for index, item in enumerate(actions_raw)
            if isinstance(item, dict) and item.get("prompt")
        ]
        if not pending and not refresh_group and not refresh_groups and not actions:
            return None
        return ChatUiHint(
            refresh_group_id=str(refresh_group) if refresh_group else None,
            refresh_groups=refresh_groups,
            pending_confirm=pending,
            actions=actions,
        )

    def _model_info(self) -> ChatModelInfo:
        settings = self.runtime.settings
        provider = settings.llm_provider
        if provider == "deepseek":
            name = os.getenv("DEEPSEEK_MODEL") or settings.deepseek_model
        elif not settings.llm_enabled:
            name = "deterministic"
        else:
            name = os.getenv("AGENTLAB_OLLAMA_MODEL") or settings.ollama_model
        return ChatModelInfo(
            provider=settings.llm_provider,
            name=name,
            mode=settings.agent_mode,
            conversational=True,
        )


def suggestions_for(
    actor: Actor,
    scope: str,
    session: ChatSession | None = None,
    *,
    on_group: bool = False,
) -> list[ChatSuggestion]:
    if actor.role in {Role.COORDINATOR, Role.ADMIN}:
        if on_group:
            chips = [
                ChatSuggestion(
                    id="rank",
                    label="Ver ranking",
                    prompt="Me mostra o ranking atual deste grupo.",
                ),
                ChatSuggestion(
                    id="generate",
                    label="Gerar / refinar",
                    prompt="Gere o ranking deste grupo.",
                ),
                ChatSuggestion(
                    id="explain",
                    label="Explicar ranking",
                    prompt="Por que esses professores foram recomendados para este grupo?",
                ),
            ]
            if session and session.ranking:
                first = session.ranking[0].professor_name or "o primeiro"
                chips.append(
                    ChatSuggestion(
                        id="approve-first",
                        label=f"Alocar {first.split()[0]}",
                        prompt="Aprove o primeiro do ranking",
                    )
                )
            else:
                chips.append(
                    ChatSuggestion(
                        id="weights",
                        label="Critérios do match",
                        prompt="Quais são os pesos e critérios do match?",
                    )
                )
            return chips
        return [
            ChatSuggestion(id="unassigned", label="Grupos sem orientador", prompt="Quais grupos estão sem orientador?"),
            ChatSuggestion(id="pending", label="Rankings salvos", prompt="Quais rankings já foram gerados?"),
            ChatSuggestion(id="rank", label="Gerar ranking", prompt="Gere o ranking do grupo que ainda está em análise."),
            ChatSuggestion(id="slots", label="Professores com vaga", prompt="Quais professores ainda têm vaga para orientar?"),
            ChatSuggestion(id="weights", label="Critérios do match", prompt="Quais são os pesos e critérios do match?"),
        ]
    if actor.role is Role.PROFESSOR:
        return [
            ChatSuggestion(id="profile", label="Meu perfil", prompt="Mostre meu perfil de orientação e vagas."),
            ChatSuggestion(id="rules", label="Regras de orientação", prompt="Quais regras valem para o professor orientador?"),
        ]
    return [
        ChatSuggestion(id="status", label="Status do grupo", prompt="Qual é o status do nosso grupo de TCC e o que ainda falta?"),
        ChatSuggestion(id="match", label="Quem combina", prompt="Qual professor combina melhor com o nosso projeto?"),
        ChatSuggestion(id="rules", label="Tamanho do grupo", prompt="Quantos integrantes o grupo de TCC pode ter?"),
    ]
