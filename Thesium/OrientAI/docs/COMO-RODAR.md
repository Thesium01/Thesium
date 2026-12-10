# OrientAI — Onde está cada coisa e como rodar

A raiz do produto, a partir da raiz deste repositório, é `Thesium/OrientAI`. Os comandos abaixo usam esse caminho.

Infra AWS (Terraform + Ansible): `Thesium/OrientAI/NF-infra`. Scripts locais de Windows ficam em `Thesium/OrientAI/scripts/`.

---

## Mapa das pastas

```
Thesium/OrientAI/
├── OrientAI.sln
├── NF-infra/                 ← AWS (Terraform + playbooks YAML)
├── docs/
├── database/
├── scripts/                  ← setup.ps1, run-api.ps1, run-web.ps1
├── src/                      ← BACKEND (.NET 8)
└── client-front/
    └── orientai-web/         ← FRONTEND (Angular 20)
```

| O que você quer | Onde abrir |
|-----------------|------------|
| Rodar a API | `Thesium/OrientAI/src/OrientAI.API` |
| Código das telas Angular | `Thesium/OrientAI/client-front/orientai-web/src/app/features` |
| Documentação do produto | `Thesium/OrientAI/docs/` |
| Script do banco | `Thesium/OrientAI/database/OrientAI_Schema.sql` |
| Connection string / JWT / motores de match | `Thesium/OrientAI/src/OrientAI.API/appsettings.json` |
| Playbooks e `group_vars` | `Thesium/OrientAI/NF-infra/` |

---

## Pré-requisitos

1. **.NET 8 SDK** — [https://dotnet.microsoft.com/download](https://dotnet.microsoft.com/download)
2. **SQL Server** (LocalDB, Docker ou instância local) — ajuste a connection string na máquina local
3. **Node.js 20+** e npm — [https://nodejs.org](https://nodejs.org)
4. **Ranking:** embeddings no Ollama local (`nomic-embed-text`) e Qdrant. Na AWS o motor padrão é `embeddings` (`Thesium/OrientAI/NF-infra/group_vars/all.yml`). **Chat e interpretação** usam por padrão uma API gerenciada (DeepSeek). Os testes unitários do `agent_lab` permanecem determinísticos e não chamam essa API.

---

## 1) Configurar o banco

A connection string fica em `Thesium/OrientAI/src/OrientAI.API/appsettings.json` (`ConnectionStrings:DefaultConnection`). Senha do SQL e chave JWT não estão no repositório: defina `ORIENTAI_SQL_SA_PASSWORD` e `Jwt__Key` (mínimo 32 caracteres) no ambiente da máquina.

Na primeira execução da API, as **migrations** e o **seed** rodam automaticamente (cria tabelas + usuário coordenador).

---

## 2) Rodar o Backend (API)

Na raiz do repositório:

```bash
cd Thesium/OrientAI
dotnet restore OrientAI.sln
dotnet run --project src/OrientAI.API
```

No Windows, a partir de `Thesium/OrientAI`, os atalhos `scripts/run-api.ps1` e `scripts/run-web.ps1` sobem os mesmos processos.

### URLs do backend

| Recurso | Endereço |
|---------|----------|
| **API (usar esta)** | http://localhost:5049 |
| API HTTPS | https://localhost:7043 (pode falhar sem certificado confiado) |
| **Swagger** | http://localhost:5049/swagger |

Base da API usada pelo Angular: `http://localhost:5049/api`

### Personas de demonstração

Na primeira execução a API aplica migrations e o seed local (grupos, propostas, matches, notificações, auditoria).

Personas de demo existem no seed local e não devem ser reutilizadas fora da máquina de desenvolvimento.

Para **recriar a massa do zero**, apague o banco `OrientAI` na instância local e suba a API de novo.

---

## 3) Rodar o Frontend (Angular)

Em **outro** terminal (deixe a API rodando), a partir da raiz do repositório:

```bash
cd Thesium/OrientAI/client-front/orientai-web
npm install
npm start
```

> **Windows / PowerShell:** se aparecer erro de *execução de scripts desabilitada* no `npm`, use `npm.cmd` ou rode:
> `Set-ExecutionPolicy -Scope CurrentUser RemoteSigned`

### URL do frontend

| Recurso | Endereço |
|---------|----------|
| **Aplicação** | http://localhost:4200 |

Abra no navegador: **http://localhost:4200**

Como coordenador, o destino é o **Painel do Coordenador** (`/coordenador`).

Se a API estiver em outra URL, edite:

`Thesium/OrientAI/client-front/orientai-web/src/environments/environment.ts`

```ts
apiUrl: 'http://localhost:5049/api'
```

---

## 4) Como acessar cada tela

Com o frontend no ar (`http://localhost:4200`):

| Tela | URL | Quem acessa |
|------|-----|-------------|
| Login | `/login` | todos |
| Painel geral | `/dashboard` | autenticado |
| **Dashboard Coordenador** | `/coordenador` | Coordenador / Admin |
| Grupos | `/grupos` | autenticado |
| Detalhe do grupo | `/grupos/{id}` | autenticado |
| Proposta | `/grupos/{id}/proposta` | Aluno (editar) / todos (ver) |
| Professores | `/professores` | autenticado |
| Perfil do professor | `/professores/me` | Professor |
| Alunos | `/alunos` | Coordenador |
| Resultado do Match | `/matches/{grupoId}` | Coordenador |
| Configurações | `/configuracoes` | autenticado |

---

## 5) Ordem recomendada de uso (demo)

1. Suba a **API**, depois o **Angular**.
2. Entre com uma persona do seed local.
3. (Opcional) Cadastre aluno/professor via `POST /api/auth/register` no Swagger.
4. Aluno cria grupo em **Grupos**.
5. Professor atualiza perfil em **Meu perfil**.
6. Coordenador abre o grupo → **Match** → **Gerar sugestões** → **Aprovar**.
7. Veja o resumo em **Coordenador**.

---

## 6) Problemas comuns

| Problema | O que fazer |
|----------|-------------|
| Erro de conexão com SQL | Ajuste `ConnectionStrings` em `appsettings.json` e confirme que o SQL está ligado |
| Falha ao autenticar no login | Confirme a API em http://localhost:5049/swagger e que `environment.ts` usa `http://localhost:5049/api` (não HTTPS) |
| Angular não chama a API | Confirme `environment.ts` e que a API está em `http://localhost:5049` |
| Certificado HTTPS do .NET | Aceite o certificado de desenvolvimento (`dotnet dev-certs https --trust`) |
| `npm` não encontrado | Reabra o terminal após instalar o Node |
| Erro *execução de scripts foi desabilitada* (`npm.ps1`) | Use `npm.cmd` em vez de `npm`, ou rode: `Set-ExecutionPolicy -Scope CurrentUser RemoteSigned` |
| Match sem embeddings | Confira `Embeddings:Provider` em `appsettings.json`. `ollama` usa o Ollama local; `voyage` e `jina` exigem `VOYAGE_API_KEY` ou `JINA_API_KEY`. Com `Matching:Engine` = `embeddings`, a falha do vetorial cai na heurística Jaccard. A API DeepSeek não substitui o embedding |

---

## Deploy rápido na AWS (sem recompilar na EC2)

O caminho completo (`NF-infra/start.sh` / `deploy.sh`) sobe Docker, SQL, Ollama, Qdrant, API e Nginx. Para uma alteração de código com a infra já no ar:

```bash
cd Thesium/OrientAI/NF-infra
./deploy-rapido.sh --backend    # publish no laptop + imagem aspnet; não toca SQL/Ollama/Qdrant
./deploy-rapido.sh --frontend   # troca só os arquivos estáticos
./deploy-rapido.sh --chat       # sidecar, sem recriar a API
./deploy-rapido.sh --full       # fallback: o playbook antigo compila o SDK na EC2
```

`ORIENTAI_SQL_SA_PASSWORD` e `ORIENTAI_JWT_KEY` precisam estar no ambiente (ou em `~/.config/orientai/qa.env`, fora do git). Sem SDK local, instale o .NET 8 em `~/.dotnet` ou use `--full`.

## Resumo rápido

```bash
# Terminal 1 — API
cd Thesium/OrientAI
dotnet run --project src/OrientAI.API
# → http://localhost:5049/swagger

# Terminal 2 — Angular
cd Thesium/OrientAI/client-front/orientai-web
npm install
npm start
# → http://localhost:4200
```
