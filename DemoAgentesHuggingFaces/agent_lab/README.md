# agent_lab — Plataforma agêntica de matching Aluno ↔ Orientador

Stubs de cookbook arquivados em [`../_legacy/`](../_legacy/README.md). Os entrypoints suportados são `agent_lab/run_demo.py` e `agent_lab/run_chat.py`.

Implementação da especificação `arquitetura_agentes_matching_tcc.md` (60 seções), usando
`smolagents` e os padrões do [HF Agents Course — Unidade 2](https://huggingface.co/learn/agents-course/unit2/introduction)
e dos cookbooks [agents](https://huggingface.co/learn/cookbook/agents) e
[agent_rag](https://huggingface.co/learn/cookbook/agent_rag).

A documentação completa do que foi feito está em
[`../AGENTES_IMPLEMENTACAO.md`](../AGENTES_IMPLEMENTACAO.md).
As lacunas de backend estão em
[`../PENDENCIAS_ENDPOINTS_BACKEND.md`](../PENDENCIAS_ENDPOINTS_BACKEND.md).

---

## Regra que orienta todo o código

```
DETERMINISTIC FIRST → SEMANTIC SECOND → GENERATIVE LAST
```

1. Código filtra o impossível (elegibilidade, capacidade, agenda, curso).
2. Busca vetorial encontra o relevante.
3. Algoritmo calcula o ranking.
4. LLM interpreta e explica — nunca decide.
5. Guardrails validam.
6. Humano aprova o que é crítico.

---

## Execução

Tudo roda **offline por padrão**: fonte de dados mock, LLM determinístico, embeddings
TF-IDF locais. Não precisa de rede, API key nem Ollama.

```bash
cd DemoAgentesHuggingFaces

# demo completo dos três agentes (11 seções)
./venv/bin/python agent_lab/run_demo.py

# uma seção específica
./venv/bin/python agent_lab/run_demo.py --section matching
./venv/bin/python agent_lab/run_demo.py --section guardrails --section evaluation

# com os logs estruturados visíveis
./venv/bin/python agent_lab/run_demo.py --section matching --verbose

# testes
./venv/bin/python -m pytest agent_lab/tests -q
```

### Chat conversacional (sidecar)

Contrato `POST /v1/chat/turn` — o mesmo JSON que o backend .NET espera em `/api/chat/mensagens`.
No site OrientAI o chat fica em **Ciclo TCC → Match**. Troca de modelo: **Inteligência → Config. IA**.

```bash
pip install fastapi uvicorn
# na infra AWS:
cd Thesium/OrientAI/NF-infra && ./exemplo_chat.sh
```

Visualização simulada (passos + digitação): `CHAT_SIMULATED_RENDER=1` (default).
Arrancar na versão anexada: `CHAT_SIMULATED_RENDER=0` e `CHAT_SIMULATED_UI=0`.

Seções do demo: `health`, `visualize`, `student`, `professor`, `coordinator`, `matching`,
`allocation`, `guardrails`, `evaluation`, `langgraph`, `metrics`.

---

## Configuração

Todos os componentes são trocáveis por variável de ambiente, sem alterar código.

| Variável | Default | Efeito |
|---|---|---|
| `ORIENTAI_DATASOURCE` | `mock` | `api` liga o backend .NET real |
| `ORIENTAI_API_BASE_URL` | `http://localhost:5000/api` | base da API OrientAI |
| `ORIENTAI_API_TOKEN` | — | JWT do OrientAI |
| `AGENTLAB_LLM_PROVIDER` | `deterministic` | `deepseek` · `ollama` · `huggingface` · `bedrock` |
| `AGENTLAB_EMBEDDING_PROVIDER` | `tfidf` | `ollama` · `bedrock` |
| `AGENTLAB_AGENT_MODE` | `deterministic` | `llm` usa `smolagents.ToolCallingAgent` |
| `AGENTLAB_WEIGHTS_PROFILE` | `orientai` | `spec` · `semantic_only` |
| `AGENTLAB_RETRIEVAL_MIN_SCORE` | `0.20` | piso de relevância do RAG |

### Backend real

```bash
export ORIENTAI_DATASOURCE=api
export ORIENTAI_API_BASE_URL=http://localhost:5000/api
export ORIENTAI_API_TOKEN="$(curl -s -X POST http://localhost:5000/api/auth/login \
  -H 'Content-Type: application/json' \
  -d '{"email":"coord@exemplo.br","senha":"senha"}' | jq -r .token)"
```

### Interpretação (DeepSeek-V4.1-Flash)

Modelos locais de até 3B ficam no tier `tool-calling`. Chat, justificativa e texto livre
usam `deepseek-flash`. A chave não vai para o repositório: copie `.env.example` para `.env`.

```bash
export DEEPSEEK_API_KEY=...          # nunca commitar
export DEEPSEEK_MODEL=deepseek-flash
export AGENTLAB_LLM_PROVIDER=deepseek
export AGENTLAB_AGENT_MODE=llm
```

Thinking fica desligado nas chamadas de JSON. Embeddings continuam locais
(`nomic-embed-text` ou TF-IDF): a API Flash não substitui o ranking vetorial.
Com `AGENTLAB_ENVIRONMENT=prod`, provider `deterministic` recusa o boot.
Os testes unitários continuam offline.

### Modo LLM local (só tool-calling)

```bash
ollama serve                          # NUNCA exponha a porta 11434 publicamente
ollama pull qwen2.5:3b-instruct

export AGENTLAB_LLM_PROVIDER=ollama
export AGENTLAB_OLLAMA_MODEL=qwen2.5:3b-instruct
export AGENTLAB_AGENT_MODE=llm
./venv/bin/python agent_lab/run_demo.py --section student
```

Na AWS (Thesium `NF-infra`) o Ollama e o Qdrant já sobem na EC2 privada. No laptop:

```bash
cd Thesium/OrientAI/NF-infra
./tunnel-ollama.sh
export AGENTLAB_LLM_PROVIDER=ollama
export AGENTLAB_OLLAMA_URL=http://127.0.0.1:11434
export AGENTLAB_OLLAMA_MODEL=qwen2.5:1.5b   # ou o que ./swap-llm.sh ativou
export AGENTLAB_EMBEDDING_PROVIDER=ollama
export AGENTLAB_VECTOR_DB=qdrant
export AGENTLAB_QDRANT_URL=http://127.0.0.1:6333
```

### API HTTP (opcional)

```bash
./venv/bin/python -m pip install fastapi uvicorn
cd agent_lab && ../venv/bin/python -m uvicorn app.api:app --port 8000
```

---

## Estrutura

```
agent_lab/
├── app/
│   ├── config.py           Settings + pesos validados (soma == 1)
│   ├── runtime.py           composição: contexto, registry, agentes, orquestrador
│   ├── api.py               FastAPI opcional
│   ├── models/              contratos Pydantic
│   ├── services/            LLMProvider, EmbeddingProvider, cache, auditoria
│   ├── backends/            DataSource: mock | API OrientAI
│   ├── rag/                 chunking, metadata, ingestão, retriever híbrido
│   ├── matching/            elegibilidade, scoring, ranking, Hungarian
│   ├── guardrails/          input, autorização, regras de negócio, output
│   ├── tools/               registry com RBAC + 6 famílias de tools
│   ├── skills/              capacidades compostas
│   ├── agents/              aluno, professor, coordenador, matching, avaliação
│   ├── orchestrator/        estado, nós, grafo manual (→ LangGraph)
│   ├── smol/                ponte para smolagents
│   └── observability/       logging estruturado + métricas
├── config/weights.yaml
├── data/                    mocks, bases de conhecimento, dataset de avaliação
├── tests/                   179 testes em 6 arquivos
└── run_demo.py
```

47 tools registradas no total; cada papel vê apenas a sua allowlist (tabela abaixo).

---

## Os agentes

| Agente | Papel | Tools | Faz | Não faz |
|---|---|---:|---|---|
| `student_agent` | STUDENT | 26 | status do grupo, proposta, regras, recomendações, explicação, refinamento | aprovar, alterar professor, mexer no ranking |
| `professor_agent` | PROFESSOR | 31 | perfil, disponibilidade, orientações, grupos candidatos, regras | aprovar, mexer no ranking, ver outros professores |
| `coordinator_agent` | COORDINATOR | 45 | pendências, capacidade, gargalos, simulação, aprovação, métricas, auditoria | efetivar sem aprovação humana registrada |
| `matching_agent` | auxiliar | — | análise semântica estruturada pós-filtro | recalcular ranking, decidir |
| `evaluation_agent` | auxiliar | — | validar formato, groundedness, métricas | substituir guardrails |

Cada agente tem dois modos: `deterministic` (skills puras, zero token) e `llm`
(`ToolCallingAgent` com a allowlist exata do papel).

---

## Limitações conhecidas

1. **Embeddings.** `sentence-transformers`/`torch` não estão instalados, então o provider
   default é TF-IDF esparso com n-gramas de caractere, bigramas e um léxico de conceitos do
   domínio. Funciona, mas não tem a generalização de um modelo neural. Trocar para
   `AGENTLAB_EMBEDDING_PROVIDER=ollama` resolve sem alterar outra camada.
2. **Piso de relevância do RAG.** Calibrado em 27 consultas: 0 falso negativo, 1 falso
   positivo (uma pergunta fora de domínio cujo único termo presente no corpus é a palavra
   genérica "regras"). O agente sinaliza correspondência fraca nesse caso. Ver a nota de
   calibração em `app/config.py`.
3. **Vector store em memória.** Reindexado a cada inicialização. Para a POC é suficiente;
   a interface já isola a troca por Chroma/FAISS/pgvector.
4. **Orquestrador manual.** Proposital (espec. §54 etapa 8). `graph.to_langgraph_blueprint()`
   descreve a migração; os nós já têm assinatura compatível.
5. **Escrita no backend.** `approve_assignment` depende de uma sugestão previamente
   persistida pelo OrientAI, porque não existe endpoint de alocação direta. Ver pendência nº 5.
