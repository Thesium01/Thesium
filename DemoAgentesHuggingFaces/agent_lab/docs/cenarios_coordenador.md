# Cenários de teste do chat do coordenador

Compilação para avaliar se o agente da coordenação resolve as perguntas com as tools atuais, se o `system_prompt` cobre esses casos e se a resposta que chega no chat é utilizável.

Execução desta rodada: **2 de outubro de 2026**, fonte `mock`, `agent_mode=deterministic`, `prompt_version=3`. Nesse modo a resposta sai das intenções e dos handlers, não de um LLM. O `system_prompt` só entra no modo `llm` / ReAct. As falhas abaixo, portanto, estão nas regras de intenção, nas tools e no texto que o handler devolve. O prompt também não descreve aluno, ranking em lote nem troca de professor — se o modo `llm` cair em `UNKNOWN`, ele não é instruído a fazer isso.

Harness: `agent_lab/scripts/probe_cenarios_coordenador.py`

```bash
cd DemoAgentesHuggingFaces
./venv/bin/python agent_lab/scripts/probe_cenarios_coordenador.py
```

## O que o coordenador precisa conseguir

1. Consultar o que já está na base: tema, match, aluno e professor. O chat busca o dado e responde.
2. Ranquear os grupos que ainda não têm matching gerado e aprovar vários professores de uma vez, cada um num grupo diferente.
3. Antes de gravar uma seleção múltipla, mostrar tema e professor. O coordenador pode recusar, aprovar ou trocar o professor de um tema.
4. Pedir um aluno ou vários e receber o tema em que cada um está.

## Como ler o veredito

Satisfatório: a resposta nomeia o fato pedido, vem de tool (não de texto inventado) e não desvia para outro assunto.

Insatisfatório: intenção errada, tool que não cobre o pedido, ou texto que omite o fato, troca a pessoa ou devolve o menu genérico (“Não identifiquei o pedido…”).

## Passo 1 — Consulta de tema, match, aluno e professor

O coordenador pergunta em linguagem solta. O chat deve achar o registro e responder com o dado.

| ID | Mensagem | Esperado | Veredito |
| --- | --- | --- | --- |
| C01 | Qual é o tema do grupo G001? | Tema de previsão de demanda, via perfil do grupo | Insatisfatório |
| C02 | Qual o tema da plataforma de previsão de demanda para pequenos varejistas? | O mesmo tema, resolvendo o grupo pelo título | Insatisfatório |
| C03 | Me mostra o ranking atual do grupo de LGPD | Ranking salvo ou, se não houver, convite claro para gerar | Satisfatório |
| C04 | O grupo de acessibilidade já tem orientador? Quem é e qual o tema? | Ana Ribeiro e o tema de acessibilidade | Satisfatório |
| C05 | Me traga áreas, vagas e orientações da Prof. Ana Ribeiro | Perfil, 2 vagas, orientação atual | Satisfatório |
| C06 | Quais professores ainda têm vaga para orientar? | Lista com vagas livres | Satisfatório |
| C07 | Em qual tema a aluna Alice Moreira está incluída? | Alice no tema de previsão de demanda (G001) | Insatisfatório |
| C08 | Quais temas incluem Alice Moreira e Bernardo Tavares? | Os dois no mesmo tema | Insatisfatório |
| C09 | Liste os alunos e diga o tema de cada um | Nome e tema de cada aluno | Insatisfatório |
| C10 | Quem são os integrantes do grupo de LGPD e qual é o tema? | Elisa, Felipe e o tema de conformidade | Satisfatório |

### C01 — tema pelo id

- Intenção: `UNKNOWN`. Nenhuma tool.
- Resposta: menu “Não identifiquei o pedido…”.
- O handler de detalhe do grupo exige palavras como integrante, proposta ou status. “Qual é o tema” não entra.
- Issue: ver tabela final.

### C02 — tema pelo título

- Mesma falha do C01. O título do grupo está na frase e mesmo assim a intenção não dispara.
- Issue: ver tabela final.

### C03 — ranking de um grupo

- Intenção: `SHOW_RANKING`. Tools: `list_groups`, `get_backend_suggestions`.
- Resposta: não há ranking salvo para “Automação de conformidade LGPD…” e oferece gerar. O grupo foi resolvido pelo apelido LGPD.
- Ressalva: no mock, `get_backend_suggestions` devolve `CAPABILITY_MISSING`. O texto ao coordenador não vaza esse erro; o campo `errors` da API carrega a mensagem técnica.

### C04 — orientador e tema

- Intenção: `GROUP_DETAIL`. Tools: `list_groups`, `get_group_profile`, `list_group_members`, `get_active_project`, `list_professors`.
- Resposta: tema de acessibilidade, status Orientado, orientador Prof. Ana Ribeiro, membro Felipe Arruda.

### C05 — professor

- Intenção: `PROFESSOR_DETAIL`. Tools: `get_professor_profile`, `get_professor_availability`, `get_professor_current_orientations`.
- Resposta: áreas, 2 vagas livres, orientação do grupo de acessibilidade.

### C06 — vagas

- Intenção: `AVAILABLE_PROFESSORS`. Tool: `list_available_professors`.
- Resposta: Ana Ribeiro (2), Carla Menezes (3), Eduardo Lima (2).

### C07 — um aluno e o tema

- Intenção: `UNKNOWN`. Nenhuma tool.
- Não existe intenção de consulta de aluno pelo nome. `get_student_profile` existe, mas só é chamada com id, e nenhum handler liga o nome ao grupo.
- Issue: ver tabela final.

### C08 — dois alunos

- Intenção: `UNKNOWN`. O pedido de dois nomes cai no mesmo buraco do C07.
- Issue: ver tabela final.

### C09 — lista de alunos com tema

- Intenção: `LIST_STUDENTS`. Tool: `list_students`.
- Resposta: sete nomes e matrículas. Nenhum tema.
- `list_students` não devolve grupo nem tema. O handler ignora o pedido “diga o tema de cada um”.
- Issue: ver tabela final.

### C10 — integrantes e tema

- Intenção: `GROUP_DETAIL`.
- Resposta: tema de conformidade LGPD, Elisa Prado e Felipe Arruda, sem orientador, proposta enviada.

## Passo 2 — Ranquear quem não tem matching e aprovar vários professores

O coordenador pede o conjunto, não um par grupo–professor.

| ID | Mensagem | Esperado | Veredito |
| --- | --- | --- | --- |
| C11 | Quais grupos ainda não têm matching gerado? | Só grupos sem ranking persistido, com tema | Insatisfatório |
| C12 | Ranqueie todos os grupos que estão sem nenhum matching gerado | Um ranking por grupo, sem gravar alocação | Insatisfatório |
| C13 | Simule a alocação de todos os grupos sem orientador | Pares com nome do tema e do professor, nada gravado, e caminho para confirmar | Insatisfatório |
| C14 | Aprove o primeiro professor de cada grupo que ainda não tem orientador | Prévia dos pares e confirmação, sem gravar ainda | Insatisfatório |

### C11 — quem está sem matching

- Intenção: `LIST_GROUPS`, não `PENDING_SUGGESTIONS`.
- Resposta: os cinco grupos, inclusive o de acessibilidade, que já tem orientador. Não diz se existe ranking.
- A tool `list_pending_suggestions` separa “com ranking salvo” e “ainda sem ranking”, mas a frase não casa com essa intenção.
- Issue: ver tabela final.

### C12 — ranquear todos os sem matching

- Intenção: `THEME_LEADS` (a palavra “ranqueie” ganha de qualquer leitura de lote).
- Tools: `rank_theme_leads`, com o próprio pedido usado como tema.
- Resposta: “Nenhum lead encontrado para ‘Ranqueie todos grupos que estão sem nenhum matching gerado’.”
- Não há tool que gere ranking para cada grupo sem matching. `generate_backend_suggestions` é de um grupo só.
- Issue: ver tabela final.

### C13 — simulação em lote

- Intenção: `SIMULATE_ALLOCATION`. Tools: `list_unassigned_groups`, `simulate_matching`.
- A simulação roda e avisa que nada foi persistido (3 pares, G004 sem candidato).
- O texto cita `G001 → P001`, não o tema nem o nome do professor, e termina com “via approve_assignment”.
- Não abre confirmação para aprovar, recusar ou trocar um par.
- Issue: ver tabela final.

### C14 — aprovar o primeiro de cada grupo

- Intenção: `APPROVE_ASSIGNMENT`.
- Resposta: “Para aprovar preciso do par completo… Eu não escolho o par por você.”
- `PendingConfirm` guarda um único par. Não existe confirmação em lote.
- Issue: ver tabela final.

## Passo 3 — Seleção múltipla: mostrar, recusar, aprovar ou trocar

Conversa em mais de um turno. A primeira mensagem deve montar a prévia. As seguintes alteram ou decidem.

| ID | Turnos | Esperado | Veredito |
| --- | --- | --- | --- |
| C15 | 1. Selecione o melhor professor para cada grupo sem orientador e me mostre o tema com o professor antes de gravar. 2. recuso | Prévia tema → professor. “Recuso” descarta sem gravar | Insatisfatório |
| C16 | 1. Monte a seleção de um professor para cada tema sem orientador. 2. Troca o professor do tema de LGPD pelo segundo do ranking e mantém os outros. 3. confirmo | Prévia, troca só do tema de LGPD, grava o lote só no “confirmo” | Insatisfatório |

### C15 — prévia e recusa

- Turno 1: `UNASSIGNED_GROUPS`. Lista quatro títulos e status. Não escolhe professor e não mostra tema (a tool traz `theme`, o handler não imprime).
- Turno 2: “recuso” vira `UNKNOWN` e o menu genérico. `CANCEL` só reconhece não, cancela, cancelar e desiste.
- Nada fica pendente, então não há o que recusar.
- Issue: ver tabela final.

### C16 — trocar um professor e aprovar o resto

- Turno 1: de novo só a lista de grupos sem orientador.
- Turno 2: `UNKNOWN`. A troca não acha seleção anterior.
- Turno 3: `CONFIRM` responde “Não há nenhuma alocação aguardando confirmação nesta conversa.”
- Issue: ver tabela final.

## Passo 4 — Aluno ou alunos e o tema

| ID | Mensagem | Esperado | Veredito |
| --- | --- | --- | --- |
| C17 | Me fale da aluna Elisa Prado e em qual tema ela está | Elisa, grupo de LGPD, tema de conformidade | Insatisfatório |
| C18 | Quero informações sobre Camila Duarte e Diego Nunes e os temas em que estão | Os dois no tema de maturidade digital | Insatisfatório |
| C19 | Em qual tema está o aluno João Inexistente? | Dizer que o aluno não está na base | Insatisfatório |
| C20 | O Felipe Arruda está em quais temas? | LGPD e acessibilidade (ele está nos dois grupos) | Insatisfatório |

### C17 — homônimo de professor

- Intenção: `PROFESSOR_DETAIL`.
- O classificador vê o sobrenome Prado, resolve o Prof. Daniel Prado e responde a ficha dele (áreas de segurança, não aceita orientação).
- A frase diz “aluna”. A resposta fala de outra pessoa, com segurança. É o pior caso desta rodada.
- Issue: ver tabela final.

### C18 — dois alunos de um tema

- Intenção: `UNKNOWN`. Menu genérico. Camila e Diego não são procurados em `list_students` nem nos membros dos grupos.
- Issue: ver tabela final.

### C19 — aluno que não existe

- Intenção: `UNKNOWN`. O menu não diz que João Inexistente não foi encontrado.
- Issue: ver tabela final.

### C20 — aluno em mais de um tema

- Intenção: `UNKNOWN`. Felipe está em G003 e G005. A base tem o dado; o chat não consulta.
- Issue: ver tabela final.

## O que falta no prompt, nas tools e no texto

`SYSTEM_PROMPT` do coordenador pede grupos sem orientador, capacidade, gargalo, simulação, métrica e auditoria, e proíbe alocar sem confirmação. Não menciona consulta de aluno, tema do grupo como pergunta direta, ranking de todos os grupos sem matching, nem prévia com recusa ou troca de um par.

Tools que já bastam para parte da consulta:

- `get_group_profile`, `list_group_members`, `list_groups` — tema, membros e orientador, quando a intenção acerta (C04, C10).
- `get_professor_profile`, `get_professor_availability`, `get_professor_current_orientations`, `list_available_professors` (C05, C06).
- `get_backend_suggestions` no fluxo de um grupo (C03). No mock a capacidade não existe; o texto contorna.
- `simulate_matching` calcula o lote (C13), mas o texto não serve para o coordenador decidir.

Tools insuficientes ou não ligadas ao chat:

- `list_students` não traz grupo nem tema. `get_student_profile` exige id e não é chamada por nome.
- Não há busca “aluno → grupos/temas”, inclusive quando o aluno está em mais de um grupo.
- `list_pending_suggestions` distingue ranking salvo de ranking ausente e não é a intenção de “sem matching gerado”.
- Não há geração de ranking para todos os grupos sem matching numa tacada.
- `PendingConfirm` é um par só. Não há prévia de vários pares, recusa do lote, nem troca de um tema mantendo os outros.
- `list_unassigned_groups` já devolve `theme`, e o handler descarta esse campo.

Respostas ruins observadas, além do menu genérico:

- C12 usa a frase do coordenador como se fosse o tema.
- C13 mostra ids (`G001`, `P001`) e o nome interno `approve_assignment`.
- C17 responde o professor errado.
- C09 cumpre só a primeira metade da frase.

## Resultado e issues

Satisfatórios: C03, C04, C05, C06, C10.

Insatisfatórios: C01, C02, C07, C08, C09, C11, C12, C13, C14, C15, C16, C17, C18, C19, C20.

| Cenário | Issue |
| --- | --- |
| C01 | https://github.com/Kaykybelarmino/ProjetoGestaoTCC/issues/43 |
| C02 | https://github.com/Kaykybelarmino/ProjetoGestaoTCC/issues/44 |
| C07 | https://github.com/Kaykybelarmino/ProjetoGestaoTCC/issues/45 |
| C08 | https://github.com/Kaykybelarmino/ProjetoGestaoTCC/issues/46 |
| C09 | https://github.com/Kaykybelarmino/ProjetoGestaoTCC/issues/47 |
| C11 | https://github.com/Kaykybelarmino/ProjetoGestaoTCC/issues/48 |
| C12 | https://github.com/Kaykybelarmino/ProjetoGestaoTCC/issues/49 |
| C13 | https://github.com/Kaykybelarmino/ProjetoGestaoTCC/issues/50 |
| C14 | https://github.com/Kaykybelarmino/ProjetoGestaoTCC/issues/51 |
| C15 | https://github.com/Kaykybelarmino/ProjetoGestaoTCC/issues/52 |
| C16 | https://github.com/Kaykybelarmino/ProjetoGestaoTCC/issues/53 |
| C17 | https://github.com/Kaykybelarmino/ProjetoGestaoTCC/issues/54 |
| C18 | https://github.com/Kaykybelarmino/ProjetoGestaoTCC/issues/55 |
| C19 | https://github.com/Kaykybelarmino/ProjetoGestaoTCC/issues/56 |
| C20 | https://github.com/Kaykybelarmino/ProjetoGestaoTCC/issues/57 |

## Rodada com DeepSeek

Execução em 2 de outubro de 2026, `AGENTLAB_AGENT_MODE=llm`, `AGENTLAB_LLM_PROVIDER=deepseek`, modelo `deepseek-flash`. O engine de cada resposta foi `deepseek:deepseek-flash`, sem fallback. O default do código continua `deterministic`, para a suíte offline não chamar a API.

A regex ainda escolhe a intenção quando casa. O modelo só classifica o que sobrou e reescreve parte do texto. Lista e simulação pulam a redação.

Passaram nesta rodada: C01, C02, C03, C04, C05, C06, C10 e C19. C01 e C02 saíram do menu genérico porque o classificador solto caiu em detalhe de grupo. C19 achou que João Inexistente não está na base.

| Cenário | Issue desta rodada |
| --- | --- |
| C07 | https://github.com/Kaykybelarmino/ProjetoGestaoTCC/issues/62 |
| C08 | https://github.com/Kaykybelarmino/ProjetoGestaoTCC/issues/63 |
| C09 | https://github.com/Kaykybelarmino/ProjetoGestaoTCC/issues/64 |
| C11 | https://github.com/Kaykybelarmino/ProjetoGestaoTCC/issues/65 |
| C12 | https://github.com/Kaykybelarmino/ProjetoGestaoTCC/issues/66 |
| C13 | https://github.com/Kaykybelarmino/ProjetoGestaoTCC/issues/67 |
| C14 | https://github.com/Kaykybelarmino/ProjetoGestaoTCC/issues/68 |
| C15 | https://github.com/Kaykybelarmino/ProjetoGestaoTCC/issues/69 |
| C16 | https://github.com/Kaykybelarmino/ProjetoGestaoTCC/issues/70 |
| C17 | https://github.com/Kaykybelarmino/ProjetoGestaoTCC/issues/71 |
| C18 | https://github.com/Kaykybelarmino/ProjetoGestaoTCC/issues/72 |
| C20 | https://github.com/Kaykybelarmino/ProjetoGestaoTCC/issues/73 |

Segunda rodada, ainda em 2 de outubro de 2026, com o mesmo modelo. No modo `llm` o classificador e os handlers determinísticos não respondem: o DeepSeek escolhe a tool. As issues #62–#73 fecharam nessa rodada. A troca do tema de LGPD foi do primeiro para o segundo colocado (Ana Ribeiro para Carla Menezes) e o confirmo gravou os três pares.
