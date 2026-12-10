# Cenários de memória da sessão de chat

O diálogo que motivou estas issues: o assistente descreve um grupo e, na frase seguinte, “Me dê o status desse grupo” volta pedindo o título. O `sessionId` já ia e voltava; o harness não carregava a conversa nem o grupo que a tool tinha acabado de devolver.

Fonte destes cenários: mock do `agent_lab`, grupo **G004** “Pipeline de dados observável para telemetria de aplicações” (tema de engenharia de dados, status `AguardandoOrientador`, integrante Gabriela Lins). O formato repete o caso real: uma resposta nomeia um grupo e a próxima fala o retoma.

Harness: `agent_lab/tests/test_session_memory.py`

```bash
cd DemoAgentesHuggingFaces/agent_lab
../venv/bin/python -m pytest tests/test_session_memory.py -q
```

Issues: [#75](https://github.com/Kaykybelarmino/ProjetoGestaoTCC/issues/75), [#76](https://github.com/Kaykybelarmino/ProjetoGestaoTCC/issues/76), [#77](https://github.com/Kaykybelarmino/ProjetoGestaoTCC/issues/77).

## Como ler o veredito

Satisfatório: o turno seguinte enxerga a resposta anterior, o slot do grupo está preenchido e “desse grupo” consulta esse grupo sem pedir o título de novo.

Insatisfatório: o prompt do turno 2 só tem a frase nova, `grupo=n/a`, ou a resposta pede título, tema ou integrante outra vez.

## M75 — o harness deixa de tratar o turno como chamada isolada

Issue [#75](https://github.com/Kaykybelarmino/ProjetoGestaoTCC/issues/75).

| ID | Passos | Esperado |
| --- | --- | --- |
| M75a | Turno 1 descreve o grupo G004. Turno 2: “Me dê o status desse grupo”, mesmo `sessionId`. | O prompt do planner e o `history` da chamada trazem a resposta anterior, com o título do pipeline. |
| M75b | Provider recebe `history` com um par usuário/assistente e gera a mensagem nova. | A lista enviada ao modelo é system (se houver), depois esse par, depois o user atual. Não é só system + a frase nova. |

## M76 — o caminho ReAct grava o grupo citado

Issue [#76](https://github.com/Kaykybelarmino/ProjetoGestaoTCC/issues/76).

| ID | Passos | Esperado |
| --- | --- | --- |
| M76a | Modo `llm`. A tool `list_groups` devolve vários grupos e a resposta final nomeia só o pipeline de telemetria. | `ChatSession.group_id` é `G004` e `group_title` é o título desse grupo. A linha `Sessão:` do turno seguinte não fica `grupo=n/a`. |
| M76b | `list_groups` devolve mais de um grupo e a resposta não identifica um só. | O slot de grupo permanece vazio. Lista ambígua não fixa um grupo errado. |
| M76c | A tool é chamada com `group_id` (perfil do grupo). | O slot usa esse id, mesmo que o texto final não repita o título inteiro. |

## M77 — “desse grupo” reaproveita o turno anterior

Issue [#77](https://github.com/Kaykybelarmino/ProjetoGestaoTCC/issues/77).

| ID | Mensagem do turno 2 | Esperado |
| --- | --- | --- |
| M77a | Me dê o status desse grupo | `get_group_profile` com `G004`. A resposta traz o status e não pede o título, o tema nem o integrante. Vale mesmo se o plano do modelo for recusar por falta de sessão. |
| M77b | e o orientador? | Mesmo grupo da sessão, sem pedir o nome de novo. Follow-up curto, sem “desse grupo” na frase. |
