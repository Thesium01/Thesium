"""Agentes smolagents. Unidade 2.1 do Agents Course + cookbook `agents`/`agent_rag`.

Usamos `ToolCallingAgent` (tool-call em JSON) e não `CodeAgent` para os agentes de papel:
as ações aqui são chamadas de tools tipadas contra dados institucionais, não geração de
código. O interpretador Python do `CodeAgent` seria superfície de ataque sem ganho.

O `CodeAgent` aparece só no agente gerenciador de análise agregada, onde há benefício real
em compor resultados de várias chamadas (padrão do multi-agent da unidade 2.1).

Multi-agente (unidade 2.1): o ganho principal é **separação de memórias**. O gerenciador
não vê o histórico completo dos agentes gerenciados, o que reduz tokens por passo.
"""

from __future__ import annotations

from typing import TYPE_CHECKING, Any

from ..models.common import Actor, Role
from ..models.match import AgentAnswer
from ..observability.logging import estimate_tokens, log_event, metrics
from ..tools.registry import ToolRegistry
from .tools import SMOLAGENTS_AVAILABLE, build_smol_tools

if TYPE_CHECKING:
    from ..agents.base import BaseAgent


def build_smol_model(settings: Any = None) -> Any:
    """Constrói o modelo do smolagents conforme o provider configurado.

    Ordem de preferência: Ollama via LiteLLM (POC local, §19) → HF Inference API →
    Bedrock via LiteLLM (§35). Se nada estiver disponível, levanta para o chamador
    degradar ao modo determinístico.
    """
    from ..config import get_settings

    settings = settings or get_settings()
    provider = settings.llm_provider.lower()

    if provider == "ollama":
        from smolagents import LiteLLMModel

        return LiteLLMModel(
            model_id=f"ollama_chat/{settings.ollama_model}",
            api_base=settings.ollama_base_url,
            temperature=0.1,
        )
    if provider in {"huggingface", "hf"}:
        from smolagents import InferenceClientModel

        return InferenceClientModel(model_id=settings.hf_model, token=settings.hf_token)
    if provider == "bedrock":
        from smolagents import LiteLLMModel

        return LiteLLMModel(
            model_id=f"bedrock/{settings.bedrock_model}",
            temperature=0.1,
        )
    if provider == "deepseek":
        from smolagents import LiteLLMModel

        return LiteLLMModel(
            model_id=f"deepseek/{settings.deepseek_model}",
            api_key=settings.deepseek_api_key,
            temperature=0.1,
        )
    raise RuntimeError(
        f"Provider '{provider}' não fornece modelo para smolagents. "
        "Use AGENTLAB_LLM_PROVIDER=deepseek|ollama|huggingface|bedrock ou rode em modo determinístico."
    )


def build_role_agent(
    agent: "BaseAgent",
    actor: Actor,
    registry: ToolRegistry,
    *,
    model: Any = None,
    max_steps: int = 8,
) -> Any:
    """Cria o `ToolCallingAgent` de um agente de papel, com a allowlist do papel."""
    if not SMOLAGENTS_AVAILABLE:
        raise ImportError("smolagents não está instalado")
    from smolagents import ToolCallingAgent

    tools = build_smol_tools(registry, actor)
    smol_agent = ToolCallingAgent(
        tools=tools,
        model=model or build_smol_model(agent.context.settings),
        name=agent.spec.name,
        description=agent.spec.description,
        max_steps=max_steps,
        verbosity_level=0,
        # Passos de planejamento ajudam em tarefas multi-tool (unidade 2.1).
        planning_interval=4,
    )
    _inject_system_prompt(smol_agent, agent.spec.system_prompt)
    log_event(
        "smol.agent_built",
        agent=agent.spec.name,
        role=actor.role.value,
        tools=[t.name for t in tools],
        model=getattr(smol_agent.model, "model_id", "unknown"),
    )
    return smol_agent


def _inject_system_prompt(smol_agent: Any, system_prompt: str) -> None:
    """Acrescenta a policy do agente ao template do smolagents, sem substituí-lo.

    O template do framework carrega as instruções de formato de tool-call; substituí-lo
    quebraria o parser. Anexamos nossa policy (§31: separar system policy do resto).
    """
    try:
        templates = smol_agent.prompt_templates
        current = templates.get("system_prompt", "")
        templates["system_prompt"] = f"{current}\n\n### POLÍTICA DO AGENTE\n{system_prompt}"
    except Exception as exc:  # noqa: BLE001 - versões do smolagents variam
        log_event("smol.prompt_injection_failed", error=str(exc))


def build_manager_agent(
    agent: "BaseAgent",
    actor: Actor,
    registry: ToolRegistry,
    managed: list[Any],
    *,
    model: Any = None,
) -> Any:
    """Gerenciador que delega a agentes gerenciados (multi-agente da unidade 2.1).

    Usado no fluxo do coordenador, onde a pergunta pode exigir tanto visão agregada quanto
    consulta específica de um grupo/professor.
    """
    if not SMOLAGENTS_AVAILABLE:
        raise ImportError("smolagents não está instalado")
    from smolagents import CodeAgent

    manager = CodeAgent(
        tools=build_smol_tools(registry, actor),
        model=model or build_smol_model(agent.context.settings),
        managed_agents=managed,
        name=f"{agent.spec.name}_manager",
        description=agent.spec.description,
        # Sem imports extras: o gerenciador agrega JSON, não processa dados científicos.
        additional_authorized_imports=["json", "statistics"],
        planning_interval=5,
        max_steps=12,
        verbosity_level=0,
    )
    _inject_system_prompt(manager, agent.spec.system_prompt)
    return manager


def run_smol_agent(agent: "BaseAgent", actor: Actor, message: str, answer: AgentAnswer) -> AgentAnswer:
    """Executa o agente em modo LLM e preenche o `AgentAnswer`.

    Falha aqui é propagada para `BaseAgent._run_llm`, que degrada ao modo determinístico
    (§30: LLM pode falhar; nunca derrubar a requisição).
    """
    smol_agent = build_role_agent(agent, actor, agent.registry)
    session = getattr(agent, "_session", None)
    prior = ""
    session_group = ""
    if session is not None and hasattr(session, "transcript"):
        transcript = session.transcript()
        if transcript:
            prior = (
                "Conversa anterior (se a pessoa retomar um grupo já citado, use esse grupo "
                f"e não peça o título de novo):\n{transcript}\n\n"
            )
    if session is not None and getattr(session, "group_id", None):
        session_group = (
            f"- grupo_da_sessao: {session.group_id} "
            f"({getattr(session, 'group_title', None) or 'n/a'})\n"
        )

    task = (
        f"{prior}{message}\n\n"
        "---\n"
        "Contexto de identidade (não peça ao usuário, já está resolvido):\n"
        f"- papel: {actor.role.value}\n"
        f"- aluno_id: {actor.student_id or 'n/a'}\n"
        f"- professor_id: {actor.professor_id or 'n/a'}\n"
        f"- grupo_id: {actor.group_ids[0] if actor.group_ids else 'n/a'}\n"
        f"{session_group}"
        "Use as tools para obter qualquer fato. Se uma tool retornar ok=false, leia `hint` "
        "antes de tentar de novo, e nunca invente o dado que faltou."
    )

    metrics().token_input += estimate_tokens(task)
    output = smol_agent.run(task)
    metrics().llm_calls += 1
    metrics().token_output += estimate_tokens(str(output))

    answer.answer = str(output)
    answer.used_tools = _extract_used_tools(smol_agent)
    answer.required_tools = [tool.name for tool in smol_agent.tools.values()] if isinstance(
        smol_agent.tools, dict
    ) else [tool.name for tool in smol_agent.tools]
    answer.data["mode"] = "llm"
    answer.data["model"] = getattr(smol_agent.model, "model_id", "unknown")
    answer.data["steps"] = len(getattr(smol_agent.memory, "steps", []) or [])

    log_event(
        "smol.agent_run",
        agent=agent.spec.name,
        steps=answer.data["steps"],
        used_tools=answer.used_tools,
    )
    return answer


def _extract_used_tools(smol_agent: Any) -> list[str]:
    """Lê a memória do agente para saber quais tools foram efetivamente chamadas (§27)."""
    used: list[str] = []
    steps = getattr(getattr(smol_agent, "memory", None), "steps", None) or []
    for step in steps:
        for call in getattr(step, "tool_calls", None) or []:
            name = getattr(call, "name", None)
            if name:
                used.append(name)
    return used


def visualize(agent: "BaseAgent", actor: Actor) -> str:
    """Equivalente ao `agent.visualize()` do smolagents, mas sem exigir LLM configurado.

    Mostra a árvore agente → tools com a allowlist efetiva do papel.
    """
    specs = agent.registry.for_role(actor.role)
    lines = [
        f"{agent.spec.name} | role={agent.spec.role.value} | prompt_v{agent.spec.prompt_version}",
        f"├── modo: {agent.context.settings.agent_mode} "
        f"| llm: {agent.context.llm.name}",
        f"├── proibições: {', '.join(agent.spec.forbidden) or 'nenhuma declarada'}",
        f"└── tools ({len(specs)}):",
    ]
    for index, spec in enumerate(specs):
        connector = "    └──" if index == len(specs) - 1 else "    ├──"
        parameters = ", ".join(spec.signature().get("properties", {}).keys()) or "—"
        lines.append(f"{connector} {spec.name}({parameters})  [{spec.action}]")
    return "\n".join(lines)


def role_of(agent: "BaseAgent") -> Role:
    return agent.spec.role
