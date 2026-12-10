"""Base dos agentes. Espec. §4 (separação de agentes), §31 (prompts), §40 (structured output).

Cada agente possui dois modos:

* `deterministic` — classificação de intenção por regras + skills. Zero LLM, zero token.
  É o baseline obrigatório do §58 e o caminho padrão.
* `llm` — intenção conhecida: tools determinísticas + redação. Intenção UNKNOWN:
  ciclo curto Pensamento–Ação–Observação (no máximo 2 tools da allowlist).
  O loop do smolagents fica em `app/smol/agents.py` para demos, não no chat do produto.

A allowlist do agente é derivada do `ToolRegistry` + RBAC, então um agente jamais consegue
chamar uma tool fora do seu escopo — nem no modo LLM, onde o LLM escolhe as chamadas.
"""

from __future__ import annotations

import json
import re
from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from typing import Any, Callable, TYPE_CHECKING

if TYPE_CHECKING:
    from ..chat.session import ChatSession
from ..chat.session import focus_group
from ..chat.turn_state import current_message, current_session

from ..guardrails.input import validate_user_input
from ..models.common import Actor, Evidence, Role, new_id
from ..models.match import AgentAnswer
from ..observability.logging import log_event, metrics
from ..tools.registry import ToolContext, ToolRegistry


# Um identificador é um GUID ou um código com dígito (G001, PR002, 2026-2). Exigir dígito
# evita capturar preposições em frases como "status do grupo de TCC" (onde "de" seria lido
# como id) — erro que transformava uma pergunta legítima em violação de escopo.
_ID_PATTERN = re.compile(
    r"^(?:[0-9a-fA-F]{8}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{12}"
    r"|[A-Za-z]{0,4}\d[A-Za-z0-9_-]*)$"
)


def looks_like_identifier(candidate: str) -> bool:
    return bool(candidate) and len(candidate) <= 64 and bool(_ID_PATTERN.match(candidate))


def extract_identifier(message: str, keywords: tuple[str, ...]) -> str | None:
    """Extrai um identificador que apareça após uma das palavras-chave.

    Retorna None quando nada no texto se parece com um id — é melhor pedir o id ao usuário
    do que agir sobre um palpite.
    """
    for keyword in keywords:
        for match in re.finditer(
            rf"{keyword}\w*[\s:#]+([A-Za-z0-9][A-Za-z0-9_-]{{0,63}})", message, re.IGNORECASE
        ):
            candidate = match.group(1)
            if looks_like_identifier(candidate):
                return candidate
    return None


@dataclass(frozen=True)
class IntentRule:
    """Regra determinística de intenção. Ordem de avaliação = ordem de prioridade."""

    intent: str
    patterns: tuple[str, ...]
    confidence: float = 0.8

    def matches(self, text: str) -> bool:
        return any(re.search(pattern, text, flags=re.IGNORECASE) for pattern in self.patterns)


@dataclass
class AgentSpec:
    name: str
    role: Role
    description: str
    system_prompt: str
    prompt_version: str = "1"
    intents: tuple[IntentRule, ...] = ()
    forbidden: tuple[str, ...] = ()


class BaseAgent(ABC):
    """Contrato comum. Subclasses declaram `spec` e implementam `handle_intent`."""

    spec: AgentSpec

    def __init__(self, context: ToolContext, registry: ToolRegistry) -> None:
        self.context = context
        self.registry = registry
        self._session = None
        self._handlers: dict[str, Callable[[Actor, str, AgentAnswer], None]] = {}
        self.register_handlers()

    def _allowed_intents(self) -> set[str]:
        return {rule.intent for rule in self.spec.intents} | {"CONFIRM", "CANCEL", "UNKNOWN", "HELP"}

    def _guess_intent_from_entities(self, actor: Actor, text: str) -> tuple[str, float] | None:
        """Nome de pessoa resolvido no cadastro, antes de pedir intenção ao LLM."""
        return None

    def _loose_intent_plausible(self, intent: str, text: str) -> bool:
        return True

    def _classify_loose(self, text: str, mode: str) -> tuple[str, float]:
        """Só entra se o regex falhou. Allowlist rígida — o LLM não inventa ação."""
        settings = self.context.settings
        if mode != "llm" or not settings.llm_enabled:
            return "UNKNOWN", 0.0
        if settings.llm_provider in {"deterministic", "none", ""}:
            return "UNKNOWN", 0.0
        allowed = sorted(self._allowed_intents())
        schema = {
            "type": "object",
            "properties": {
                "intent": {"type": "string", "enum": allowed},
                "confidence": {"type": "number"},
            },
            "required": ["intent"],
        }
        prompt = (
            "Classifique a intenção do usuário. Responda só JSON.\n"
            f"Intenções permitidas: {', '.join(allowed)}\n"
            f"Mensagem: {text[:500]}\n"
        )
        try:
            payload = self.context.llm.structured_output(
                prompt,
                schema=schema,
                system="Você só escolhe uma intenção da lista. Se não tiver certeza, use UNKNOWN.",
                max_tokens=40,
            )
        except Exception:  # noqa: BLE001 - classificador nunca derruba o turno
            return "UNKNOWN", 0.0
        intent = str(payload.get("intent") or "UNKNOWN").upper()
        if intent not in self._allowed_intents() or not self._loose_intent_plausible(intent, text):
            return "UNKNOWN", 0.0
        try:
            confidence = float(payload.get("confidence") or 0.55)
        except (TypeError, ValueError):
            confidence = 0.55
        return intent, max(0.0, min(0.8, confidence))

    # --- allowlist ---

    def allowed_tools(self) -> list[str]:
        return [spec.name for spec in self.registry.for_role(self.spec.role)]

    def tool_catalog(self) -> list[dict[str, Any]]:
        return self.registry.catalog(self.spec.role)

    # --- intenção ---

    def classify(self, text: str) -> tuple[str, float]:
        """Classificação determinística. Modelo pequeno/LLM só entra no modo `llm` (§18.6)."""
        for rule in self.spec.intents:
            if rule.matches(text):
                return rule.intent, rule.confidence
        return "UNKNOWN", 0.0

    @abstractmethod
    def register_handlers(self) -> None:
        """Preencha `self._handlers` mapeando intenção → função."""

    def handler_for(self, intent: str) -> Callable[[Actor, str, AgentAnswer], None] | None:
        return self._handlers.get(intent)

    # --- execução ---

    def run(
        self,
        actor: Actor,
        message: str,
        *,
        mode: str | None = None,
        session: "ChatSession | None" = None,
    ) -> AgentAnswer:
        """Ponto de entrada único. Aplica input guardrails antes de qualquer coisa (§17)."""
        mode = (mode or self.context.settings.agent_mode).lower()
        self._session = session
        answer = AgentAnswer(trace_id=new_id("trace"))

        if actor.role is not self.spec.role and actor.role not in {Role.ADMIN, Role.SYSTEM}:
            answer.errors.append(
                f"Agente '{self.spec.name}' atende o papel {self.spec.role.value}; "
                f"ator tem papel {actor.role.value}."
            )
            answer.guardrail_results.append("VIOLATION: agent_role_mismatch")
            metrics().guardrail_failures += 1
            return answer

        validation = validate_user_input(message, settings=self.context.settings)
        answer.guardrail_results.extend(f"INPUT: {f}" for f in validation.findings)
        if validation.blocked:
            answer.errors.append("Entrada rejeitada pelos guardrails de input.")
            metrics().guardrail_failures += 1
            return answer

        sanitized = validation.sanitized
        message_token = current_message.set(sanitized)
        session_token = current_session.set(session)
        try:
            if mode == "llm" and self.context.settings.llm_enabled:
                answer.intent = "LLM"
                answer.confidence = 0.0
                log_event(
                    "agent.run",
                    agent=self.spec.name,
                    actor=actor.user_id,
                    role=actor.role.value,
                    intent="LLM",
                    mode=mode,
                    prompt_version=self.spec.prompt_version,
                )
                return self._run_react(actor, sanitized, answer)
            intent, confidence = self.classify(sanitized)
            if intent == "UNKNOWN":
                guessed = self._guess_intent_from_entities(actor, sanitized)
                if guessed is not None:
                    intent, confidence = guessed
            if intent == "UNKNOWN":
                intent, confidence = self._classify_loose(sanitized, mode)
            answer.intent = intent
            answer.confidence = confidence
            log_event(
                "agent.run",
                agent=self.spec.name,
                actor=actor.user_id,
                role=actor.role.value,
                intent=intent,
                mode=mode,
                prompt_version=self.spec.prompt_version,
            )
            return self._run_deterministic(actor, sanitized, answer)
        finally:
            current_message.reset(message_token)
            current_session.reset(session_token)

    def _run_deterministic(self, actor: Actor, message: str, answer: AgentAnswer) -> AgentAnswer:
        handler = self.handler_for(answer.intent)
        if handler is None:
            answer.answer = self.fallback_answer(message)
            answer.required_tools = self.allowed_tools()
            return answer
        try:
            handler(actor, message, answer)
        except Exception as exc:  # noqa: BLE001 - fronteira do agente
            answer.errors.append(f"{type(exc).__name__}: {exc}")
            log_event("agent.error", agent=self.spec.name, intent=answer.intent, error=str(exc))
        return answer

    _REACT_MAX_STEPS = 4
    _REACT_GUARDED = {
        "confirm_staged_batch": re.compile(
            r"^\s*(sim|ok|okay|certo|confirmo|confirmado|confirma)\b",
            re.I,
        ),
        "cancel_staged_batch": re.compile(
            r"^\s*(n[aã]o|cancela|cancelar|desiste|recuso|recusar|rejeito)\b",
            re.I,
        ),
        "refresh_group_rankings": re.compile(
            r"\b(gere|gerar|gera|faz|fa[cç]a|rode|rodar)\b.*\b(match|ranking|sugest)",
            re.I,
        ),
    }
    _CODE_WORD = re.compile(r"\b[a-z]+(?:_[a-z0-9]+)+\b")
    _REACT_FINISH = {"", "finish", "final", "none", "responder", "answer", "done"}
    _REACT_WRITE_TOOLS = {
        "approve_assignment",
        "approve_backend_suggestion",
        "reject_backend_suggestion",
    }

    def _run_react(self, actor: Actor, message: str, answer: AgentAnswer) -> AgentAnswer:
        """Até 2 ciclos Pensamento–Ação–Observação. Só tools da allowlist e idempotentes."""
        catalog = self.tool_catalog()
        allowed = {item["name"] for item in catalog}
        trace: list[dict[str, Any]] = []
        observations: list[str] = []
        self._react_calls = []
        session = getattr(self, "_session", None)
        try:
            for step in range(1, self._react_limit() + 1):
                plan = self._react_plan(actor, message, catalog, observations, session)
                thought = str(plan.get("thought") or "").strip()
                action = str(plan.get("action") or "").strip()
                arguments = plan.get("arguments") if isinstance(plan.get("arguments"), dict) else {}
                final = str(plan.get("final_answer") or "").strip()
                trace.append({"step": step, "thought": thought, "action": action})
                rewritten = self._rewrite_group_followup(
                    message, action, arguments, session, observations, allowed
                )
                if rewritten:
                    action = rewritten["action"]
                    arguments = rewritten["arguments"]
                    trace[-1]["action"] = action
                    trace[-1]["steered"] = True
                if action.lower() in self._REACT_FINISH:
                    held = self._steer_tool(message, "finish")
                    if held:
                        observations.append(held)
                        continue
                    if final:
                        answer.answer = self._humanize(final)
                    break
                observation = self._react_act(actor, answer, action, arguments, allowed)
                observations.append(f"Ação {action}: {observation}")
            if not answer.answer and observations:
                prior, history = self._session_memory(session)
                phrased = self._phrase_with_llm(
                    actor,
                    message,
                    "\n".join(observations),
                    max_tokens=800,
                    prior=prior,
                    history=history,
                )
                answer.answer = self._humanize(phrased or observations[-1])
            elif answer.answer:
                answer.answer = self._humanize(answer.answer)
            if not answer.answer:
                answer.answer = self.fallback_answer(message)
            answer.intent = "REACT" if answer.used_tools else answer.intent
            answer.data["mode"] = "llm"
            answer.data["phrasing"] = "react"
            answer.data["react"] = trace
            self._attach_pending_ui(answer, session)
        except Exception as exc:  # noqa: BLE001 - ReAct nunca derruba o turno
            answer.errors.append(f"Ciclo ReAct falhou ({exc}); usei a resposta padrão.")
            log_event("agent.react_failed", agent=self.spec.name, error=str(exc))
            if not answer.answer:
                answer.answer = self.fallback_answer(message)
        self._stamp_group_focus(answer)
        return answer

    def _react_plan(
        self,
        actor: Actor,
        message: str,
        catalog: list[dict[str, Any]],
        observations: list[str],
        session: Any,
    ) -> dict[str, Any]:
        allowed_names = [
            item["name"] for item in catalog if item["name"] not in self._REACT_WRITE_TOOLS
        ]
        memory = ""
        prior, history = self._session_memory(session)
        follow = ""
        if session is not None:
            pending = getattr(session, "pending", None)
            pairs = getattr(pending, "pairs", None) or []
            staged = "; ".join(
                f"{pair.theme} → {pair.professor_name}" for pair in pairs[:8]
            )
            memory = (
                f"grupo_id={getattr(session, 'group_id', None) or 'n/a'}; "
                f"grupo={getattr(session, 'group_title', None) or 'n/a'}; "
                f"professor={getattr(session, 'professor_name', None) or 'n/a'}; "
                f"prévia={staged or 'nenhuma'}"
            )
            targets = getattr(session, "followup_targets_current_group", None)
            if getattr(session, "group_id", None) and targets and targets(message):
                follow = (
                    "A pergunta retoma o grupo desta sessão. "
                    f"Use group_id={session.group_id} "
                    f"(título: {getattr(session, 'group_title', None) or 'n/a'}). "
                    "Não peça o título, o tema nem o nome de um integrante de novo. "
                    "Para status, tema ou integrantes, chame get_group_profile com esse group_id.\n"
                )
        schema = {
            "type": "object",
            "properties": {
                "thought": {"type": "string"},
                "action": {"type": "string"},
                "arguments": {"type": "object"},
                "final_answer": {"type": "string"},
            },
            "required": ["thought", "action"],
        }
        prompt = (
            f"Pergunta: {message.strip()[:500]}\n"
            f"Papel: {actor.role.value}\n"
            f"Sessão: {memory or 'vazia'}\n"
            f"Conversa anterior:\n{prior or '(nenhuma)'}\n"
            f"{follow}"
            f"Tools permitidas neste turno: {', '.join(allowed_names)}\n"
            f"Observações até agora:\n{chr(10).join(observations)[:1600] or '(nenhuma)'}\n\n"
            "Decida o próximo passo. Se já puder responder, action=finish e preencha final_answer. "
            "Caso contrário, action=nome_exato_da_tool e arguments com os campos necessários. "
            "Se a conversa anterior ou a sessão já nomear um grupo e a pergunta o retomar, "
            "use esse group_id. Não peça o título de novo."
        )
        return self.context.llm.structured_output(
            prompt,
            schema=schema,
            system=self.spec.system_prompt,
            max_tokens=800,
            history=history,
        )

    def _react_act(
        self,
        actor: Actor,
        answer: AgentAnswer,
        action: str,
        arguments: dict[str, Any],
        allowed: set[str],
    ) -> str:
        if action not in allowed:
            return f"Tool '{action}' fora da allowlist. Escolha outra ou action=finish."
        steered = self._steer_tool(current_message.get(), action)
        if steered:
            return steered
        if action in self._REACT_WRITE_TOOLS:
            return "Esta tool altera estado. Peça confirmação explícita ao coordenador; não execute."
        gate = self._REACT_GUARDED.get(action)
        if gate is not None and not gate.match(current_message.get() or ""):
            return "Esta tool não vale neste turno. Responda com a prévia ou escolha outra consulta."
        spec = self.registry.get(action)
        if spec is not None and not spec.idempotent and action not in self._REACT_GUARDED:
            return "Esta tool não é idempotente. Não a use neste ciclo; responda ou escolha uma consulta."
        allowed_params = set((spec.signature().get("properties") or {}).keys()) if spec else set()
        kwargs = {key: value for key, value in arguments.items() if key in allowed_params}
        payload = self.call_tool(actor, answer, action, **kwargs)
        if payload is None:
            return answer.errors[-1] if answer.errors else "A tool falhou."
        calls = getattr(self, "_react_calls", None)
        if isinstance(calls, list):
            calls.append({"action": action, "arguments": dict(kwargs), "payload": payload})
        return self._clip_observation(payload)

    @classmethod
    def _humanize(cls, text: str) -> str:
        cleaned = cls._CODE_WORD.sub("", text or "")
        cleaned = re.sub(r"`+", "", cleaned)
        cleaned = re.sub(r"\bmodo\s*=\s*\w+", "", cleaned, flags=re.I)
        cleaned = re.sub(r"[ \t]{2,}", " ", cleaned)
        cleaned = re.sub(r" +([,.;:])", r"\1", cleaned)
        cleaned = re.sub(r"\n{3,}", "\n\n", cleaned)
        return cleaned.strip()

    def _react_limit(self) -> int:
        return self._REACT_MAX_STEPS

    def _steer_tool(self, message: str, action: str) -> str | None:
        return None

    _PROFILE_ASK = re.compile(
        r"\b(status|orientador(?:a)?|tema|integrantes|membros|proposta)\b",
        re.I,
    )
    _GROUP_TOOLS_WITH_ID = {
        "get_group_profile",
        "list_group_members",
        "get_active_project",
        "get_matching_results",
        "run_matching",
        "explain_match",
        "get_backend_suggestions",
        "list_group_projects",
    }

    def _rewrite_group_followup(
        self,
        message: str,
        action: str,
        arguments: dict[str, Any],
        session: Any,
        observations: list[str],
        allowed: set[str],
    ) -> dict[str, Any] | None:
        if observations or session is None or not getattr(session, "group_id", None):
            return None
        targets = getattr(session, "followup_targets_current_group", None)
        if targets is None or not targets(message):
            return None
        group_id = session.group_id
        args = dict(arguments or {})
        if action in self._GROUP_TOOLS_WITH_ID and not args.get("group_id"):
            args["group_id"] = group_id
            return {"action": action, "arguments": args}
        if not self._PROFILE_ASK.search(message or ""):
            return None
        if action == "get_group_profile" and args.get("group_id"):
            return None
        if "get_group_profile" not in allowed:
            return None
        if action == "get_group_profile":
            args["group_id"] = group_id
            return {"action": action, "arguments": args}
        if action.lower() in self._REACT_FINISH or action in {"list_groups", "find_student_placements"}:
            return {"action": "get_group_profile", "arguments": {"group_id": group_id}}
        return None

    @staticmethod
    def _session_memory(session: Any) -> tuple[str, list[dict[str, str]] | None]:
        if session is None:
            return "", None
        transcript = session.transcript() if hasattr(session, "transcript") else ""
        history = session.history_messages() if hasattr(session, "history_messages") else None
        if not history:
            history = None
        if len(transcript) > 2000:
            transcript = transcript[-2000:]
        return transcript, history

    def _stamp_group_focus(self, answer: AgentAnswer) -> None:
        focus = focus_group(getattr(self, "_react_calls", None) or [], answer.answer or "")
        if not focus or answer.data.get("group_id"):
            return
        answer.data["group_id"] = focus[0]
        if focus[1]:
            answer.data["group_title"] = focus[1]

    @staticmethod
    def _attach_pending_ui(answer: AgentAnswer, session: Any) -> None:
        pending = getattr(session, "pending", None) if session is not None else None
        pairs = getattr(pending, "pairs", None) or []
        if not pairs:
            return
        answer.data["pending"] = pending
        answer.data["ui"] = {
            "pendingConfirm": True,
            "actions": [
                {"id": "confirm", "label": "Aprovar seleção", "prompt": "confirmo", "kind": "confirm"},
                {"id": "cancel", "label": "Recusar seleção", "prompt": "recuso", "kind": "cancel"},
            ],
        }

    @staticmethod
    def _clip_observation(payload: Any, limit: int = 6000) -> str:
        try:
            text = json.dumps(payload, ensure_ascii=False, default=str)
        except TypeError:
            text = str(payload)
        if len(text) <= limit:
            return text
        return text[: limit - 1] + "…"

    _PHRASE_SYSTEM = (
        "Passo final do Thesium. As tools já responderam. Não chame tools. "
        "Português, direto, sem elogio de abertura. Pergunta pontual: até 8 linhas. "
        "Se pediram uma lista, inclua todos os itens dos fatos, sem cortar o último. "
        "Não invente nome, número, vaga, regra ou professor. Use só os fatos. "
        "Se o fato vier degradado, diga a engine e o motivo. "
        "Não repita a pergunta. Não mostre Pensamento, Ação ou Observação. "
        "Não cite função, endpoint, JSON, campo técnico nem modo=."
    )
    _SKIP_PHRASE_INTENTS = {
        "UNASSIGNED_GROUPS",
        "PENDING_SUGGESTIONS",
        "LIST_PROFESSORS",
        "LIST_GROUPS",
        "LIST_STUDENTS",
        "AVAILABLE_PROFESSORS",
        "THEME_LEADS",
        "SHOW_RANKING",
        "RUN_GROUP_MATCHING",
        "EXPLAIN_RANKING",
        "CRITERIA",
        "RULES",
        "STATISTICS",
        "AUDIT",
        "CATALOG",
        "NOTIFICATIONS",
        "BOTTLENECKS",
        "CONFIRM",
        "CANCEL",
    }

    @staticmethod
    def _skip_phrasing(answer: AgentAnswer) -> bool:
        """Listas longas já vêm formatadas; reescrever só atrasa e corta o último item."""
        if answer.intent in BaseAgent._SKIP_PHRASE_INTENTS:
            return True
        text = answer.answer or ""
        return text.count("\n- ") >= 4 or text.count("\n") >= 12

    def _phrase_with_llm(
        self,
        actor: Actor,
        message: str,
        facts: str,
        *,
        max_tokens: int | None = None,
        prior: str = "",
        history: list[dict[str, str]] | None = None,
    ) -> str | None:
        settings = self.context.settings
        clipped_question = message.strip()[:400]
        clipped_facts = facts.strip()[:5000]
        prior_block = f"Conversa anterior:\n{prior}\n\n" if prior else ""
        prompt = (
            f"{prior_block}"
            f"Pergunta: {clipped_question}\n"
            f"Papel: {actor.role.value}\n\n"
            f"Fatos obtidos pelas tools:\n{clipped_facts}\n\n"
            "Reescreva somente com esses fatos. Copie status, tema e nomes como estão no JSON."
        )
        output = self.context.llm.generate(
            prompt,
            system=f"{self.spec.system_prompt}\n\n{self._PHRASE_SYSTEM}",
            max_tokens=max_tokens or settings.llm_max_tokens,
            temperature=0.2,
            history=history,
        ).strip()
        if len(output) < 20 or self._looks_like_echo(message, output):
            return None
        # O provider determinístico devolve esse texto quando o prompt não tem CONTEXT.
        # Não pode apagar o fato que a tool já trouxe.
        if "não há informação suficiente no contexto" in output.lower():
            return None
        return output

    @staticmethod
    def _looks_like_echo(question: str, output: str) -> bool:
        def fold(text: str) -> str:
            return re.sub(r"[^a-zà-ú0-9]+", "", (text or "").lower())

        asked, said = fold(question), fold(output)
        if not asked or not said:
            return True
        if said == asked:
            return True
        if asked in said and len(said) <= len(asked) + 12:
            return True
        return said in asked and len(said) >= 20

    # --- utilitários para os handlers ---

    def call_tool(self, actor: Actor, answer: AgentAnswer, tool: str, /, **kwargs: Any) -> Any:
        response = self.registry.invoke(actor, tool, **kwargs)
        answer.used_tools.append(tool)
        if not response.ok:
            message = response.error.message if response.error else f"Falha em '{tool}'"
            code = response.error.code if response.error else "TOOL_ERROR"
            answer.errors.append(f"[{tool}] {code}: {message}")
            return None
        if response.evidence:
            answer.evidence.extend(response.evidence)
        return response.data

    def add_evidence(self, answer: AgentAnswer, evidence: list[Evidence]) -> None:
        answer.evidence.extend(evidence)

    @staticmethod
    def format_knowledge_answer(payload: dict[str, Any], preamble: str) -> str:
        """Formata resposta de RAG, sinalizando correspondência fraca (§51).

        Um trecho apenas acima do piso de relevância pode não responder à pergunta. Entregá-lo
        como resposta firme é o caminho mais curto para o usuário confiar numa informação
        errada, então a incerteza vai explícita no texto.
        """
        lines: list[str] = []
        if payload.get("confidence") == "low":
            lines.append(
                "Atenção: não encontrei um trecho que responda claramente à sua pergunta. "
                "O material abaixo é o mais próximo que existe na base, mas pode não ser o "
                "que você procura — confirme com a coordenação."
            )
            lines.append("")
        else:
            lines.append(preamble)
            lines.append("")
        lines.append(payload["context"])
        lines.append("")
        lines.append("Fontes: " + ", ".join(payload.get("sources", [])))
        return "\n".join(lines)

    def fallback_answer(self, message: str) -> str:
        """Resposta honesta quando a intenção não é reconhecida (§51)."""
        if self.spec.role in {Role.COORDINATOR, Role.ADMIN}:
            return (
                "Não identifiquei o pedido com segurança suficiente para agir. "
                "Posso, neste perfil: listar grupos e quem está sem orientador; "
                "mostrar ranking/sugestões persistidas; gerar match de um grupo pelo nome; "
                "listar os melhores leads para um tema (com restrições); "
                "listar professores e vagas; consultar o perfil de um professor pelo nome; "
                "simular alocação; consultar critérios, notificações, auditoria, períodos, "
                "áreas e tecnologias; e explicar como a aprovação funciona. "
                "Diga o nome do grupo ou do professor."
            )
        if self.spec.role is Role.PROFESSOR:
            return (
                "Não identifiquei o pedido. Posso mostrar seu perfil e vagas, grupos "
                "candidatos e as regras de orientação."
            )
        return (
            "Não identifiquei o pedido. Posso falar do status do seu grupo, das regras "
            "de TCC e de quais professores combinam com o projeto."
        )

    def format_recommendations(self, payload: dict[str, Any], limit: int = 3) -> str:
        """Texto determinístico a partir dos dados — não passa pelo LLM (§18.7).

        As dimensões citadas são as de maior CONTRIBUIÇÃO (score × peso), com rótulo em
        português, para não destacar uma dimensão de peso zero.
        """
        from ..matching.ranking import DIMENSION_LABELS, DIMENSION_TO_WEIGHT

        recommendations = (payload or {}).get("recommendations") or []
        if not recommendations:
            return "Nenhuma recomendação atende aos critérios mínimos no momento."

        weights = self.context.weights
        lines: list[str] = []
        for item in recommendations[:limit]:
            scores = item.get("scores", {})
            ranked = sorted(
                (
                    (dimension, scores.get(dimension, 0.0), weights.get(weight_key) * scores.get(dimension, 0.0))
                    for dimension, weight_key in DIMENSION_TO_WEIGHT.items()
                    if weights.get(weight_key) > 0
                ),
                key=lambda triple: triple[2],
                reverse=True,
            )
            detail = ", ".join(
                f"{DIMENSION_LABELS.get(dimension, dimension)} {value:.2f}"
                for dimension, value, contribution in ranked[:3]
                if contribution > 0
            )
            line = (
                f"{item.get('rank')}. {item.get('professor_name') or item.get('professor_id')} "
                f"— score {item.get('score', 0):.2f}"
            )
            if detail:
                line += f" ({detail})"
            if item.get("explanation"):
                line += f"\n   {item['explanation']}"
            lines.append(line)
        return "\n".join(lines)
