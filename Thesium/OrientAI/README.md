# OrientAI

ERP acadêmico de gestão de TCC com matching assistido por IA.
A IA sugere; o coordenador decide.

## Conteúdo deste repositório

```
OrientAI/
├── OrientAI.sln                 # Solution .NET 8
├── docker-compose.yml           # SQL Server 2022 (local)
├── NF-infra/                    # AWS: Terraform + Ansible (YAML)
├── scripts/                     # Setup e execução local
│   ├── setup.ps1                # SQL + restore + npm install
│   ├── start-sql.ps1
│   ├── drop-db.ps1              # Recria banco + seed na próxima API
│   ├── run-api.ps1
│   └── run-web.ps1
├── src/                         # Backend Clean Architecture
│   ├── OrientAI.API/
│   ├── OrientAI.Application/
│   ├── OrientAI.Domain/
│   └── OrientAI.Infrastructure/
├── client-front/
│   └── orientai-web/            # Frontend Angular 20 + Material
├── database/
│   └── OrientAI_Schema.sql      # Script de referência do schema
└── docs/                        # Documentação do TCC / produto
```

## Pré-requisitos

- [.NET 8 SDK](https://dotnet.microsoft.com/download)
- [Docker Desktop](https://www.docker.com/products/docker-desktop/) (SQL Server)
- [Node.js 20+ LTS](https://nodejs.org/)
- (Opcional) chave OpenAI em `src/OrientAI.API/appsettings.json`

## Subir do zero (Windows)

```powershell
cd OrientAI
.\scripts\setup.ps1
```

Depois, em **dois terminais**:

```powershell
.\scripts\run-api.ps1
.\scripts\run-web.ps1
```

| Recurso | URL |
|---------|-----|
| API / Swagger | http://localhost:5049/swagger |
| Frontend | http://localhost:4200 |

Na primeira execução a API aplica **migrations** e a **massa demo**.

## Logins demo

| Perfil | E-mail | Senha |
|--------|--------|-------|
| Coordenador | `coordenador@thesium.local` | `Coord@123` |
| Admin | `admin@orientai.local` | `Admin@123` |
| Professor | `prof.ana@orientai.local` | `Prof@123` |
| Aluno | `aluno.ana@orientai.local` | `Aluno@123` |

Mais contas: `docs/MASSA-DEMO.md`.

## Connection string padrão

`src/OrientAI.API/appsettings.json`:

```
Server=localhost,1433;Database=OrientAI;User Id=sa;Password=${ORIENTAI_SQL_SA_PASSWORD};TrustServerCertificate=True;MultipleActiveResultSets=true
```

## Documentação

| Doc | Conteúdo |
|-----|----------|
| [COMO-RODAR](docs/COMO-RODAR.md) | Passo a passo detalhado |
| [MASSA-DEMO](docs/MASSA-DEMO.md) | Seed e roteiro de teste |
| [ERP-ONDAS](docs/ERP-ONDAS.md) | Ondas do produto |
| [01–07](docs/) | Arquitetura, BD, API, telas, IA |
| [NF-infra](NF-infra/README.md) | AWS simplificada (Terraform + Ansible YAML) |

## Git

```powershell
cd OrientAI
git init
git add .
git commit -m "Initial commit: OrientAI ERP completo"
git remote add origin <URL-DO-SEU-REPO>
git push -u origin main
```
