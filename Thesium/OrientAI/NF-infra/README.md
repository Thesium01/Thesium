# Thesium — infraestrutura AWS (versão simplificada)

Sobe o **Angular** (subnet pública), a **API .NET**, o **SQL Server**, o **Ollama** e o **Qdrant** (subnets privadas).
O deploy é local: Terraform + Ansible. **Não usa GitHub Actions nem `git clone`.**

## O que mudou em relação à base Syntro

| Antes | Agora |
|-------|--------|
| 2 instâncias públicas + 2 APIs + Jupyter/Grafana | 1 frontend público |
| MySQL + ETL + banco flat | SQL Server 2022 |
| Java/Spring + imagens Docker Hub | ASP.NET 8 construído a partir deste repositório |
| Lambda, SNS, S3 data lake, SageMaker/SQS | Match por **embeddings + Qdrant** na VPC (LLM/OpenAI opcionais) |
| Workflows GitHub + clone de repos Askyu | `start.sh` / `deploy.sh` na máquina local |

```
Usuário
  → Internet Gateway
  → ALB
  → EC2 pública (Nginx + Angular)
       → EC2 privada API (:8080)
            → Ollama (:11434 só em localhost + rede Docker)
                 nomic-embed-text (ranking) + LLM opcional
            → Qdrant (:6333 só em localhost + rede Docker)
            → OpenAI (opcional, saída pelo NAT)
       → EC2 privada SQL Server (:1433)
```

As portas **11434** e **6333 nunca entram no security group**. A API fala com `ollama` e `qdrant` pela rede Docker `thesium-net`. Testes no laptop: `./tunnel-ollama.sh` (encaminha as duas).

## Pré-requisitos

- Terraform >= 1.6, Ansible, AWS CLI, Node.js 20, npm
- Chaves em `~/.ssh/pbkey-ges` + `pbkey-ges.pub` e `~/.ssh/pvkey-ges` + `pvkey-ges.pub`
- Credenciais AWS em `~/.aws/credentials` (no Academy, com session token)

## Subir

```bash
cd NF-infra
chmod +x start.sh deploy.sh destroy.sh test_alb.sh swap-llm.sh tunnel-ollama.sh exemplo_poc.sh exemplo_chat.sh
./start.sh
```

`start.sh` faz: carrega `~/.config/orientai/qa.env` → `terraform apply` → `npm run build` do Angular → `ansible-playbook site.yaml`.

Sem `ORIENTAI_JWT_KEY` (mínimo 32) e `ORIENTAI_SQL_SA_PASSWORD` (mínimo 8) o playbook para antes de criar o container. Subir a API sem essas variáveis faz o processo morrer e o login responder 502.

Playbooks (ordem do `site.yaml`):

1. `deploy-config.yaml` — Docker em todos os hosts
2. `deploy-bd.yaml` — SQL Server
3. `deploy-llm.yaml` — Ollama na API privada + pull do LLM e de `nomic-embed-text`
4. `deploy-vector.yaml` — Qdrant (banco vetorial persistente)
5. `deploy-backend.yaml` — build da API neste repo e container na privada
6. `deploy-frontend.yaml` — copia o `dist` local e sobe Nginx

Reaplicar só a aplicação (infra já criada):

```bash
./deploy.sh
```

Iteração com a infra já no ar, sem compilar na `t3.medium`:

```bash
./deploy-rapido.sh --backend
./deploy-rapido.sh --frontend
./deploy-rapido.sh --chat
./deploy-rapido.sh --full    # fallback: deploy-backend.yaml (SDK na EC2)
```

O caminho rápido não roda Terraform, não recria SQL/Ollama/Qdrant e não baixa o SDK na API.

O primeiro `ollama pull` desce o GGUF pela NAT e pode levar vários minutos.

## POC — massa demo + match + agentes

Com a infra no ar:

```bash
./exemplo_poc.sh
```

O script:

1. Confere o `/health` no ALB
2. Entra como `coordenador@thesium.local` / `Coord@123`
3. Lista a massa seed (grupos, professores, painel)
4. Dispara o ranking **embeddings + Qdrant** no grupo `Portal de Monitoria Inteligente` (o que ainda não tem orientador)
5. Sobe o túnel Ollama/Qdrant e roda os agentes aluno / professor-via-aluno / coordenador contra a API real

Sem agentes (só o match na AWS):

```bash
./exemplo_poc.sh --skip-agents
./exemplo_poc.sh --group "Dashboard LGPD"
```

## Massa de temas (testes de Match)

Apaga grupos/propostas/matches, restaura vagas e cria os temas alinhados a cada professor, sem a etiqueta `[lote]` no nome:

```bash
./atualizar_massa.sh
./atualizar_massa.sh --list
./atualizar_massa.sh --keep          # só acrescenta
./atualizar_massa.sh --no-gerar      # sem disparar o ranking
```

## Chat conversacional

Sidecar Python pronto para anexar ao backend (`POST /v1/chat/turn`, espelhado em `/api/chat/mensagens`). Guardrails de escopo e injeção estão sempre ligados. A visualização simulada (passos + digitação) desliga com `CHAT_SIMULATED_RENDER=0`.

```bash
./exemplo_chat.sh          # sidecar local apontando para a API na AWS
./redeploy-chat.sh         # sobe só o sidecar + smoke dos cenários do chat
./redeploy-chat.sh --api   # sidecar + recria o container da API
```

O sidecar sobe na EC2 da API (`deploy-chat.yaml`, :8765 só no host). No site o chat fica em **Ciclo TCC → Match** via `/api/chat`. Iteração rápida (intenção, ranking, confirmação): `./redeploy-chat.sh`. API .NET e Angular continuam em `deploy-backend.yaml` / `deploy-frontend.yaml`.

## LLM

Tudo vive em `group_vars/all.yml`:

| Variável | Efeito |
|----------|--------|
| `llm_provider` | `deepseek` (default, V4.1-Flash), `ollama`, `openai` ou `heuristic` |
| `deepseek_model` | `deepseek-flash`. Chave: `DEEPSEEK_API_KEY` no ambiente, não no git |
| `ollama_model` | tool-calling local opcional, não o chat |
| `ollama_embed_model` | embeddings locais do ranking (`nomic-embed-text`) |
| `embedding_provider` | `ollama` (default), `voyage` ou `jina`. Chaves: `VOYAGE_API_KEY` e `JINA_API_KEY` |
| `matching_engine` | `embeddings` (default), `llm`, `heuristic` ou `auto` |

Default de interpretação na `t3.medium`: `deepseek-flash` (API). Ollama fica para
`nomic-embed-text`. Não aumente a instância para servir chat.
`ORIENTAI_SQL_SA_PASSWORD`, `ORIENTAI_JWT_KEY` e `DEEPSEEK_API_KEY` vêm do ambiente, não do git.

`./swap-llm.sh` troca só o modelo local de tool-calling e força `llm_provider=ollama`
naquela execução. Não é o caminho do chat.

```bash
./swap-llm.sh qwen2.5:1.5b
./swap-llm.sh llama3.2:1b
./swap-embedding.sh voyage
./swap-embedding.sh jina
./swap-embedding.sh ollama
```

Isso puxa o artefato (se ainda não estiver no volume) e recria só o container `backend-container` apontando `OpenAI__Model` / `OpenAI__BaseUrl` para o Ollama.

Catálogo útil em CPU, sem GPU:

| Modelo | RAM aprox. | Quando usar |
|--------|------------|-------------|
| `deepseek-flash` | API | interpretação, justificativa e chat (DeepSeek-V4.1-Flash) |
| `qwen2.5:1.5b` | ~1.0 GB | tool-calling local |
| `llama3.2:1b` | ~1.3 GB | tool-calling rápido |
| `phi3:mini` | ~2.2 GB | limite da t3.medium se alguém insistir em modelo local |
| `nomic-embed-text` | ~0.3 GB | embeddings do ranking |

O ranking do coordenador **não pede nota ao LLM**. Fluxo:

1. Filtro determinístico de elegíveis (vagas, status) na API
2. `nomic-embed-text` gera vetores do tema, das tecnologias e da experiência
3. Qdrant guarda os professores (coleção `matching_professors`, distância cosseno)
4. Busca ANN nas três dimensões → `MatchScoreCalculator` combina com área/vagas/carga
5. Se Ollama ou Qdrant falhar: heurística Jaccard (e LLM só se `matching_engine: llm` ou `auto`)

Para 3B local, a t3.medium não basta. O chat não precisa disso: a interpretação vai para a API.

Testar Ollama, Qdrant e o `agent_lab` a partir do laptop:

```bash
./tunnel-ollama.sh
# noutro terminal:
curl http://127.0.0.1:11434/api/tags
curl http://127.0.0.1:6333/readyz
export DEEPSEEK_API_KEY=...                 # nunca commitar
export AGENTLAB_LLM_PROVIDER=deepseek
export DEEPSEEK_MODEL=deepseek-flash
export AGENTLAB_OLLAMA_URL=http://127.0.0.1:11434
export AGENTLAB_EMBEDDING_PROVIDER=ollama
export AGENTLAB_VECTOR_DB=qdrant
export AGENTLAB_QDRANT_URL=http://127.0.0.1:6333
```

Voltar para OpenAI paga ou para a heurística local: `llm_provider: openai` (com chave) ou `heuristic` em `group_vars/all.yml` e `./deploy.sh`.

## URLs

| Recurso | Origem |
|---------|--------|
| App | `terraform output app_url` |
| Swagger | `http://<ALB>/swagger` |
| Health | `http://<ALB>/health` |
| Ollama | **não tem URL pública** — `./tunnel-ollama.sh` (porta 11434) |
| Qdrant | **não tem URL pública** — mesmo túnel (porta 6333) |

Login demo: `coordenador@thesium.local` / `Coord@123`

Se o `terraform apply` falhar porque o key pair `pbkey-ges` / `pvkey-ges` já existe na conta, importe:

```bash
terraform import module.keys.aws_key_pair.frontend pbkey-ges
terraform import module.keys.aws_key_pair.private pvkey-ges
```

O state antigo do Syntro foi movido para `.state-backup/` para não misturar com o Thesium.

## Derrubar

```bash
./destroy.sh
```
