# OrientAI ERP — Ondas implementadas

## Onda 1 — Shell comercial
- Sidebar + topbar + breadcrumb (`PageHeaderComponent`)
- Dark mode (`ThemeService`)
- DataTable compartilhada (paginação, empty, loading)
- Dashboards por perfil (`GET /api/dashboard/me`)

## Onda 2 — Cadastros mestres
- CRUDs: Cursos, Turmas, Períodos, Áreas, Tecnologias, Linhas de pesquisa
- Telas admin genéricas em `/cursos`, `/turmas`, `/periodos`, `/areas`, `/tecnologias-admin`, `/linhas`

## Onda 3 — Pessoas
- CRUD Usuários (criar, editar, ativar/desativar, bloquear, reset senha)
- Professores/Alunos no menu com DataTable
- Importação CSV de alunos (`POST /api/admin/alunos/importar-csv` + UI em Alunos)

## Onda 4 — Ciclo TCC
- Convites aceitar/recusar
- Comentários em propostas
- Listagem de documentos (API)

## Onda 5 — IA / Match
- Tela `/config-ia` para pesos e modelo
- `ConfiguracaoSistema` + seed de pesos
- `MatchScoreCalculator` aceita pesos dinâmicos

## Onda 6 — Operação
- Recuperar / redefinir / alterar senha
- Central de notificações
- Auditoria
- Outbox de e-mails
- Forçar troca de senha no login

## Como validar
1. `dotnet run --project src/OrientAI.API`
2. `npm.cmd start` em `client-front/orientai-web`
3. Login: `coordenador@thesium.local` / `Coord@123`
4. Navegue pelo menu lateral (Usuários, Cursos, Pesos IA, Auditoria, etc.)
