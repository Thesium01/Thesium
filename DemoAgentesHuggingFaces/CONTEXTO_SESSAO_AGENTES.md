> Porta de entrada canônica: [`docs/README.md`](../docs/README.md).
> Este arquivo é o contexto da sessão dos agentes, não a spec do produto.
> Ele se sobrepõe a `CONTEXTO_PROJETO.md` na raiz do repositório.
> Comece pelo índice antes de carregar a nota de arquitetura (~2400 linhas).
> O código dos agentes está em `DemoAgentesHuggingFaces/agent_lab/`.

# Contexto da Sessão — Construção dos Agentes de Matching TCC

> **Propósito deste arquivo:** ser o ponto de entrada para *retrieval* de contexto em sessões
> futuras. Se você (agente ou humano) está retomando este trabalho, leia este arquivo primeiro:
> ele resume o pedido original, as fontes consultadas, as decisões de arquitetura tomadas,
> o que foi implementado, onde está cada coisa e o que ficou pendente.

**Data da sessão:** 2026-09-15
**Workspace:** `/home/krikas/Documentos/SPTECH/4SISA/ProjetoGestaoTCC`

---

## 1. Pedido original do usuário

1. Escrever um arquivo de contexto (este arquivo) para retrieval posterior.
2. Considerar as páginas da Hugging Face:
   - https://huggingface.co/learn/cookbook/agents
   - https://huggingface.co/learn/cookbook/agent_rag
   - Unidade 2 inteira do Agents Course (a partir de https://huggingface.co/learn/agents-course/unit2/introduction)
3. Ler a documentação de arquitetura em
   `DemoAgentesHuggingFaces/arquitetura_agentes_matching_tcc.md` (60 seções, ~2470 linhas).
4. **Criar os agentes** a partir dessa especificação.
5. Escrever um `.md` completo documentando tudo que foi feito.
6. Ler o diretório `Thesium/OrientAI/` (o produto real).
7. Procurar o backend, **apenas ler** os arquivos, identificar quais endpoints podem virar
   *tools* dos agentes e **já adicioná-los**.
8. Escrever **outro documento** listando as pendências de endpoints que precisam ser
   desenvolvidas para fornecer tools aos agentes.

---

## 2. Mapa dos artefatos deste workspace

```
ProjetoGestaoTCC/
├── CONTEXTO_PROJETO.md                  # visão de produto: ciclo de revisão de TCC, casos de uso
├── DemoAgentesHuggingFaces/
│   ├── arquitetura_agentes_matching_tcc.md   # ESPEC PRINCIPAL (fonte da verdade arquitetural)
│   ├── CONTEXTO_SESSAO_AGENTES.md            # ESTE ARQUIVO
│   ├── AGENTES_IMPLEMENTACAO.md              # documento de entrega (item 5 do pedido)
│   ├── PENDENCIAS_ENDPOINTS_BACKEND.md       # documento de pendências (item 8 do pedido)
│   ├── agent_lab/                            # >>> CÓDIGO DOS AGENTES <<<
│   ├── venv/                                 # venv COM smolagents 1.26.0 (usar este!)
│   ├── bin/ lib/ pyvenv.cfg                  # venv "vazio" na raiz (só pip) — NÃO usar
│   ├── example.py start.py retrieval_agents.py tool_calling_agent.py  # demos originais HF
│   └── token.txt                             # token HF (não versionar)
└── Thesium/OrientAI/                    # o produto real (.NET 8 + Angular)
    ├── src/OrientAI.API/Controllers/    # backend REST — LIDO, somente leitura
    ├── src/OrientAI.Application/        # CQRS handlers + DTOs
    ├── src/OrientAI.Domain/             # entidades e enums
    ├── database/OrientAI_Schema.sql
    └── docs/01..07 + COMO-RODAR.md      # docs de arquitetura, API e IA/match
```

### Ambiente Python

- **Usar `DemoAgentesHuggingFaces/venv/bin/python`** (Python 3.14.6).
- Já instalado: `smolagents 1.26.0`, `litellm`, `openai`, `boto3`, `huggingface_hub`,
  `pydantic 2.13`, `pandas`, `numpy`, `ddgs`, `plotly`, `geopandas`, `pyyaml`, `rich`,
  `pytest` (instalado nesta sessão).
- **NÃO instalado:** `langchain*`, `sentence-transformers`, `torch`, `faiss`, `chromadb`,
  `fastapi`, `uvicorn`. Consequência de projeto: o RAG foi implementado **sem** essas
  dependências (BM25 + TF-IDF puro em Python), e a API FastAPI é opcional (import protegido).
- **Ollama não está instalado** na máquina. Logo, o sistema roda por padrão em modo
  `deterministic` (sem LLM) e só usa LLM quando explicitamente configurado.

### Estado final verificado

| Item | Resultado |
|---|---|
| Testes | **179 passando** (`./venv/bin/python -m pytest agent_lab/tests -q`) |
| Demo | 11 seções sem erro (`./venv/bin/python agent_lab/run_demo.py`) |
| Tools | 47 registradas · allowlist: STUDENT 26 · PROFESSOR 31 · COORDINATOR 45 · ADMIN 47 |
| RAG | 4 domínios, 38 chunks |
| Avaliação | P@3 1.0 · MRR 1.0 · compliance de restrição 1.0 · bloqueio 1.0 |
| Chamadas de LLM no default | 0 |

---

## 3. Resumo do que foi extraído das fontes Hugging Face

### `cookbook/agents` — "Build an agent with tool-calling superpowers"
- Agentes = LLM + tools + parser de tool-call + loop.
- Duas formas de tool: decorator `@tool` (função simples, docstring com `Args:`) e
  subclasse de `Tool` (quando a tool precisa carregar estado, ex.: um vectordb).
- Padrão `RetrieverTool(Tool)` com `name`, `description`, `inputs`, `output_type`, `forward`.
- Dar ao agente **controle sobre os parâmetros do retriever** (ex.: `source`,
  `number_of_documents`) permite self-query e refinamento iterativo.
- `CodeAgent` tem interpretador Python embutido; `ToolCallingAgent` emite tool-calls JSON.

### `cookbook/agent_rag` — "Agentic RAG"
- RAG baunilha tem 2 limitações: retrieval de passo único e similaridade calculada contra a
  *pergunta* (não contra a *afirmação* que está no documento).
- Agentic RAG resolve dando ao agente a tool `retriever`: ele **reformula** a query (HyDE),
  **critica** o resultado e **re-recupera** (self-query).
- Prompt-chave usado: *"Your queries should not be questions but affirmative form sentences"*
  e *"If you cannot find information, do not give up and try calling your retriever again
  with different arguments"*.
- Resultado medido pelo cookbook: agentic RAG 86.9% vs RAG padrão 73.1% (LLM judge).

### Agents Course — Unidade 2
- **2.0 Introdução:** framework agêntico não é sempre necessário; se o fluxo é uma cadeia de
  prompts, código puro dá mais controle. Componentes necessários em qualquer caso: engine LLM,
  lista de tools, parser de tool-call, system prompt sincronizado com o parser, memória,
  logging/retry.
- **2.1 smolagents:** `CodeAgent` (ações como código Python) vs `ToolCallingAgent` (JSON);
  tools via `@tool` ou `Tool`; toolbox default (`PythonInterpreterTool`, `FinalAnswerTool`,
  `DuckDuckGoSearchTool`, `VisitWebpageTool`, ...); compartilhamento via Hub,
  `Tool.from_space()`, `Tool.from_langchain()`, `ToolCollection.from_mcp()`.
- **2.1 Retrieval Agents:** RAG agêntico com knowledge base customizada; estratégias de
  retrieval avançado: query reformulation, decomposition, expansion, reranking, multi-step,
  source integration, result validation.
- **2.1 Multi-Agent Systems:** hierarquia manager → managed agents. Benefício principal é
  **separação de memórias**: cada agente foca na sua sub-tarefa e o número de tokens de input
  por passo cai. Um agente é exposto a outro via `name` + `description` e
  `managed_agents=[...]`. `planning_interval` habilita passos de planejamento.
  `final_answer_checks=[...]` permite validação da resposta final.
  `agent.visualize()` mostra a árvore agente/tools.
- **2.2 LlamaIndex / 2.3 LangGraph:** LangGraph é o caminho para orquestração *stateful*
  (o que a espec. §14 já recomenda). Decisão: implementar o orquestrador **manualmente**
  agora (espec. §54 etapa 8 manda aprender o fluxo manual primeiro) com interfaces que
  permitam trocar por LangGraph depois.

---

## 4. Decisões de arquitetura tomadas nesta sessão

A regra fundamental da espec. (§59) foi respeitada: **DETERMINISTIC FIRST → SEMANTIC SECOND
→ GENERATIVE LAST**.

| # | Decisão | Por quê |
|---|---------|---------|
| 1 | Três agentes principais (Aluno, Professor, Coordenador) + 2 auxiliares (Matching Analysis, Evaluation). Knowledge/RAG é **módulo**, não agente LLM. | Espec. §4 e §5.1; anti-pattern §55.6 ("criar vários agentes sem necessidade"). |
| 2 | Cada agente tem **dois modos de execução**: `deterministic` (skills puras, zero LLM) e `llm` (smolagents `ToolCallingAgent`/`CodeAgent`). Default = `deterministic`. | Espec. §58 exige baseline sem agente; a máquina não tem Ollama; garante testes offline. |
| 3 | Tools são funções Python com contratos **Pydantic** (`ToolRequest`/`ToolResponse`), registradas num `ToolRegistry` com **allowlist por papel (RBAC)**, timeout, rate-limit e log. As tools smolagents são *wrappers* finos sobre o registry. | Espec. §16 e §17 (tool guardrails); permite a mesma tool ser usada nos dois modos. |
| 4 | Fonte de dados atrás de uma interface `DataSource`: `MockDataSource` (JSON local) e `OrientAiApiDataSource` (HTTP para a API .NET). | Espec. §41 (fonte da verdade é o DB/API institucional); permite POC offline. |
| 5 | RAG próprio: chunking semântico por seção Markdown, **filtro de metadata antes da busca**, retriever híbrido BM25 + TF-IDF-cosine, rerank e *context compression*. 4 knowledge bases isoladas logicamente por `domain` (student/professor/coordination/matching). | Espec. §6, §7, §48, §49, §50; sem `faiss`/`sentence-transformers` disponíveis. |
| 6 | `EmbeddingProvider` abstrato: `TfidfEmbeddingProvider` (default, offline), `OllamaEmbeddingProvider`, `BedrockEmbeddingProvider`. | Espec. §9, §35 (provider-agnostic). |
| 7 | `LLMProvider` abstrato com `generate`/`structured_output`/`embed`: `DeterministicProvider` (default, templates), `OllamaProvider`, `HuggingFaceProvider`, `BedrockProvider`. | Espec. §19 e §35. |
| 8 | Matching em 8 fases, exatamente como §11: normalização → hard constraints → candidate retrieval → multi-score → rerank → explicação LLM → guardrails → resultado. Pesos em `config/weights.yaml` com validação `sum == 1`. | Espec. §11, §44. |
| 9 | Alocação global (§12.2) com **Hungarian/weighted bipartite matching em Python puro** + expansão de capacidade por slots. Determinístico, sem LLM. | Espec. §12, §13. |
| 10 | Guardrails em 6 camadas: input, authorization (RBAC), business rules, LLM output (schema + evidência), RAG (documento autorizado/versão), tool (allowlist/timeout/rate-limit). | Espec. §17. |
| 11 | Orquestrador manual com `MatchingState` (dataclass/Pydantic) e nós explícitos, com `request_id`, `trace_id`, estágios e erros — pronto para virar grafo LangGraph. | Espec. §14, §54 etapa 8. |
| 12 | Persistência do matching guarda **todas as versões** (embedding/prompt/policy/weights/algorithm) e evidências. | Espec. §24, §43. |
| 13 | Human-in-the-loop obrigatório: estados `PROPOSED → REVIEW_REQUIRED → APPROVED/REJECTED → ASSIGNED`. LLM nunca efetiva alocação. | Espec. §39. |
| 14 | Documentos recuperados são tratados como **dados**, nunca instruções (sanitização anti-prompt-injection na fronteira do RAG). | Espec. §32. |

---

## 5. Mapeamento espec. ↔ OrientAI (nomenclatura)

A espec. está em inglês e o backend real em português. Tradução usada no código:

| Espec. | OrientAI (.NET) | Observação |
|--------|-----------------|------------|
| `student` | `Aluno` | |
| `group` | `GrupoTcc` | grupo carrega `Titulo`, `Tema`, `Resumo`, `PalavrasChave` |
| `project` / proposal | `Proposta` | `Titulo`, `Problema`, `Objetivo`, `Resumo`, `AreaPrincipalId`, `Tecnologias[]` |
| `professor` | `Professor` | `Biografia`, `PalavrasChave`, `VagasDisponiveis`, `AceitaOrientacao`, `Areas[]`, `Tecnologias[]` |
| `match` / recommendation | `SugestaoMatch` | `Score` 0–100, `Ranking`, `JustificativaIa`, `NotasParciaisJson`, `Status` |
| `assignment` | `Alocacao` + `DecisaoOrientacao` | `Alocacao` é a alocação oficial; `DecisaoOrientacao` é a auditoria |
| `availability` | `VagasDisponiveis` + `AceitaOrientacao` | **não existe agenda/slot de horário no backend** |
| `course_rules` | — | **não existe**; hoje vive no RAG local |
| `audit_log` | `AuditoriaLog` (`GET /api/admin/auditoria`) | |

**Atenção às escalas:** o backend usa score **0–100**; a espec. usa **0.0–1.0**.
O código normaliza tudo internamente para 0–1 e converte na fronteira (`app/backends/orientai_api.py`).

**Pesos diferentes!** A espec. §10 usa `theme .45 / technical .20 / interest .15 /
methodology .10 / availability .10`; o backend (`docs/07-ia-e-match.md` e
`MatchScoreCalculator`) usa `temática .40 / tecnologias .25 / área .15 / experiência .10 /
disponibilidade .05 / balanceamento .05`. O `config/weights.yaml` traz **os dois perfis**
(`spec` e `orientai`), com `orientai` como default para manter paridade com o produto.

---

## 6. Endpoints do backend OrientAI (lidos, somente leitura)

Base `/api`, JWT Bearer, policies `Aluno` / `Professor` / `Coordenador` (Admin herda todas).

**Já transformados em tools** (ver `app/backends/orientai_api.py` e `app/tools/`):
`POST /auth/login`, `GET /professores`, `GET /professores/{id}`, `GET /professores/me`,
`PUT /professores/me/perfil`, `GET /alunos`, `GET /alunos/{id}`, `GET /alunos/me`,
`GET /grupos`, `GET /grupos/{id}`, `GET /grupos/{id}/membros`,
`GET /propostas/grupo/{grupoId}`, `GET /propostas/{id}`,
`POST /matches/grupos/{grupoId}/gerar`, `GET /matches/grupos/{grupoId}`,
`POST /matches/{id}/aprovar`, `POST /matches/{id}/rejeitar`,
`GET /dashboard/coordenador`, `GET /dashboard/me`, `GET /notificacoes`,
`POST /notificacoes/{id}/lida`, `GET /areas-pesquisa`, `GET /tecnologias`, `GET /periodos`,
`GET /cursos`, `GET /turmas`, `GET /admin/auditoria`, `GET /admin/config/{chave}`,
`GET /propostas/{id}/comentarios`, `GET /propostas/{id}/documentos`.

**Lacunas principais** (detalhe completo em `PENDENCIAS_ENDPOINTS_BACKEND.md`):
sem `GET /professores/{id}/orientacoes`, sem `GET /grupos?semOrientador=true`,
sem `GET /professores?comVagas=true`, sem endpoint de grupos candidatos por professor,
sem `explain_match`, sem `simulate_matching` / alocação global, sem regras de curso
consultáveis, sem agenda/disponibilidade estruturada, sem `request_match_refinement`,
sem `GET /alunos/me/grupo`, sem auditoria filtrável por entidade.

---

## 7. Onde está o código

```
DemoAgentesHuggingFaces/agent_lab/
├── app/
│   ├── config.py            # Settings (env) + carregamento/validação de pesos
│   ├── api.py               # FastAPI opcional (import protegido)
│   ├── models/              # contratos Pydantic (common, student, professor, project, match, knowledge)
│   ├── services/            # llm.py (LLMProvider), embedding.py, audit.py, cache.py
│   ├── backends/            # base.py (DataSource), mock.py, orientai_api.py
│   ├── rag/                 # metadata, chunking, embeddings, ingestion, retriever
│   ├── matching/            # eligibility, scoring, ranking, optimization (Hungarian)
│   ├── guardrails/          # input, authorization, business_rules, output
│   ├── tools/               # registry (RBAC) + students, professors, projects, matching,
│   │                        #   knowledge, coordination, orientai_endpoints
│   ├── skills/              # student_profile, professor_recommendation, allocation
│   ├── agents/              # base, student, professor, coordinator, matching, evaluation
│   ├── orchestrator/        # state, nodes, graph (manual, pronto p/ LangGraph)
│   ├── smol/                # bridge tools/agents smolagents (ToolCallingAgent, multi-agent)
│   └── observability/       # logging estruturado + métricas de token/latência
├── config/weights.yaml      # 3 perfis de peso (soma validada == 1) + política + reranking
├── data/                    # mocks + 4 knowledge bases + dataset de avaliação
├── tests/                   # 179 testes em 6 arquivos
├── run_demo.py              # demo CLI dos 3 agentes ponta a ponta (11 seções)
├── requirements.txt
└── README.md
```

### Variáveis de ambiente relevantes

| Variável | Default | Efeito |
|---|---|---|
| `ORIENTAI_DATASOURCE` | `mock` | `api` liga o backend .NET |
| `AGENTLAB_LLM_PROVIDER` | `deterministic` | `ollama` · `huggingface` · `bedrock` |
| `AGENTLAB_EMBEDDING_PROVIDER` | `tfidf` | `ollama` · `bedrock` |
| `AGENTLAB_AGENT_MODE` | `deterministic` | `llm` usa smolagents |
| `AGENTLAB_WEIGHTS_PROFILE` | `orientai` | `spec` · `semantic_only` |
| `AGENTLAB_RETRIEVAL_MIN_SCORE` | `0.20` | piso de relevância do RAG (recalibrar se trocar embeddings) |
| `AGENTLAB_RETRIEVAL_CONFIDENT_SCORE` | `0.32` | abaixo disso o agente avisa "correspondência fraca" |

### Como rodar (offline, sem LLM)

```bash
cd DemoAgentesHuggingFaces
./venv/bin/python agent_lab/run_demo.py
./venv/bin/python agent_lab/run_demo.py --section matching --verbose
./venv/bin/python -m pytest agent_lab/tests -q
```

Seções do demo: `health`, `visualize`, `student`, `professor`, `coordinator`, `matching`,
`allocation`, `guardrails`, `evaluation`, `langgraph`, `metrics`.

### Como apontar para o backend real

```bash
export ORIENTAI_DATASOURCE=api
export ORIENTAI_API_BASE_URL=http://localhost:5000/api
export ORIENTAI_API_TOKEN=<jwt>
```

### Como habilitar LLM

```bash
export AGENTLAB_LLM_PROVIDER=ollama        # ou huggingface | bedrock | deterministic
export AGENTLAB_OLLAMA_MODEL=qwen2.5:3b-instruct
export AGENTLAB_AGENT_MODE=llm
```

---

## 8. Pontos de atenção para quem retomar

1. **Nunca** deixar o LLM decidir elegibilidade, capacidade ou conflito de agenda (espec. §55.2, §46).
2. `VagasDisponiveis` no backend é decrementado em `ConsumirVaga()`; não existe `capacity` vs
   `current_orientations` separados como a espec. pede — é a pendência de endpoint nº 1.
3. O backend gera sugestões **só para Coordenador** (`POST /matches/grupos/{id}/gerar`).
   O Agent Aluno, portanto, não pode disparar matching no backend real — ele usa
   `request_match_refinement` (pendente) ou o motor local do `agent_lab`.
4. Os pesos do `agent_lab` e do `MatchScoreCalculator` do backend precisam ser mantidos em
   sincronia; ideal é o backend expor os pesos via `GET /admin/config/{chave}`
   (a chave já existe como mecanismo genérico).
5. O `docs/07-ia-e-match.md` do OrientAI diz que sem OpenAI API key há fallback heurístico
   local — mesmo princípio adotado no `agent_lab` (`DeterministicProvider`).

### Decisões de implementação que NÃO devem ser revertidas sem entender o motivo

Foram todas consequência de defeito observado, não de preferência estética. O raciocínio
completo está em `AGENTES_IMPLEMENTACAO.md` §7 e §6.

6. **Comparação segmentada (`similarity_parts`), não texto inteiro.** Comparar o resumo
   completo do projeto contra o perfil completo do professor dava aderência temática **0,00**
   para um par excelente: o cosseno TF-IDF dilui os poucos termos decisivos. A agregação é
   `0.4 × melhor_par + 0.6 × cobertura`; max-pooling puro saturava em 1,00 com um único termo
   idêntico.
7. **`technical_parts()` contém só tecnologias, nunca `keywords`.** Com palavras-chave dentro,
   um professor de negócio ganhava "alta compatibilidade técnica" por compartilhar os termos
   "processos, indicadores". Há teste de regressão.
8. **BM25 saturado por termo, nunca normalizado pelo máximo do lote.** A normalização pelo
   máximo torna o score relativo ao conjunto recuperado: o melhor candidato sempre recebia
   crédito lexical total e o piso de relevância não conseguia rejeitá-lo.
9. **Retriever tem piso de score (0,20) + porta de termo discriminativo.** Sem os dois, o RAG
   devolvia sempre os `top_k` menos piores e o agente os apresentava como resposta.
   Calibrado em 27 consultas; ver a nota em `app/config.py`. **Recalibrar ao trocar o provider
   de embeddings.**
10. **Tudo que é exibido ao usuário ordena por CONTRIBUIÇÃO (score × peso), não por score
    bruto** (`matching/ranking.py::contributions_of`). Antes, a explicação destacava
    "compatibilidade metodológica (1,00)" numa configuração em que metodologia tem peso zero.
11. **`_timed` do orquestrador registra o estágio PÓS-execução.** Capturar antes registrava o
    estágio anterior e o histórico saía fora de ordem.
12. **O dataset de avaliação tem três tipos de expectativa** (`relevant_professor_ids`,
    `must_not_appear_professor_ids`, `expects_blocked`). A primeira versão punia o
    comportamento correto: excluir um professor sem vaga contava como erro de ranking.

---

## 9. Documentos gerados nesta sessão

| Arquivo | Conteúdo |
|---------|----------|
| `CONTEXTO_SESSAO_AGENTES.md` | este arquivo — contexto para retrieval |
| `AGENTES_IMPLEMENTACAO.md` | documentação completa da implementação dos agentes |
| `PENDENCIAS_ENDPOINTS_BACKEND.md` | pendências de endpoints para fornecer tools |
| `agent_lab/README.md` | guia de execução |
