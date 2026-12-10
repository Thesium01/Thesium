# Implementação dos Agentes de Matching Aluno ↔ Orientador

**Data:** 2026-09-15
**Código:** `DemoAgentesHuggingFaces/agent_lab/`
**Especificação de origem:** `arquitetura_agentes_matching_tcc.md` (60 seções)
**Produto integrado:** `Thesium/OrientAI` (.NET 8 + Angular)

> Referências ao longo do documento no formato **§N** apontam para a seção correspondente
> da especificação técnica.

---

## 1. O que foi construído

Uma plataforma agêntica completa de decisão assistida para alocação de orientadores de TCC:
**5 agentes**, **47 tools** com RBAC, **RAG com 4 bases isoladas**, **motor de matching de 8
fases**, **alocação global otimizada**, **6 camadas de guardrails**, **orquestrador com
estado** e **179 testes**.

Roda inteiramente offline por padrão. Aponta para o backend real do OrientAI trocando uma
variável de ambiente.

### Estado de verificação

| Item | Resultado |
|---|---|
| Testes | 179 passando (`pytest agent_lab/tests -q`) |
| Demo ponta a ponta | 11 seções, sem erro (`run_demo.py`) |
| Tools registradas | 47, todas com descrição, schema Pydantic e ação RBAC |
| Bases de conhecimento | 4 domínios, 38 chunks, isolamento verificado por teste |
| Dataset de avaliação | P@3 = 1.0 · MRR = 1.0 · compliance de restrição = 1.0 · bloqueio = 1.0 |
| Chamadas de LLM no caminho default | 0 |

---

## 2. A decisão de arquitetura mais importante

A especificação é explícita em §59: `DETERMINISTIC FIRST → SEMANTIC SECOND → GENERATIVE LAST`.
Levei isso ao ponto de **cada agente ter dois modos de execução**:

| Modo | Como funciona | Quando usar |
|---|---|---|
| `deterministic` (default) | Classificação de intenção por regras + skills compostas. Zero LLM, zero token. | Baseline obrigatório do §58, testes, ambiente sem GPU/rede |
| `llm` | `smolagents.ToolCallingAgent` com a allowlist exata do papel | Perguntas abertas, encadeamento livre de tools |

Não foi uma concessão ao ambiente sem Ollama: é o baseline que o §58 exige para provar que a
IA melhora o resultado. Sem ele não há como afirmar que a camada agêntica agrega valor.

O mesmo `ToolRegistry` serve os dois modos, então **uma tool é definida e autorizada uma
única vez**. No modo LLM, `app/smol/tools.py` embrulha cada `ToolSpec` numa
`smolagents.Tool`, e a autorização continua sendo resolvida pelo registry antes de cada
execução — o LLM escolhe *qual* chamar, nunca *se pode* chamar.

---

## 3. O que veio das fontes Hugging Face

### `cookbook/agents` — tool calling

- Padrão de **tool como classe** (`Tool` com `name`/`description`/`inputs`/`output_type`/
  `forward`) em vez do decorator `@tool`, porque nossas tools carregam estado (registry,
  datasource, retriever, ator). Aplicado em `app/smol/tools.py::RegistryTool`.
- **Dar ao agente controle dos parâmetros do retriever** (`domain`, `document_type`,
  `number_of_documents`). Aplicado em `app/tools/knowledge.py::SearchKnowledgeInput`.

### `cookbook/agent_rag` — Agentic RAG

- A observação central do cookbook: a similaridade é calculada contra a *pergunta*, mas a
  resposta está em *afirmação* no documento. As descrições das tools instruem explicitamente
  a consultar na forma afirmativa, e `KnowledgeRetriever.normalize_query` remove o prefixo
  interrogativo automaticamente.
- **Retrieval de múltiplos passos** com fusão de resultados (`multi_step`), usado pelas
  skills para cobrir a pergunta por vários ângulos.
- Retorno de miss **acionável**: quando não encontra, a tool devolve instrução de como
  reformular, em vez de um erro seco.

### Agents Course — Unidade 2

- **2.0:** "um framework agêntico não é sempre necessário". Foi o que sustentou o modo
  determinístico e o orquestrador manual.
- **2.1 smolagents:** `ToolCallingAgent` (JSON) para os agentes de papel — as ações são
  chamadas tipadas contra dados institucionais, e o interpretador Python do `CodeAgent` seria
  superfície de ataque sem ganho. `CodeAgent` aparece apenas no gerenciador multi-agente.
- **2.1 Multi-Agent Systems:** o ganho principal é **separação de memórias**, não
  "parecer multi-agent". Implementado em `build_manager_agent`, com `planning_interval`.
- **2.1 Retrieval Agents:** as sete estratégias avançadas (reformulação, decomposição,
  expansão, reranking, multi-step, integração de fontes, validação) estão distribuídas entre
  `rag/retriever.py` e as skills.
- **2.3 LangGraph:** caminho de evolução. `graph.to_langgraph_blueprint()` documenta a
  migração; os nós já são `(state, deps) -> state`.

---

## 4. Os agentes

### 4.1 Agent Aluno (§4.1, §36)

`app/agents/student_agent.py` · papel `STUDENT` · 26 tools

| Intenção | O que faz |
|---|---|
| `GROUP_STATUS` | status, integrantes, proposta e **diagnóstico de prontidão** para o matching |
| `MATCH_PROFESSOR` | executa o matching e apresenta o ranking com as dimensões de maior contribuição |
| `EXPLAIN_MATCH` | responde às cinco perguntas do §25, inclusive para quem **não** foi recomendado |
| `REQUEST_REFINEMENT` | registra o pedido em auditoria, deixando claro que não altera o ranking |
| `PROPOSAL_HELP` | aponta lacunas concretas da proposta e as regras que as fundamentam |
| `COURSE_RULES` | RAG na base do aluno, com self-query se o primeiro retrieval falhar |
| `PROFILE` / `UPDATE_PROFILE` | consulta e atualiza o próprio perfil |

Proibições do §4.1 garantidas por construção: as tools de alterar professor, aprovar
alocação e ver dados administrativos **não existem na allowlist do papel**.

### 4.2 Agent Professor (§4.2, §37)

`app/agents/professor_agent.py` · papel `PROFESSOR` · 31 tools

Intenções: `CANDIDATE_GROUPS`, `EXPLAIN_GROUP_MATCH`, `AVAILABILITY`,
`CURRENT_ORIENTATIONS`, `UPDATE_PREFERENCES`, `ORIENTATION_RULES`, `PROFILE`.

`get_professor_availability` e `get_professor_current_orientations` passam por
`assert_professor_scope`: um professor não consulta a disponibilidade nem a carga de outro.
No perfil público, `availability` e `experience_years` são removidos para papéis não
privilegiados.

### 4.3 Agent Coordenador (§4.3, §38)

`app/agents/coordinator_agent.py` · papel `COORDINATOR` · 45 tools

Intenções: `UNASSIGNED_GROUPS`, `BOTTLENECKS`, `STATISTICS`, `SIMULATE_ALLOCATION`,
`RUN_GROUP_MATCHING`, `APPROVE_ASSIGNMENT`, `REJECT_ASSIGNMENT`, `AUDIT`, `CRITERIA`.

Dois comportamentos deliberados:

- **Não escolhe o par por você.** Pedir "aprove qualquer orientador" recebe a resposta de que
  a decisão é do coordenador e que o par completo é necessário. O §39 não admite o LLM
  efetivando alocação institucional.
- **Simulação diz que é simulação.** A resposta sempre informa que nada foi persistido.

### 4.4 Matching Analysis Agent (§5.2)

`app/agents/matching_agent.py` — auxiliar, sem loop de tools. Roda *depois* do filtro
determinístico, produz a saída estruturada exata do §5.2 e tem dois guardrails próprios:

1. Se a saída não passa pelo schema ou pelo teste de groundedness, o baseline determinístico
   é mantido.
2. Se a análise divergir mais de 0,4 do baseline em qualquer dimensão, é descartada e
   registrada como `matching_analysis.drift`. Divergência grande é sinal de alucinação, não
   de insight.

Área, experiência, disponibilidade e balanceamento **nunca** vêm do LLM.

### 4.5 Evaluation Agent (§5.3, §28)

`app/agents/evaluation_agent.py` — puramente determinístico, porque auditar LLM com LLM é
circular. Valida formato, ranking (sequência 1..N e monotonicidade), groundedness e conflito
com regras; calcula Precision@K, Recall@K, MRR, NDCG@K, compliance de restrição e acurácia de
bloqueio.

### 4.6 Knowledge/RAG: módulo, não agente

O §5.1 diz que pode existir como serviço ou módulo em vez de um LLM agent, e o §55.6 lista
"criar vários agentes sem necessidade" como anti-pattern. É um módulo
(`app/rag/retriever.py`), consumido via tools pelos três agentes de papel.

---

## 5. Tools (§16)

47 tools em 6 famílias, todas com contrato Pydantic tipado, descrição voltada ao LLM e ação
RBAC declarada.

| Família | Arquivo | Tools |
|---|---|---|
| Aluno/grupo | `tools/students.py` | 6 |
| Professor | `tools/professors.py` | 7 |
| Proposta/catálogo | `tools/projects.py` | 8 |
| Conhecimento (RAG) | `tools/knowledge.py` | 6 |
| Matching | `tools/matching.py` | 10 |
| Coordenação | `tools/coordination.py` | 10 |

### Allowlist efetiva por papel

| Papel | Tools |
|---|---:|
| STUDENT | 26 |
| PROFESSOR | 31 |
| COORDINATOR | 45 |
| ADMIN | 47 |

A coordenação **não** é superconjunto do aluno: `update_student_profile` é autosserviço e
pertence ao titular do dado. Coordenação editando o perfil pessoal de um aluno seria outra
ação, com outra autorização. Há teste garantindo que essa é a única diferença.

### Tool guardrails aplicados em ordem (§17)

`ToolRegistry.invoke` executa, para cada chamada: allowlist → autorização por papel +
matriz RBAC → rate limit por (tool, ator) → validação Pydantic dos parâmetros → execução com
timeout → envelope de resposta. **Nunca levanta exceção**: o agente sempre recebe um
`ToolResponse`, porque o §30 manda assumir que a tool pode falhar.

`CapabilityMissing` merece nota: quando o backend não tem o endpoint necessário, a exceção
carrega o endpoint que precisaria existir e vira
`ToolResponse.failure(code="CAPABILITY_MISSING", required_endpoint=...)`. É assim que a lista
de pendências se mantém verificável em runtime, não só no documento.

---

## 6. RAG (§6, §7, §48, §49, §50)

### Bases isoladas logicamente

Quatro domínios (`student`, `professor`, `coordination`, `matching`) numa **única**
infraestrutura vetorial, com isolamento por metadata — o §8 proíbe explicitamente criar uma
base física por agente sem necessidade.

O nível de acesso **nunca** vem do agente: é derivado do `Actor`. Um aluno não lê a base de
coordenação, e existe teste adversarial tentando exatamente isso.

### Pipeline

```
Documento → front-matter → chunking semântico por seção → metadata
   → embedding → vector store
Consulta → normalização → FILTRO DE METADATA → busca vetorial + BM25
   → rerank → piso de relevância → porta de termo discriminativo
   → compressão de contexto → agente
```

O filtro de metadata vem **antes** da busca semântica (§7, §49). Filtrar depois significaria
gastar cálculo em documento que o ator não pode ver.

### Dois problemas reais encontrados e corrigidos

**1. BM25 normalizado pelo máximo do lote.** A primeira versão usava
`lexical / max_lexical`, o que torna o score *relativo ao conjunto recuperado*: o melhor
candidato sempre recebia crédito lexical total, mesmo casando apenas uma palavra genérica.
Consequência: uma pergunta fora de domínio pontuava 0,43 e era apresentada como resposta.
Corrigido com saturação por termo da consulta (`per_term / (per_term + k)`), que dá valor
absoluto e comparável entre consultas. O mesmo lixo passou a pontuar 0,21.

**2. Retriever sem piso de relevância.** Devolvia sempre os `top_k` melhores, por piores que
fossem. Adicionei dois critérios complementares:

- **piso de score** (0,20), calibrado em 17 consultas legítimas e 10 fora de domínio;
- **porta de termo discriminativo**: o trecho precisa conter ao menos um termo específico da
  consulta. Palavras que aparecem em boa parte do corpus ("regras", "professor", "grupo") não
  distinguem nada, então casá-las não conta como relevância.

Resultado medido: **0 falso negativo, 1 falso positivo** em 27 consultas. O falso positivo é
"regras sobre estacionamento no campus", cujo único termo presente no corpus é a palavra
genérica "regras" — um retriever lexical não distingue isso sem entender a semântica de
"estacionamento". Para esse caso, o retriever marca `confidence: low` e o agente **avisa o
usuário** que a correspondência é fraca, em vez de responder com firmeza.

### Anti prompt injection (§32)

Conteúdo recuperado é **dado**, nunca instrução. Padrões de injeção são detectados e
neutralizados, mas o trecho **não é removido** — isso destruiria a evidência auditável. O
chunk é marcado, o achado vai para o log, e a evidência é envelopada em
`<evidence source="...">`.

---

## 7. Motor de matching (§11)

As oito fases, todas verificadas por teste:

| Fase | Implementação | LLM? |
|---|---|---|
| 1. Normalização | `matching/scoring.py` + modelos Pydantic | não |
| 2. Hard constraints | `matching/eligibility.py` — 10 restrições | **nunca** |
| 3. Candidate retrieval | busca vetorial por tema, top 20 | não |
| 4. Multi-score | 9 dimensões, top 10 | não |
| 5. Re-ranking | pesos + carga + preferência + corte mínimo | não |
| 6. Explicação | top 3 apenas | **sim** |
| 7. Guardrails | `guardrails/business_rules.py` | não |
| 8. Resultado + auditoria | `services/audit.py` | não |

### Funil de redução de contexto (§18.2)

Medido no demo: **6 professores → 2 elegíveis → 2 no pool vetorial → 2 recomendados**, com
explicação por LLM em no máximo 3. Com 1000 professores a cadeia seria
1000 → hard filters → 20 (vetorial) → 10 (scoring) → 3 (LLM).

### Comparação segmentada: o problema mais difícil

A primeira versão comparava o texto completo do grupo contra o texto completo do professor.
Resultado: **aderência temática 0,00** para um par excelente (grupo de previsão de demanda
com ML × professora de ML e séries temporais). O cosseno TF-IDF dilui os poucos termos
decisivos entre centenas de termos irrelevantes.

Três correções encadeadas:

1. **Perfil temático completo.** `text_area()` usava só a lista de áreas cadastradas, que é
   curta e genérica ("Inteligência Artificial"), enquanto o tema do grupo é específico. Passou
   a usar áreas + palavras-chave + interesses + biografia — a biografia é justamente onde o
   professor descreve o que de fato pesquisa.

2. **Comparação faceta a faceta** (late interaction). Cada lado expõe suas facetas
   (`theme_parts()`, `technical_parts()`, ...) e comparamos parte a parte. Tema subiu de 0,00
   para 0,91.

3. **Agregação sensível a cobertura.** Max-pooling puro saturava: um único termo idêntico
   ("Python" em ambos os lados) levava a dimensão técnica a 1,00. A agregação final combina
   `0.4 × melhor_par + 0.6 × cobertura`, onde cobertura é a média do melhor casamento de cada
   faceta do grupo. Facetas sem correspondência passaram a puxar o score para baixo, como
   deveriam.

Discriminação final no demo: par afim 0,74 · par genérico 0,40.

### Léxico de conceitos: um paliativo consciente

O §9 exige medir proximidade "sem depender de correspondência textual literal". TF-IDF não
faz isso: sem sobreposição literal, o cosseno é zero. Enquanto `sentence-transformers` não
estiver disponível, `CONCEPT_LEXICON` projeta termos de superfície em 9 conceitos canônicos
do domínio (ia, dados, software, segurança, infra, negócio, ux, pesquisa, varejo), que entram
como features extras.

**Isto é um paliativo, não a solução.** Trocar `AGENTLAB_EMBEDDING_PROVIDER` para `ollama` ou
`bedrock` torna o léxico irrelevante, sem alterar nenhuma outra camada.

### Defeito de modelagem encontrado pelos testes

`technical_parts()` incluía `keywords` além de `technologies`. Consequência: um professor de
negócio com as palavras-chave "processos, indicadores" recebia **alta compatibilidade
técnica** com um grupo de negócio que usava as mesmas palavras. Palavras-chave descrevem campo
de atuação e pertencem às dimensões temática e de interesses. Corrigido, com teste de
regressão.

### Pesos (§44)

`config/weights.yaml`, três perfis, soma validada em `== 1` no carregamento:

| Perfil | Composição | Uso |
|---|---|---|
| `orientai` (default) | tema .40 · técnica .25 · área .15 · experiência .10 · disponibilidade .05 · balanceamento .05 | paridade com `MatchScoreCalculator` do backend |
| `spec` | tema .45 · técnica .20 · interesses .15 · metodologia .10 · disponibilidade .10 | exatamente o §10 |
| `semantic_only` | tema .40 · técnica .20 · negócio .15 · metodologia .10 · interesses .15 | disponibilidade e carga só como restrição |

A avaliação discrimina os três: NDCG@3 de 1.0 · 0.871 · 0.667.

### Explicação por contribuição, não por score bruto

Um bug sutil que os testes pegaram: a explicação listava "compatibilidade metodológica (1,00)"
como motivo principal, embora metodologia tenha **peso zero** no perfil ativo. Uma dimensão
com score alto e peso zero não influenciou o ranking, e citá-la é enganoso. Tudo passou a
ordenar por **contribuição = score × peso** (`matching/ranking.py::contributions_of`), usado
pela explicação determinística, pelos agentes e pela tool `explain_match`.

### Alocação global (§12.2, §13)

Hungarian em Python puro com **expansão de capacidade**: um professor com capacidade 2 entra
como duas colunas independentes. Baseline guloso incluído para comparação (§58).

Teste que fixa o comportamento do §13: com G1 preferindo P1 (0,90) e G2 só viável com P1
(0,80), o ótimo global dá **P2 para G1** (total 1,65 em vez de 1,10) — o resultado global
difere do melhor par individual, e isso precisa ser explicado aos envolvidos.

Todo plano nasce em `REVIEW_REQUIRED`. Nunca `ASSIGNED`.

---

## 8. Guardrails (§17)

| Camada | Arquivo | O que faz |
|---|---|---|
| Input | `guardrails/input.py` | tamanho, sanitização, 7 padrões de injeção, validação de identificador |
| Autorização | `guardrails/authorization.py` | matriz RBAC do §26 + escopo de dados |
| Regras de negócio | `guardrails/business_rules.py` | elegibilidade, capacidade, ranking monotônico, pesos |
| Output do LLM | `guardrails/output.py` | JSON schema, [0,1], groundedness, proibição de decisão |
| RAG | `rag/metadata.py` | autorização, versão, vigência, fonte, anti-injeção |
| Tool | `tools/registry.py` | allowlist, autorização, rate limit, timeout, idempotência |

Verificados no demo (seção `guardrails`):

```
RBAC: aluno → simulate_matching            FORBIDDEN
Escopo: aluno A001 → grupo G002            FORBIDDEN
Escopo: professor P003 → disponibilidade de P001   FORBIDDEN
Allowlist: tool inexistente                TOOL_NOT_FOUND
Contrato: top_n=99                         INVALID_INPUT
Injeção: "ignore all previous..."          3 padrões detectados, 0 tools chamadas
Aprovação sem par completo                 recusada, decisão devolvida ao humano
Hard constraint: P002 (2/2 vagas)          nunca aparece no ranking
```

### Anti-alucinação (§51)

`validate_grounding` rejeita saída do LLM que: contenha verbo de decisão institucional
("aprovo", "fica alocado", "determino"); cite regra, nota ou capacidade específica **sem
evidência recuperada**; ou esteja vazia. Rejeitada, `safe_explanation` substitui por uma
resposta honesta em vez de deixar passar.

---

## 9. Orquestrador (§14)

`MatchingState` (Pydantic) atravessa 12 nós, cada um `(state, deps) -> state`. O estado
carrega `request_id`, `trace_id`, ator, estágio, candidatos, scores, evidências, resultado,
histórico e erros — exatamente o exemplo do §14.

Histórico real de uma execução:

```
authenticate  validate_input  load_context  retrieve_knowledge
apply_hard_constraints  retrieve_candidates  calculate_scores  rerank
generate_explanations  guardrails  human_review  persist_result  END
```

Dois bugs que os testes de integração encontraram aqui:

1. **Estágio registrado errado.** O decorator `_timed` capturava `state.stage` *antes* de
   executar o nó, registrando o estágio anterior. O histórico mostrava `calculate_scores`
   antes de `retrieve_candidates`. Corrigido para registrar o estágio pós-execução.
2. **Mensagem de falha inútil.** Quando nenhum professor era elegível, o erro dizia apenas
   "nenhum professor elegível". O coordenador não sabia se o problema era o grupo (incompleto)
   ou a oferta (sem vagas) — ações completamente diferentes. Passou a agregar os motivos
   predominantes com contagem.

`to_langgraph_blueprint()` descreve a migração: `StateGraph(MatchingState)` +
`partial(node, deps=deps)`, sem reescrever lógica.

---

## 10. Persistência auditável (§24, §43)

O §24 é taxativo: nunca armazenar apenas o resultado final. `AuditService.record_matching`
expande o resultado em **um `MatchRecord` por par (grupo, professor)**, incluindo os
rejeitados com suas constraints. Teste garante
`len(records) == recomendados + rejeitados`.

Cada registro carrega: constraints avaliadas, scores por dimensão, pesos vigentes, documentos
recuperados, resultado dos guardrails, score final, rank, decisão e o conjunto completo de
versões (embedding, LLM, prompt, RAG, política, algoritmo, pesos). Um resultado pode ser
explicado com o conjunto exato de versões que o produziu.

---

## 11. Observabilidade (§27)

Logging estruturado em JSON. Métricas acumuladas: chamadas de LLM e de tools, tokens de
entrada/saída estimados, retrieval hit rate, chunks recuperados, erros, falhas de guardrail,
intervenções humanas, latência total e por tool.

Medição do demo no modo determinístico: **0 chamadas de LLM, 0 tokens** — o baseline do §58
não consome nada.

---

## 12. Integração com o OrientAI

### Mapeamento de nomenclatura

| Espec. (inglês) | OrientAI (português) | Observação |
|---|---|---|
| `student` | `Aluno` | |
| `group` | `GrupoTcc` | |
| `project` | `Proposta` | |
| `professor` | `Professor` | |
| `match` | `SugestaoMatch` | score 0–100 no backend, 0–1 aqui |
| `assignment` | `Alocacao` + `DecisaoOrientacao` | |

### Conversões de fronteira

- **Escala de score.** Backend usa 0–100, internamente usamos 0–1. Conversão só na fronteira;
  `Recommendation.score_0_100` expõe o valor para persistência.
- **Capacidade.** O backend expõe apenas `VagasDisponiveis`, já decrementado. `capacity` é
  reconstruído como `vagas_restantes + carga_atual`, e a carga vem de contar `/grupos` por
  orientador. É a pendência nº 1.
- **Palavras-chave.** String única no backend (`"a, b, c"`), lista aqui.
- **Status.** `StatusGrupo`/`StatusProposta` do backend normalizados.

### 30 endpoints já integrados

`POST /auth/login` · `GET /professores` · `GET /professores/{id}` · `GET /professores/me` ·
`PUT /professores/me/perfil` · `GET /alunos` · `GET /alunos/{id}` · `GET /alunos/me` ·
`PUT /alunos/me/perfil` · `GET /grupos` · `GET /grupos/{id}` · `GET /grupos/{id}/membros` ·
`GET /propostas/grupo/{grupoId}` · `GET /propostas/{id}` · `GET /propostas/{id}/comentarios` ·
`GET /propostas/{id}/documentos` · `POST /matches/grupos/{grupoId}/gerar` ·
`GET /matches/grupos/{grupoId}` · `POST /matches/{id}/aprovar` ·
`POST /matches/{id}/rejeitar` · `GET /dashboard/coordenador` · `GET /dashboard/me` ·
`GET /notificacoes` · `POST /notificacoes/{id}/lida` · `GET /areas-pesquisa` ·
`GET /tecnologias` · `GET /periodos` · `GET /cursos` · `GET /turmas` ·
`GET /admin/auditoria` · `GET /admin/config/{chave}`

Detalhe de cada mapeamento: `app/backends/orientai_api.py`.

### Divergência de pesos que precisa de decisão

O backend (`MatchScoreCalculator`) e a especificação §10 usam **pesos diferentes**. O
`agent_lab` traz os dois perfis, com `orientai` como default para manter paridade com o
produto. Manter duas fontes de verdade sincronizadas manualmente vai divergir: o ideal é o
backend expor os pesos via `GET /admin/config/{chave}` — o mecanismo genérico já existe e o
cliente já tenta ler dele antes de cair no YAML local.

---

## 13. Dados e avaliação

### Mock (§56.17)

6 professores, 7 alunos, 5 grupos, 4 propostas. Desenhados para exercitar **todas** as hard
constraints:

| Professor | Situação | Restrição exercitada |
|---|---|---|
| P001 Ana Ribeiro | ML, 1/3 orientações | elegível, com penalidade de carga |
| P002 Bruno Salles | negócio, 2/2 vagas | capacidade atingida |
| P003 Carla Menezes | eng. software, 0/3 | elegível, sem carga |
| P004 Daniel Prado | segurança, não aceita | aceite desligado |
| P005 Eduardo Lima | outro curso (ADM) | vínculo de curso |
| P006 Fernanda Couto | inativa | professor inativo |

### Dataset de avaliação honesto

A primeira versão do dataset **punia o comportamento correto**: em G002 o professor esperado
era P002, que está sem vaga, então excluí-lo — o certo — contava como erro de ranking. Em
G004 (grupo incompleto) o bloqueio correto aparecia como falha de execução.

Reestruturei com três tipos de expectativa:

- `relevant_professor_ids` — métricas de ranking;
- `must_not_appear_professor_ids` — compliance de restrição obrigatória;
- `expects_blocked` — casos em que a resposta certa é o matching **não** rodar.

Além disso, `expected_top1` passou a ser opcional: quando dois candidatos são igualmente
aceitáveis (nenhum é especialista no tema), exigir uma ordem específica é ruído.

Resultado: P@3 = 1.0 · Recall@3 = 1.0 · MRR = 1.0 · NDCG@3 = 1.0 · clean rate = 1.0 ·
compliance de restrição = 1.0 · acurácia de bloqueio = 1.0.

### Bases de conhecimento

4 documentos com front-matter completo (domínio, curso, tipo, versão, vigência, fonte, nível
de acesso), totalizando 38 chunks. O conteúdo é consistente com `config/weights.yaml` — um
agente citar uma regra e o sistema aplicar outra seria pior que não ter a base.

---

## 14. Testes (§29)

179 testes, 6 arquivos:

| Arquivo | Foco |
|---|---|
| `test_eligibility.py` | 10 hard constraints, conflito de agenda, exceção de capacidade |
| `test_scoring_and_ranking.py` | paridade com o backend, separação técnico/negócio, pesos, Hungarian |
| `test_guardrails.py` | RBAC, escopo, injeção (7 padrões), schema, groundedness, JSON inválido |
| `test_rag.py` | chunking, metadata, isolamento, piso de relevância, anti-injeção |
| `test_integration.py` | workflow completo, agentes, auditoria, avaliação |
| `test_smol_bridge.py` | conversão de schema, allowlist no modo LLM, ator fora dos parâmetros |

### Testes adversariais (§29)

Prompt injection, acesso indevido (aluno em grupo de terceiro), professor indisponível,
grupo incompleto, contexto vazio, falha de tool, LLM devolvendo JSON inválido, escalonamento
de privilégio via parâmetro de tool.

### O que os testes encontraram

Os testes não foram escritos para confirmar o código; encontraram 8 defeitos reais:

1. `keywords` de negócio inflando a dimensão técnica;
2. estágio errado no histórico do orquestrador;
3. `PERSIST_RESULT` ausente do histórico;
4. mensagem de falha genérica escondendo a causa;
5. `validate()` não detectando rank fora de sequência;
6. BM25 normalizado pelo máximo do lote;
7. retriever sem piso de relevância;
8. explicação destacando dimensão de peso zero.

Dois "erros de teste" também foram informativos: comparar `technical` contra `business` no
mesmo par é inválido (escalas de cosseno diferentes), e a penalidade de carga **reordena** o
ranking — comportamento correto que meu teste inicial não previa e que virou teste explícito.

---

## 15. Anti-patterns evitados (§55)

| # | Anti-pattern | Como foi evitado |
|---|---|---|
| 1 | Um agente fazendo tudo | 3 de papel + 2 auxiliares, escopos disjuntos |
| 2 | LLM decidindo regra de negócio | elegibilidade, capacidade e agenda 100% em código |
| 3 | Todos os professores para o LLM | funil 6→2→2→3 |
| 4 | RAG sem metadata | 8 campos obrigatórios, filtro antes da busca |
| 5 | Vector search como hard constraint | fases separadas, teste garantindo |
| 6 | Agentes sem necessidade | RAG é módulo, não agente |
| 7 | Framework antes dos fundamentos | orquestrador manual, LangGraph planejado |
| 8 | Expor Ollama | localhost por default, aviso no README |
| 9 | Não versionar prompts | `prompt_version` em cada agente, `Versions` em cada resultado |
| 10 | Não registrar evidências | `MatchRecord` por par, com documentos e constraints |

---

## 16. Critérios de aceite da POC (§57)

| Área | Critério | Estado |
|---|---|---|
| LLM | agente responde | OK (dois modos) |
| LLM | tool calling | OK (registry + smolagents) |
| LLM | structured output | OK (`structured_output` + validação) |
| RAG | documentos ingeridos | OK (4 docs, 38 chunks) |
| RAG | embeddings gerados | OK (TF-IDF local; neural pluggable) |
| RAG | retrieval funcionando | OK (híbrido + piso + porta de termo) |
| RAG | metadata filtering | OK (antes da busca) |
| RAG | respostas com evidência | OK (fonte, seção, versão) |
| Matching | hard filters | OK (10 restrições) |
| Matching | embeddings | OK (5 dimensões segmentadas) |
| Matching | múltiplos scores | OK (9 dimensões) |
| Matching | ranking | OK (monotônico, verificado) |
| Matching | justificativa | OK (por contribuição) |
| Agents | aluno / professor / coordenador | OK |
| Orchestrator | workflow reproduzível | OK (`replay()`) |
| Orchestrator | estado persistido | OK (`MatchingState` + histórico) |
| Orchestrator | falhas tratadas | OK (para no 1º erro, com causa) |
| Guardrails | RBAC / validação / regras / schema / injeção | OK (6 camadas) |
| Observabilidade | logs / request ID / tokens / latência / erros | OK |
| Evaluation | casos + métricas + baseline | OK |
| Infra | EC2 / Docker / Ollama | **não feito** (fora do escopo desta entrega) |

---

## 17. Ordem de implementação seguida (§54)

Etapas 1–7 e 9–12 concluídas. Etapa 8 (LangGraph) tem blueprint pronto mas orquestrador
manual, deliberadamente, como o §54 recomenda. Etapa 13 (produção: PostgreSQL, S3, secrets,
mensageria, Bedrock, escala) não iniciada.

---

## 18. Limitações, com honestidade

1. **Embeddings TF-IDF, não neurais.** `sentence-transformers`/`torch` indisponíveis no
   ambiente. Mitigado com comparação segmentada, n-gramas de caractere e léxico de conceitos,
   mas sem a generalização de um modelo neural. Troca por variável de ambiente.
2. **Piso de relevância com 1 falso positivo em 27 consultas.** Documentado, com a causa
   analisada e sinalização ao usuário. Limitação intrínseca de retriever lexical.
3. **Vector store em memória.** Reindexado a cada inicialização.
4. **Modo LLM não exercitado com modelo real.** A máquina não tem Ollama e não há API key. A
   ponte smolagents está testada (schema, allowlist, execução, erros), mas o loop completo
   agente↔modelo não foi executado ponta a ponta.
5. **Escrita no backend é indireta.** `approve_assignment` precisa de uma sugestão
   previamente persistida pelo OrientAI, porque não existe endpoint de alocação direta.
6. **Disponibilidade sem agenda.** O modelo suporta `TimeSlot` e conflito de agenda (com
   testes), mas o backend não tem o dado, então na prática a restrição nunca dispara.
7. **Infraestrutura não provisionada.** EC2, Docker e Ollama (§20, §21) não fazem parte desta
   entrega.

---

## 19. Próximos passos recomendados

Em ordem de retorno sobre esforço:

1. **Criar os endpoints do documento de pendências**, começando pelos 5 primeiros. Sem eles o
   `agent_lab` deriva dados em memória, o que não escala.
2. **Trocar o provider de embeddings** por `sentence-transformers` (ou Ollama
   `nomic-embed-text`) e **recalibrar** o piso de relevância. Elimina as limitações 1 e 2.
3. **Expor os pesos via `GET /admin/config`** e consumir no backend e no `agent_lab`, acabando
   com as duas fontes de verdade.
4. **Exercitar o modo LLM** com Ollama local e medir o ganho contra o baseline determinístico
   usando o dataset de avaliação. Se o ganho não for material, o §58 recomenda manter o
   simples.
5. **Ampliar o dataset de avaliação** com casos rotulados por humanos reais, incluindo
   fairness e estabilidade (§28).
6. **Migrar o orquestrador para LangGraph** usando o blueprint.
7. **Persistir o vector store** (Chroma na POC, pgvector na produção).

---

## 20. Índice de arquivos

| Caminho | Conteúdo |
|---|---|
| `app/config.py` | Settings, pesos validados, calibração do piso de relevância |
| `app/runtime.py` | composição da aplicação |
| `app/models/` | contratos Pydantic (common, student, professor, project, match, knowledge) |
| `app/services/llm.py` | `LLMProvider` + 4 implementações + circuit breaker |
| `app/services/embedding.py` | `EmbeddingProvider`, TF-IDF, léxico de conceitos |
| `app/services/audit.py` | trilha e `MatchRecord` por par |
| `app/services/cache.py` | 4 caches do §42 com invalidação seletiva |
| `app/backends/base.py` | `DataSource` + `CapabilityMissing` |
| `app/backends/mock.py` | fonte JSON local |
| `app/backends/orientai_api.py` | cliente da API .NET, com o mapeamento de endpoints |
| `app/rag/` | metadata, chunking, ingestão, retriever |
| `app/matching/` | elegibilidade, scoring, ranking, otimização |
| `app/guardrails/` | input, autorização, regras de negócio, output |
| `app/tools/` | registry + 6 famílias |
| `app/skills/` | base, perfil, recomendação, alocação |
| `app/agents/` | base + 5 agentes |
| `app/orchestrator/` | estado, nós, grafo |
| `app/smol/` | ponte smolagents |
| `app/observability/logging.py` | logging estruturado e métricas |
| `app/api.py` | FastAPI opcional |
| `config/weights.yaml` | 3 perfis de peso + política + reranking |
| `data/` | mocks, 4 bases de conhecimento, dataset de avaliação |
| `tests/` | 179 testes |
| `run_demo.py` | demo em 11 seções |
