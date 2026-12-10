"""Cenários M75–M77 em docs/cenarios_memoria_sessao.md."""

from __future__ import annotations

import json

from app.chat.contract import ChatTurnRequest
from app.chat.service import ChatService
from app.chat.session import ChatSession, focus_group
from app.config import Settings
from app.services.llm import DeepSeekProvider, OllamaProvider, compose_chat_messages

PIPELINE = "Pipeline de dados observável para telemetria de aplicações"
TURN_1 = "Qual grupo tem o pipeline de telemetria de aplicações?"
STATUS = "Me dê o status desse grupo"


def _enable_llm(monkeypatch, runtime) -> None:
    monkeypatch.setattr(runtime.settings, "agent_mode", "llm")
    monkeypatch.setattr(runtime.settings, "llm_provider", "ollama")
    monkeypatch.setattr(runtime.context.settings, "agent_mode", "llm")
    monkeypatch.setattr(runtime.context.settings, "llm_provider", "ollama")
    monkeypatch.setattr(runtime.context.llm, "generate", lambda *args, **kwargs: "status")


def _planner(captured: list[dict]):
    def planner(prompt, **kwargs):
        captured.append({"prompt": prompt, "history": kwargs.get("history")})
        if STATUS in prompt and "Ação get_group_profile" not in prompt:
            return {
                "thought": "a sessão não trouxe o grupo",
                "action": "finish",
                "arguments": {},
                "final_answer": (
                    "Não tenho o grupo nesta sessão. Me passe o título ou o tema do grupo."
                ),
            }
        if "Ação get_group_profile" in prompt:
            assert "AguardandoOrientador" in prompt
            return {
                "thought": "a tool trouxe o status",
                "action": "finish",
                "arguments": {},
                "final_answer": (
                    f"O grupo {PIPELINE} está com status AguardandoOrientador, sem orientador."
                ),
            }
        if "Ação list_groups" in prompt:
            return {
                "thought": "um grupo só foi nomeado",
                "action": "finish",
                "arguments": {},
                "final_answer": (
                    f'O grupo "{PIPELINE}" tem tema '
                    '"Engenharia de dados e observabilidade em sistemas distribuídos" '
                    "e um integrante: Gabriela Lins."
                ),
            }
        if "e o orientador?" in prompt and "Ação get_group_profile" not in prompt:
            return {
                "thought": "recusar",
                "action": "finish",
                "arguments": {},
                "final_answer": "Me passe o título do grupo.",
            }
        return {
            "thought": "preciso da lista",
            "action": "list_groups",
            "arguments": {},
            "final_answer": "",
        }

    return planner


def test_m75_m76_m77_status_desse_grupo(runtime, coordinator, monkeypatch):
    _enable_llm(monkeypatch, runtime)
    captured: list[dict] = []
    monkeypatch.setattr(runtime.context.llm, "structured_output", _planner(captured))
    svc = ChatService(runtime)
    session_id = "sess_mem_pipeline"

    first = svc.turn(
        coordinator,
        ChatTurnRequest(message=TURN_1, sessionId=session_id, mode="llm"),
    )
    session = svc.sessions.get(session_id)
    assert first.intent == "REACT"
    assert "list_groups" in first.used_tools
    assert PIPELINE in first.answer
    assert session.group_id == "G004"
    assert session.group_title == PIPELINE
    assert any(turn.role == "assistant" and PIPELINE in turn.content for turn in session.turns)

    second = svc.turn(
        coordinator,
        ChatTurnRequest(message=STATUS, sessionId=session_id, mode="llm"),
    )
    follow = next(item for item in captured if STATUS in item["prompt"] and "Ação get_group_profile" not in item["prompt"])
    assert PIPELINE in follow["prompt"]
    assert "grupo_id=G004" in follow["prompt"]
    assert "grupo=n/a" not in follow["prompt"]
    history = follow["history"] or []
    assert any(item["role"] == "assistant" and PIPELINE in item["content"] for item in history)
    assert "get_group_profile" in second.used_tools
    assert "AguardandoOrientador" in second.answer
    lowered = second.answer.lower()
    assert "passe o título" not in lowered
    assert "não tenho o grupo" not in lowered


def test_m76_lista_ambigua_nao_fixa_grupo(runtime, coordinator, monkeypatch):
    _enable_llm(monkeypatch, runtime)

    def planner(prompt, **kwargs):
        if "Ação list_groups" in prompt:
            return {
                "thought": "vários",
                "action": "finish",
                "arguments": {},
                "final_answer": "Há vários grupos em análise, incluindo previsão de demanda e LGPD.",
            }
        return {"thought": "listar", "action": "list_groups", "arguments": {}, "final_answer": ""}

    monkeypatch.setattr(runtime.context.llm, "structured_output", planner)
    svc = ChatService(runtime)
    out = svc.turn(
        coordinator,
        ChatTurnRequest(
            message="Quais grupos de TCC estão em análise?",
            sessionId="sess_mem_ambiguous",
            mode="llm",
        ),
    )
    session = svc.sessions.get("sess_mem_ambiguous")
    assert "list_groups" in out.used_tools
    assert session.group_id is None
    assert session.group_title is None


def test_m76_perfil_grava_o_id_sem_repetir_o_titulo():
    focus = focus_group(
        [
            {
                "action": "get_group_profile",
                "arguments": {"group_id": "G004"},
                "payload": {
                    "group_id": "G004",
                    "title": PIPELINE,
                    "status": "AguardandoOrientador",
                },
            }
        ],
        "Consultei o perfil.",
    )
    assert focus == ("G004", PIPELINE)


def test_m76_duas_mencoes_nao_escolhem_grupo():
    groups = [
        {
            "group_id": "G001",
            "title": "Plataforma de previsão de demanda para pequenos varejistas",
            "theme": "Aprendizado de máquina aplicado à previsão de demanda no varejo",
        },
        {
            "group_id": "G003",
            "title": "Automação de conformidade LGPD em ambientes de nuvem",
            "theme": "Segurança da informação e conformidade automatizada",
        },
    ]
    answer = (
        f"Encontrei {groups[0]['title']} e também {groups[1]['title']}."
    )
    assert focus_group(
        [{"action": "list_groups", "arguments": {}, "payload": groups}],
        answer,
    ) is None


def test_m77_followup_curto_usa_o_grupo_da_sessao(runtime, coordinator, monkeypatch):
    _enable_llm(monkeypatch, runtime)
    monkeypatch.setattr(runtime.context.llm, "structured_output", _planner([]))
    svc = ChatService(runtime)
    session = svc.sessions.get("sess_mem_orientador")
    session.group_id = "G004"
    session.group_title = PIPELINE
    out = svc.turn(
        coordinator,
        ChatTurnRequest(message="e o orientador?", sessionId=session.session_id, mode="llm"),
    )
    assert "get_group_profile" in out.used_tools
    assert "passe o título" not in out.answer.lower()
    assert session.group_id == "G004"


def test_m77_frases_de_retomada():
    session = ChatSession(session_id="s", group_id="G004", group_title=PIPELINE)
    assert session.followup_targets_current_group(STATUS)
    assert session.followup_targets_current_group("e o orientador?")
    assert session.followup_targets_current_group("qual o tema?")
    assert not session.followup_targets_current_group("Quais grupos estão sem orientador?")
    empty = ChatSession(session_id="vazio")
    assert not empty.followup_targets_current_group(STATUS)


def test_m75_deepseek_coloca_historico_antes_da_frase_nova(monkeypatch):
    captured: dict = {}

    def fake_urlopen(request, timeout=0):  # noqa: ANN001
        captured["body"] = json.loads(request.data.decode("utf-8"))
        return _Body({"choices": [{"message": {"content": "ok"}}]})

    monkeypatch.setattr("urllib.request.urlopen", fake_urlopen)
    provider = DeepSeekProvider(Settings(deepseek_api_key="sk-test", deepseek_model="deepseek-flash"))
    text = provider.generate(
        "Me dê o status desse grupo",
        system="seja breve",
        history=[
            {"role": "user", "content": TURN_1},
            {"role": "assistant", "content": f"O grupo {PIPELINE} tem um integrante."},
        ],
    )
    assert text == "ok"
    roles = [item["role"] for item in captured["body"]["messages"]]
    assert roles == ["system", "user", "assistant", "user"]
    assert PIPELINE in captured["body"]["messages"][2]["content"]
    assert captured["body"]["messages"][-1]["content"] == "Me dê o status desse grupo"


def test_m75_ollama_com_historico_usa_chat(monkeypatch):
    captured: dict = {}

    def fake_post(path, payload):
        captured["path"] = path
        captured["payload"] = payload
        if path == "/api/chat":
            return {"message": {"content": "ok"}}
        return {"response": "legado"}

    provider = OllamaProvider(Settings())
    monkeypatch.setattr(provider, "_post", fake_post)
    assert provider.generate("ping") == "legado"
    assert captured["path"] == "/api/generate"

    assert provider.generate(
        STATUS,
        system="seja breve",
        history=[
            {"role": "user", "content": TURN_1},
            {"role": "assistant", "content": PIPELINE},
        ],
    ) == "ok"
    assert captured["path"] == "/api/chat"
    messages = captured["payload"]["messages"]
    assert [item["role"] for item in messages] == ["system", "user", "assistant", "user"]
    assert messages[-1]["content"] == STATUS
    assert PIPELINE in messages[2]["content"]


def test_compose_sem_historico_continua_system_e_user():
    assert compose_chat_messages("agora", system="papel") == [
        {"role": "system", "content": "papel"},
        {"role": "user", "content": "agora"},
    ]


class _Body:
    def __init__(self, payload: dict) -> None:
        self._raw = json.dumps(payload).encode("utf-8")

    def read(self) -> bytes:
        return self._raw

    def __enter__(self) -> "_Body":
        return self

    def __exit__(self, *args: object) -> bool:
        return False
