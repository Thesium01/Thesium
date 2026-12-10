# Pendências de Endpoints — Backend OrientAI para Tools dos Agentes

**Data do levantamento original:** 2026-09-15
**Backend:** `Thesium/OrientAI/src/OrientAI.API`
**Consumidor:** `DemoAgentesHuggingFaces/agent_lab/`

Cada lacuna abaixo é a que este documento já tratava como ausência: ou o cliente levanta `CapabilityMissing`, ou o contorno está comentado no `agent_lab`. O `ToolRegistry` transforma a exceção em `ToolResponse.failure(code="CAPABILITY_MISSING", required_endpoint=...)` (`agent_lab/app/tools/registry.py`, linhas 224–226). A pendência aparece em runtime.

São **12 lacunas de contrato** (5 bloqueantes, 4 importantes, 3 desejáveis). Propostas longas de schema JSON foram retiradas: o detalhe que ainda vale está no ponteiro de código. Nenhum endpoint novo foi acrescentado além dos que o texto anterior já pedia.

## Lacunas de contrato

| Id | Severidade | Lacuna | Código |
|---:|---|---|---|
| 1 | Bloqueante | Capacidade total não é campo próprio. `_map_professor` soma vagas restantes e carga. O contrato que o texto pedia é `GET /api/professores/{id}/capacidade`; o cliente da API já chama essa rota em `get_availability`, e o tool `get_professor_availability` usa o retorno. | `agent_lab/app/backends/orientai_api.py` 206–232 e 322–330; `agent_lab/app/tools/professors.py` 97–103 |
| 2 | Bloqueante | Orientações atuais do professor. O fallback de `base.py` baixa todos os grupos e filtra por `advisor_id`. O contrato pedido era `GET /api/professores/{id}/orientacoes`; o cliente da API já chama essa rota. | `agent_lab/app/backends/base.py` 113–115; `agent_lab/app/backends/orientai_api.py` 332–344 |
| 3 | Bloqueante | Professores com vaga. O default filtra em memória. O contrato pedido era `GET /api/professores?comVagas=true&cursoId=`. O cliente da API manda `comVagas`; `cursoId` não está no `Listar` do controller. | `agent_lab/app/backends/base.py` 105–111; `agent_lab/app/backends/orientai_api.py` 318–320; `agent_lab/app/tools/professors.py` 135–152; `Thesium/OrientAI/src/OrientAI.API/Controllers/ProfessoresController.cs` 28–35 |
| 4 | Bloqueante | Grupos sem orientador. O default filtra `advisor_id` vazio e o tool ainda comenta o filtro em memória. O contrato pedido era `GET /api/grupos?semOrientador=true&periodoId=` mais `cursoId`, página e os campos `qtdMembros`, `grupoCompleto` e `temPropostaEnviada`. O `Listar` do controller aceita `semOrientador` e `periodoId`; o cliente da API manda `semOrientador`. | `agent_lab/app/backends/base.py` 76–77; `agent_lab/app/tools/coordination.py` 78–82; `agent_lab/app/backends/orientai_api.py` 256–258; `Thesium/OrientAI/src/OrientAI.API/Controllers/GruposController.cs` 22–27 |
| 5 | Bloqueante | `approve_assignment` não grava um par decidido fora das sugestões do backend. `persist_assignment` gera sugestões, acha o professor e aprova; se o par não está lá, levanta `CapabilityMissing`. O contrato pedido era `POST /api/matches/grupos/{id}/alocar` (e, como complemento, lote `POST /api/matches/alocar-lote`). | `agent_lab/app/backends/orientai_api.py` 431–450 |
| 6 | Importante | `get_my_group` não tem `GET /api/alunos/me/grupo`. Usa `actor.group_ids` ou varre grupos em `get_group_for_student`. | `agent_lab/app/tools/students.py` 74–88; `agent_lab/app/backends/base.py` 69–74 |
| 7 | Importante | `update_student_profile` contra a API só envia matrícula, curso e turma. Interesses, tecnologias e preferência técnico/negócio não têm campo em `PUT /api/alunos/me/perfil`. | `agent_lab/app/backends/orientai_api.py` 483–493; `Thesium/OrientAI/src/OrientAI.API/Controllers/AlunosController.cs` 15 |
| 8 | Importante | `update_professor_preferences` serializa metodologia, tipo de projeto e orientação técnica/negócio dentro de `palavrasChave`. `PUT /api/professores/me/perfil` não tem esses campos. | `agent_lab/app/backends/orientai_api.py` 455–481 |
| 9 | Importante | `search_course_rules` / hard constraints não leem `GET /api/cursos/{id}/regras` (essa rota não está no controller de cursos). `get_course_policy` tenta `GET /api/admin/config/matching.policy` e, se falhar, usa o YAML local. | `agent_lab/app/backends/orientai_api.py` 374–382; `agent_lab/app/tools/knowledge.py` 189; `Thesium/OrientAI/src/OrientAI.API/Controllers/ErpControllers.cs` (`CursosController`) |
| 10 | Desejável | `request_match_refinement` só grava auditoria local. O contrato pedido era `POST /api/matches/grupos/{id}/refinar`. O `MatchesController` não declara essa rota. | `agent_lab/app/tools/matching.py` 579–598 |
| 11 | Desejável | `get_audit_log` lê `GET /api/admin/auditoria` paginado, sem filtro por entidade, ator, ação ou período. | `agent_lab/app/tools/coordination.py` 262–278; `Thesium/OrientAI/src/OrientAI.API/Controllers/ErpControllers.cs` 237–239 |
| 12 | Desejável | `POST /api/auth/login` devolve `AuthResponseDto` sem `alunoId`, `professorId` nem grupos. `build_actor_from_orientai` precisa de `extra` ou de `/alunos/me` e `/professores/me`. | `agent_lab/app/runtime.py` 164–177; `Thesium/OrientAI/src/OrientAI.Application/Auth/Commands/Registrar/RegistrarCommand.cs` 19–25 |

## Lacunas de modelo (sem endpoint novo)

O texto anterior tratava estes pontos como ausência. Não são rotas.

| Id | Severidade no texto | Lacuna | Código |
|---|---|---|---|
| M1 | Bloqueia a restrição de agenda | Horário estruturado (`available_slots`) existe no modelo do `agent_lab` e não tem tabela no backend, então o conflito de agenda não dispara com dado real. | `agent_lab/app/models/professor.py` 31–66; `agent_lab/app/matching/eligibility.py` 140 |
| M2 | Perda de dado | `PalavrasChave` é string única; o cliente faz split/join e quebra em vírgula. | `agent_lab/app/backends/orientai_api.py` 214 e 469 |
| M3 | Divergência de escala | O backend persiste score em 0–100; a spec dos agentes usa 0–1. A conversão está na fronteira do cliente. | `agent_lab/app/backends/orientai_api.py` 404–408 |
| M4 | Duas fontes de pesos | Pesos compilados no `MatchScoreCalculator` e pesos da spec convivem; o cliente prefere config remota e cai no YAML. | `agent_lab/app/tools/coordination.py` 280–301 |
| M5 | Produto | `POST /api/matches/grupos/{id}/gerar` é de coordenador. Junto com a lacuna 10, o aluno não dispara nem pede refino do match no backend. | `agent_lab/app/backends/orientai_api.py` 411–414 |

## Como ler uma falha

Uma resposta com `error.code == "CAPABILITY_MISSING"` e `required_endpoint` é a lacuna correspondente. Não há, neste arquivo, proposta de body JSON: o contrato que falta está na coluna lacuna e o contorno está no ponteiro.
