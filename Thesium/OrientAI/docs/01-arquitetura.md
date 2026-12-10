# OrientAI — Arquitetura de Software

## Visão geral

O **OrientAI** é uma plataforma acadêmica de match assistido por IA entre grupos de TCC e professores orientadores. A IA sugere; o coordenador decide.

**Stack:** ASP.NET Core 8, Entity Framework Core, SQL Server, Angular 20, JWT, Clean Architecture, Repository Pattern, CQRS (MediatR), FluentValidation, Swagger.

O default implantado ranqueia por embeddings no Ollama local (`nomic-embed-text`) consultados no Qdrant (`Matching:Engine` = `embeddings` em `appsettings.Production.json` e `matching_engine` em `NF-infra/group_vars/all.yml`). Um LLM fica opcional para texto; o provider concreto sai de `llm_provider` em `NF-infra/group_vars/all.yml` (Ollama na VPC, ou OpenAI se a chave estiver configurada). Com o motor em `embeddings`, falha do vetorial cai na heurística Jaccard (`CompositeMatchingService`).

## Diagrama de camadas

```
┌─────────────────────────────────────────────────────────┐
│  client-front/orientai-web (Angular 20 + Material)      │
│  Pages · Services · Guards · Interceptors · Models      │
└──────────────────────────┬──────────────────────────────┘
                           │ HTTPS + JWT Bearer
┌──────────────────────────▼──────────────────────────────┐
│  OrientAI.API                                           │
│  Controllers · Auth JWT · Swagger · CORS · Policies     │
└──────────────────────────┬──────────────────────────────┘
                           │
┌──────────────────────────▼──────────────────────────────┐
│  OrientAI.Application                                   │
│  Commands/Queries (MediatR) · DTOs · Validators ·       │
│  MatchScoreCalculator · Interfaces de serviços          │
└──────────────┬───────────────────────────┬──────────────┘
               │                           │
               ▼                           ▼
┌──────────────────────────┐  ┌───────────────────────────┐
│  OrientAI.Domain         │  │  OrientAI.Infrastructure  │
│  Entities · Enums ·      │  │  EF Core · Repositories · │
│  Repository interfaces   │  │  JWT · BCrypt · embeddings│
└──────────────────────────┘  └─────────────┬─────────────┘
                                            │
                                            ▼
                                   ┌────────────────┐
                                   │  SQL Server    │
                                   │  Qdrant        │
                                   └────────────────┘
```

## Infraestrutura AWS (NF-infra)

Versão simplificada: **1 frontend público**, **1 API privada**, **1 SQL Server privado**.
Sem Lambda, S3 data lake, ETL, Grafana ou GitHub Actions. O match de IA ranqueia por **embeddings no Qdrant** (default AWS). LLM/OpenAI ficam opcionais para texto; a heurística Jaccard é o fallback.

```
Usuário → IGW → ALB → EC2 pública (Nginx + Angular)
                         │
                         ├─→ EC2 privada :8080  Thesium API
                         │        ├─→ Ollama :11434 (localhost + Docker; nunca público)
                         │        │     nomic-embed-text → ranking
                         │        ├─→ Qdrant :6333 (localhost + Docker; nunca público)
                         │        └─→ OpenAI (opcional, NAT)
                         └─→ EC2 privada :1433  SQL Server
```

Playbooks: `deploy-config.yaml`, `deploy-bd.yaml`, `deploy-llm.yaml`, `deploy-vector.yaml`, `deploy-backend.yaml`, `deploy-frontend.yaml`.
Troca de modelo: `NF-infra/swap-llm.sh`. Como subir: [NF-infra/README.md](../NF-infra/README.md).

## Projetos da solution

| Projeto | Responsabilidade |
|---------|------------------|
| **OrientAI.Domain** | Entidades de negócio, enums, interfaces de repositório. Sem dependências externas. |
| **OrientAI.Application** | Casos de uso (CQRS via MediatR), DTOs, FluentValidation, cálculo ponderado do match, contratos de serviços (`IOpenAiMatchingService`, `ITokenService`). |
| **OrientAI.Infrastructure** | EF Core (`AppDbContext`), migrações, repositórios, JWT, BCrypt, cliente OpenAI, seed. |
| **OrientAI.API** | Host ASP.NET Core: controllers REST, autenticação, políticas de autorização, Swagger, DI. |
| **orientai-web** | SPA Angular 20 standalone com Angular Material. |

**Fluxo de dependências:** API → Application + Infrastructure; Infrastructure → Application → Domain.

## Fluxo da aplicação

1. **Aluno** registra-se, cria grupo e (opcionalmente) proposta formal.
2. **Professor** registra-se e atualiza perfil (áreas, tecnologias, vagas).
3. **Coordenador** gera sugestões de match para o grupo.
4. O serviço de matching obtém notas parciais por embeddings e calcula o score final ponderado. Sem vetorial, usa a heurística Jaccard.
5. Coordenador visualiza ranking, aprova ou rejeita.
6. Na aprovação: cria-se `Alocacao` + `HistoricoAlocacao` + `Notificacao`; decrementa vagas; grupo fica `Orientado`.

## Autenticação e autorização

- Usuário próprio (`Usuario`) com senha BCrypt (sem ASP.NET Identity).
- JWT Bearer com claims: `sub`, e-mail, nome, `perfil`/Role.
- Políticas: `Aluno`, `Professor`, `Coordenador` (Admin incluso em todas).

## Princípios

- Clean Architecture e SOLID.
- Controllers finos; regras de negócio em handlers e entidades.
- Repository + Unit of Work.
- CQRS quando o caso de uso justifica (comandos de escrita vs consultas).
- Validação com FluentValidation via pipeline MediatR.
