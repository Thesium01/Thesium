# Banco de dados OrientAI

## Opção recomendada (Docker)

Na raiz do projeto:

```powershell
.\scripts\start-sql.ps1
# ou
docker compose up -d
```

A API aplica as **EF Core migrations** automaticamente no startup (`MigrateAsync`) e carrega o seed demo.

## Script SQL de referência

`OrientAI_Schema.sql` documenta o modelo. Em desenvolvimento use as migrations do projeto:

`src/OrientAI.Infrastructure/Persistence/Migrations/`

## Recriar banco limpo + massa demo

```powershell
.\scripts\drop-db.ps1
.\scripts\run-api.ps1
```

## Credenciais Docker padrão

- Host: `localhost,1433`
- User: `sa`
- Password: `${ORIENTAI_SQL_SA_PASSWORD}`
- Database: `OrientAI` (criado pela migration)
