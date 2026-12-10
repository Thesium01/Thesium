"""Tests da ponte ToolRegistry → smolagents.

O ponto crítico é de segurança: no modo LLM é o modelo que escolhe as chamadas, então a
allowlist e a identidade precisam continuar sendo resolvidas pelo registry, não pelo LLM.
"""

from __future__ import annotations

import json

import pytest

from app.models.common import Actor, Role
from app.smol.tools import SMOLAGENTS_AVAILABLE, build_smol_inputs, build_smol_tools

pytestmark = pytest.mark.skipif(not SMOLAGENTS_AVAILABLE, reason="smolagents não instalado")


def test_conversao_de_schema_marca_opcionais(runtime):
    spec = runtime.registry.get("run_matching")
    inputs = build_smol_inputs(spec)

    assert inputs["group_id"]["type"] == "string"
    assert "nullable" not in inputs["group_id"]  # obrigatório

    assert inputs["top_n"]["type"] == "integer"
    assert inputs["top_n"]["nullable"] is True
    assert "default: 5" in inputs["top_n"]["description"]

    # `str | None` precisa virar "string", não "null".
    assert inputs["weights_profile"]["type"] == "string"


def test_todo_input_convertido_tem_descricao(runtime):
    for name in runtime.registry.names():
        inputs = build_smol_inputs(runtime.registry.get(name))
        for field_name, schema in inputs.items():
            assert schema.get("description"), f"{name}.{field_name} sem descrição"
            assert schema["type"] in {
                "string",
                "integer",
                "number",
                "boolean",
                "array",
                "object",
            }, f"{name}.{field_name}: tipo {schema['type']} não suportado"


def test_tools_refletem_a_allowlist_do_papel(runtime, student, coordinator):
    do_aluno = {t.name for t in build_smol_tools(runtime.registry, student)}
    do_coordenador = {t.name for t in build_smol_tools(runtime.registry, coordinator)}

    assert "run_matching" in do_aluno
    assert "simulate_matching" not in do_aluno
    assert "approve_assignment" not in do_aluno
    assert "simulate_matching" in do_coordenador
    assert len(do_coordenador) > len(do_aluno)


def test_parametro_only_restringe_ainda_mais(runtime, coordinator):
    tools = build_smol_tools(
        runtime.registry, coordinator, only=["run_matching", "get_course_capacity"]
    )
    assert {t.name for t in tools} == {"run_matching", "get_course_capacity"}


def test_ator_nao_e_parametro_da_tool(runtime, student):
    """Segurança: o LLM não pode trocar a identidade passando outro user_id.

    O `Actor` fica fechado na closure da tool; não existe campo para o modelo preencher.
    """
    for tool in build_smol_tools(runtime.registry, student):
        campos = set(tool.inputs)
        assert not campos & {"actor", "user_id", "role", "actor_id", "perfil"}, tool.name


def test_execucao_devolve_json_valido(runtime, student):
    tools = {t.name: t for t in build_smol_tools(runtime.registry, student)}
    payload = json.loads(tools["run_matching"].forward(group_id="G001", top_n=3))
    assert payload["ok"] is True
    assert payload["data"]["recommendations"]


def test_erro_devolve_json_com_dica_acionavel(runtime, student):
    """§30: falha de tool é dado para o agente, com orientação do que fazer."""
    tools = {t.name: t for t in build_smol_tools(runtime.registry, student)}
    payload = json.loads(tools["get_group_profile"].forward(group_id="G002"))
    assert payload["ok"] is False
    assert payload["code"] == "FORBIDDEN"
    assert payload["hint"]
    assert "outro perfil" in payload["hint"]


def test_parametro_invalido_devolve_erro_estruturado(runtime, student):
    tools = {t.name: t for t in build_smol_tools(runtime.registry, student)}
    payload = json.loads(tools["run_matching"].forward(group_id="G001", top_n=99))
    assert payload["ok"] is False
    assert payload["code"] == "INVALID_INPUT"
    assert payload["details"]["errors"][0]["field"] == "top_n"


def test_tool_de_rag_devolve_evidencia_com_fonte(runtime, student):
    tools = {t.name: t for t in build_smol_tools(runtime.registry, student)}
    payload = json.loads(
        tools["search_course_rules"].forward(query="limite de integrantes do grupo")
    )
    assert payload["ok"] is True
    assert payload["data"]["hit"] is True
    assert payload["data"]["sources"]


def test_nenhuma_tool_privilegiada_vaza_para_aluno(runtime, student):
    """Varredura completa: nenhuma tool de escrita ou gestão na caixa do aluno."""
    privilegiadas = {
        "simulate_matching",
        "run_global_allocation",
        "approve_assignment",
        "approve_backend_suggestion",
        "reject_backend_suggestion",
        "generate_backend_suggestions",
        "get_audit_log",
        "get_matching_config",
        "get_matching_statistics",
        "get_course_capacity",
        "list_unassigned_groups",
        "list_available_professors",
        "search_coordination_knowledge",
        "update_professor_preferences",
    }
    do_aluno = {t.name for t in build_smol_tools(runtime.registry, student)}
    assert not (do_aluno & privilegiadas)


def test_visualize_mostra_arvore_com_allowlist(runtime, student):
    from app.smol.agents import visualize

    arvore = visualize(runtime.student_agent, student)
    assert "student_agent" in arvore
    assert "run_matching" in arvore
    assert "simulate_matching" not in arvore


def test_build_smol_model_falha_claramente_sem_provider(runtime):
    """Em modo determinístico não há modelo; a mensagem precisa dizer o que configurar."""
    from app.smol.agents import build_smol_model

    if runtime.settings.llm_enabled:
        pytest.skip("provider de LLM configurado neste ambiente")
    with pytest.raises(RuntimeError) as exc:
        build_smol_model(runtime.settings)
    assert "AGENTLAB_LLM_PROVIDER" in str(exc.value)


def test_actor_de_papel_diferente_gera_caixa_diferente(runtime):
    aluno = Actor(user_id="u1", role=Role.STUDENT, student_id="A001", group_ids=("G001",))
    professor = Actor(user_id="u2", role=Role.PROFESSOR, professor_id="P003")
    assert {t.name for t in build_smol_tools(runtime.registry, aluno)} != {
        t.name for t in build_smol_tools(runtime.registry, professor)
    }
