# Massa de demonstração OrientAI

Seed automático em `DemoDataSeeder` (roda no startup da API se ainda não existir `aluno.ana@orientai.local`).

## O que é criado

| Área | Conteúdo |
|------|----------|
| Acadêmico | 6 áreas, 10 tecnologias, 3 cursos, 4 turmas, 5 linhas, 2 períodos (1 aberto + 1 encerrado) |
| Pessoas | 1 admin, 1 coord, 5 professores, 10 alunos (inclui temp e bloqueado) |
| Ciclo TCC | 4 grupos em estados diferentes |
| Match | Sugestões com notas parciais (aprovadas / pendentes / rejeitadas) |
| Operação | Notificações, auditoria, e-mails outbox, config pesos/IA/SMTP |

## Grupos (roteiro de teste)

1. **OrientAI — Match de Orientadores** — ciclo completo (proposta, match aprovado, alocação, comentários, documento).
2. **Portal de Monitoria Inteligente** — match **pendente** (coordenador aprova/rejeita na tela).
3. **Dashboard LGPD para IES** — proposta em rascunho + **convites pendentes** (login Felipe/Henrique).
4. **Chatbot de Atendimento ao Aluno** — só líder, sem proposta (empty states).

## Recriar seed

```powershell
docker exec orientai-sql /opt/mssql-tools18/bin/sqlcmd -S localhost -U sa -P "${ORIENTAI_SQL_SA_PASSWORD}" -C -Q "ALTER DATABASE OrientAI SET SINGLE_USER WITH ROLLBACK IMMEDIATE; DROP DATABASE OrientAI;"
dotnet run --project src/OrientAI.API
```
