# OrientAI — Banco de Dados (SQL Server)

## Diagrama ER (conceitual)

```mermaid
erDiagram
    Usuarios ||--o| Alunos : "1:1"
    Usuarios ||--o| Professores : "1:1"
    Usuarios ||--o{ Notificacoes : "1:N"
    Periodos ||--o{ GruposTcc : "1:N"
    Alunos ||--o{ MembrosGrupo : "N:N"
    GruposTcc ||--o{ MembrosGrupo : "N:N"
    Alunos ||--o{ GruposTcc : "CriadoPor"
    Professores ||--o{ GruposTcc : "Orientador"
    GruposTcc ||--o{ Propostas : "1:N"
    AreasPesquisa ||--o{ Propostas : "AreaPrincipal"
    Professores ||--o{ Propostas : "Preferencia"
    Propostas ||--o{ PropostasTecnologias : "N:N"
    Tecnologias ||--o{ PropostasTecnologias : "N:N"
    Professores ||--o{ ProfessoresAreas : "N:N"
    AreasPesquisa ||--o{ ProfessoresAreas : "N:N"
    Professores ||--o{ ProfessoresTecnologias : "N:N"
    Tecnologias ||--o{ ProfessoresTecnologias : "N:N"
    GruposTcc ||--o{ SugestoesMatch : "1:N"
    Professores ||--o{ SugestoesMatch : "1:N"
    SugestoesMatch ||--o| DecisoesOrientacao : "1:1"
    GruposTcc ||--o| Alocacoes : "1:1"
    Professores ||--o{ Alocacoes : "1:N"
    SugestoesMatch ||--o| Alocacoes : "0..1"
    Alocacoes ||--o{ HistoricosAlocacao : "1:N"
```

## Mapeamento conceito → tabela

| Conceito | Tabela | PK |
|----------|--------|-----|
| Usuário | `Usuarios` | `Id` (uniqueidentifier) |
| Professor | `Professores` | `Id` |
| Aluno | `Alunos` | `Id` |
| Grupo | `GruposTcc` | `Id` |
| GrupoAluno | `MembrosGrupo` | `(GrupoTccId, AlunoId)` |
| Período | `Periodos` | `Id` |
| Proposta | `Propostas` | `Id` |
| Área | `AreasPesquisa` | `Id` |
| Tecnologia | `Tecnologias` | `Id` |
| ProfessorÁrea | `ProfessoresAreas` | `(ProfessorId, AreaPesquisaId)` |
| ProfessorTecnologia | `ProfessoresTecnologias` | `(ProfessorId, TecnologiaId)` |
| Match | `SugestoesMatch` | `Id` |
| Alocação | `Alocacoes` | `Id` |
| Histórico | `HistoricosAlocacao` | `Id` |
| Notificação | `Notificacoes` | `Id` |

## Cardinalidades e FKs principais

| Relação | Cardinalidade | FK |
|---------|---------------|-----|
| Usuario → Aluno/Professor | 1:1 | `UsuarioId` UNIQUE |
| Periodo → GruposTcc | 1:N | `PeriodoId` |
| Grupo ↔ Aluno | N:N | `MembrosGrupo` |
| Grupo → Orientador | N:1 | `OrientadorId` → Professores |
| Grupo → Propostas | 1:N | `GrupoTccId` |
| Professor ↔ Área/Tecnologia | N:N | tabelas de junção + `NivelConhecimento` (1–5) |
| Grupo → SugestoesMatch | 1:N | `GrupoTccId` |
| Sugestao → Decisao | 1:1 | `SugestaoMatchId` UNIQUE |
| Grupo → Alocacao | 1:1 | `GrupoTccId` UNIQUE |
| Alocacao → Historicos | 1:N | `AlocacaoId` |
| Usuario → Notificacoes | 1:N | `UsuarioId` |

## Constraints e índices

**Uniques:** `Usuarios.Email`, `Periodos.Nome`, `AreasPesquisa.Nome`, `Tecnologias.Nome`, `Alunos.UsuarioId`, `Professores.UsuarioId`, `Alocacoes.GrupoTccId`, `DecisoesOrientacao.SugestaoMatchId`, `(GrupoTccId, ProfessorId)` e `(GrupoTccId, Ranking)` em sugestões.

**Checks (script SQL):** `Score` ∈ [0,100]; `NivelConhecimento` ∈ [1,5].

**Índices:** `IX_GruposTcc_Periodo_Status`, `IX_SugestoesMatch_Grupo_Score`, `IX_Alocacoes_Professor_Status`, `IX_Notificacoes_Usuario_Lida`, `IX_Professores_AceitaOrientacao`.

Script de referência: [`database/OrientAI_Schema.sql`](../database/OrientAI_Schema.sql). Migrações EF em `src/OrientAI.Infrastructure/Persistence/Migrations/`.
