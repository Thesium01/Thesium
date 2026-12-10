/*
================================================================================
  OrientAI — Schema SQL Server (alinhado ao projeto TCC / EF Core)
  Banco: OrientAI
  PKs: UNIQUEIDENTIFIER (Guid) — mesmo padrão do Domain EntityBase
================================================================================
  Mapeamento conceito → tabela EF:
    Usuario              → Usuarios
    Professor            → Professores
    Aluno                → Alunos
    Periodo              → Periodos
    Grupo                → GruposTcc
    GrupoAluno           → MembrosGrupo
    Area                 → AreasPesquisa
    Tecnologia           → Tecnologias
    Proposta             → Propostas
    ProfessorArea        → ProfessoresAreas
    ProfessorTecnologia  → ProfessoresTecnologias
    Match                → SugestoesMatch
    Alocacao             → Alocacoes (+ DecisoesOrientacao)
    Historico            → HistoricosAlocacao
    Notificacao          → Notificacoes
================================================================================
  Preferência: aplicar via EF migrations (dotnet ef database update).
  Este script é documentação / bootstrap manual equivalente.
================================================================================
*/

SET NOCOUNT ON;
SET XACT_ABORT ON;
GO

IF DB_ID(N'OrientAI') IS NULL
    CREATE DATABASE OrientAI;
GO

USE OrientAI;
GO

/* ---------- Catálogos e usuários ---------- */

IF OBJECT_ID(N'dbo.Usuarios', N'U') IS NULL
CREATE TABLE dbo.Usuarios
(
    Id            UNIQUEIDENTIFIER NOT NULL,
    Nome          NVARCHAR(150)    NOT NULL,
    Email         NVARCHAR(200)    NOT NULL,
    SenhaHash     NVARCHAR(200)    NOT NULL,
    Perfil        INT              NOT NULL, -- 1 Aluno 2 Professor 3 Coordenador 4 Admin
    Ativo         BIT              NOT NULL CONSTRAINT DF_Usuarios_Ativo DEFAULT (1),
    CriadoEm      DATETIME2        NOT NULL,
    AtualizadoEm  DATETIME2        NULL,
    CONSTRAINT PK_Usuarios PRIMARY KEY (Id),
    CONSTRAINT UQ_Usuarios_Email UNIQUE (Email)
);
GO

IF OBJECT_ID(N'dbo.Periodos', N'U') IS NULL
CREATE TABLE dbo.Periodos
(
    Id                 UNIQUEIDENTIFIER NOT NULL,
    Nome               NVARCHAR(100)    NOT NULL,
    DataInicio         DATE             NOT NULL,
    DataFimInscricao   DATE             NOT NULL,
    DataFim            DATE             NULL,
    Status             INT              NOT NULL, -- 1 Aberto 2 Encerrado
    CriadoEm           DATETIME2        NOT NULL,
    AtualizadoEm       DATETIME2        NULL,
    CONSTRAINT PK_Periodos PRIMARY KEY (Id),
    CONSTRAINT UQ_Periodos_Nome UNIQUE (Nome)
);
GO

IF OBJECT_ID(N'dbo.AreasPesquisa', N'U') IS NULL
CREATE TABLE dbo.AreasPesquisa
(
    Id            UNIQUEIDENTIFIER NOT NULL,
    Nome          NVARCHAR(150)    NOT NULL,
    Descricao     NVARCHAR(500)    NULL,
    Ativo         BIT              NOT NULL CONSTRAINT DF_Areas_Ativo DEFAULT (1),
    CriadoEm      DATETIME2        NOT NULL,
    AtualizadoEm  DATETIME2        NULL,
    CONSTRAINT PK_AreasPesquisa PRIMARY KEY (Id),
    CONSTRAINT UQ_AreasPesquisa_Nome UNIQUE (Nome)
);
GO

IF OBJECT_ID(N'dbo.Tecnologias', N'U') IS NULL
CREATE TABLE dbo.Tecnologias
(
    Id            UNIQUEIDENTIFIER NOT NULL,
    Nome          NVARCHAR(120)    NOT NULL,
    Categoria     NVARCHAR(80)     NULL,
    Ativo         BIT              NOT NULL CONSTRAINT DF_Tecnologias_Ativo DEFAULT (1),
    CriadoEm      DATETIME2        NOT NULL,
    AtualizadoEm  DATETIME2        NULL,
    CONSTRAINT PK_Tecnologias PRIMARY KEY (Id),
    CONSTRAINT UQ_Tecnologias_Nome UNIQUE (Nome)
);
GO

IF OBJECT_ID(N'dbo.Alunos', N'U') IS NULL
CREATE TABLE dbo.Alunos
(
    Id            UNIQUEIDENTIFIER NOT NULL,
    UsuarioId     UNIQUEIDENTIFIER NOT NULL,
    Matricula     NVARCHAR(50)     NULL,
    Curso         NVARCHAR(150)    NULL,
    Turma         NVARCHAR(50)     NULL,
    CriadoEm      DATETIME2        NOT NULL,
    AtualizadoEm  DATETIME2        NULL,
    CONSTRAINT PK_Alunos PRIMARY KEY (Id),
    CONSTRAINT UQ_Alunos_UsuarioId UNIQUE (UsuarioId),
    CONSTRAINT FK_Alunos_Usuarios FOREIGN KEY (UsuarioId) REFERENCES dbo.Usuarios (Id) ON DELETE CASCADE
);
GO

IF OBJECT_ID(N'dbo.Professores', N'U') IS NULL
CREATE TABLE dbo.Professores
(
    Id                UNIQUEIDENTIFIER NOT NULL,
    UsuarioId         UNIQUEIDENTIFIER NOT NULL,
    Biografia         NVARCHAR(2000)   NULL,
    PalavrasChave     NVARCHAR(500)    NULL,
    VagasDisponiveis  INT              NOT NULL,
    AceitaOrientacao  BIT              NOT NULL CONSTRAINT DF_Prof_Aceita DEFAULT (1),
    CriadoEm          DATETIME2        NOT NULL,
    AtualizadoEm      DATETIME2        NULL,
    CONSTRAINT PK_Professores PRIMARY KEY (Id),
    CONSTRAINT UQ_Professores_UsuarioId UNIQUE (UsuarioId),
    CONSTRAINT FK_Professores_Usuarios FOREIGN KEY (UsuarioId) REFERENCES dbo.Usuarios (Id) ON DELETE CASCADE
);
GO

/* ---------- Grupo / membros / proposta ---------- */

IF OBJECT_ID(N'dbo.GruposTcc', N'U') IS NULL
CREATE TABLE dbo.GruposTcc
(
    Id                UNIQUEIDENTIFIER NOT NULL,
    Titulo            NVARCHAR(200)    NOT NULL,
    Tema              NVARCHAR(300)    NOT NULL,
    Resumo            NVARCHAR(4000)   NOT NULL,
    PalavrasChave     NVARCHAR(500)    NULL,
    Status            INT              NOT NULL,
    PeriodoId         UNIQUEIDENTIFIER NULL,
    OrientadorId      UNIQUEIDENTIFIER NULL,
    CriadoPorAlunoId  UNIQUEIDENTIFIER NOT NULL,
    CriadoEm          DATETIME2        NOT NULL,
    AtualizadoEm      DATETIME2        NULL,
    CONSTRAINT PK_GruposTcc PRIMARY KEY (Id),
    CONSTRAINT FK_GruposTcc_Periodos FOREIGN KEY (PeriodoId) REFERENCES dbo.Periodos (Id),
    CONSTRAINT FK_GruposTcc_CriadoPor FOREIGN KEY (CriadoPorAlunoId) REFERENCES dbo.Alunos (Id),
    CONSTRAINT FK_GruposTcc_Orientador FOREIGN KEY (OrientadorId) REFERENCES dbo.Professores (Id)
);
GO

IF OBJECT_ID(N'dbo.MembrosGrupo', N'U') IS NULL
CREATE TABLE dbo.MembrosGrupo
(
    GrupoTccId     UNIQUEIDENTIFIER NOT NULL,
    AlunoId        UNIQUEIDENTIFIER NOT NULL,
    EhLider        BIT              NOT NULL,
    StatusConvite  INT              NOT NULL CONSTRAINT DF_Membros_Status DEFAULT (2), -- Aceito
    EntradaEm      DATETIME2        NOT NULL,
    DataResposta   DATETIME2        NULL,
    CONSTRAINT PK_MembrosGrupo PRIMARY KEY (GrupoTccId, AlunoId),
    CONSTRAINT FK_Membros_Grupo FOREIGN KEY (GrupoTccId) REFERENCES dbo.GruposTcc (Id) ON DELETE CASCADE,
    CONSTRAINT FK_Membros_Aluno FOREIGN KEY (AlunoId) REFERENCES dbo.Alunos (Id) ON DELETE CASCADE
);
GO

IF OBJECT_ID(N'dbo.Propostas', N'U') IS NULL
CREATE TABLE dbo.Propostas
(
    Id                      UNIQUEIDENTIFIER NOT NULL,
    GrupoTccId              UNIQUEIDENTIFIER NOT NULL,
    Titulo                  NVARCHAR(250)    NOT NULL,
    Problema                NVARCHAR(2000)   NOT NULL,
    Objetivo                NVARCHAR(2000)   NOT NULL,
    Resumo                  NVARCHAR(4000)   NOT NULL,
    AreaPrincipalId         UNIQUEIDENTIFIER NOT NULL,
    PreferenciaProfessorId  UNIQUEIDENTIFIER NULL,
    Status                  INT              NOT NULL,
    Versao                  INT              NOT NULL CONSTRAINT DF_Propostas_Versao DEFAULT (1),
    DataEnvio               DATETIME2        NULL,
    CriadoEm                DATETIME2        NOT NULL,
    AtualizadoEm            DATETIME2        NULL,
    CONSTRAINT PK_Propostas PRIMARY KEY (Id),
    CONSTRAINT FK_Propostas_Grupo FOREIGN KEY (GrupoTccId) REFERENCES dbo.GruposTcc (Id) ON DELETE CASCADE,
    CONSTRAINT FK_Propostas_Area FOREIGN KEY (AreaPrincipalId) REFERENCES dbo.AreasPesquisa (Id),
    CONSTRAINT FK_Propostas_PrefProf FOREIGN KEY (PreferenciaProfessorId) REFERENCES dbo.Professores (Id)
);
GO

IF OBJECT_ID(N'dbo.PropostasTecnologias', N'U') IS NULL
CREATE TABLE dbo.PropostasTecnologias
(
    PropostaId    UNIQUEIDENTIFIER NOT NULL,
    TecnologiaId  UNIQUEIDENTIFIER NOT NULL,
    CONSTRAINT PK_PropostasTecnologias PRIMARY KEY (PropostaId, TecnologiaId),
    CONSTRAINT FK_PropTec_Proposta FOREIGN KEY (PropostaId) REFERENCES dbo.Propostas (Id) ON DELETE CASCADE,
    CONSTRAINT FK_PropTec_Tecnologia FOREIGN KEY (TecnologiaId) REFERENCES dbo.Tecnologias (Id) ON DELETE CASCADE
);
GO

/* ---------- Competências ---------- */

IF OBJECT_ID(N'dbo.ProfessoresAreas', N'U') IS NULL
CREATE TABLE dbo.ProfessoresAreas
(
    ProfessorId         UNIQUEIDENTIFIER NOT NULL,
    AreaPesquisaId      UNIQUEIDENTIFIER NOT NULL,
    NivelConhecimento   TINYINT          NOT NULL CONSTRAINT DF_ProfArea_Nivel DEFAULT (3),
    CONSTRAINT PK_ProfessoresAreas PRIMARY KEY (ProfessorId, AreaPesquisaId),
    CONSTRAINT CK_ProfArea_Nivel CHECK (NivelConhecimento BETWEEN 1 AND 5),
    CONSTRAINT FK_ProfArea_Prof FOREIGN KEY (ProfessorId) REFERENCES dbo.Professores (Id) ON DELETE CASCADE,
    CONSTRAINT FK_ProfArea_Area FOREIGN KEY (AreaPesquisaId) REFERENCES dbo.AreasPesquisa (Id) ON DELETE CASCADE
);
GO

IF OBJECT_ID(N'dbo.ProfessoresTecnologias', N'U') IS NULL
CREATE TABLE dbo.ProfessoresTecnologias
(
    ProfessorId         UNIQUEIDENTIFIER NOT NULL,
    TecnologiaId        UNIQUEIDENTIFIER NOT NULL,
    NivelConhecimento   TINYINT          NOT NULL CONSTRAINT DF_ProfTec_Nivel DEFAULT (3),
    CONSTRAINT PK_ProfessoresTecnologias PRIMARY KEY (ProfessorId, TecnologiaId),
    CONSTRAINT CK_ProfTec_Nivel CHECK (NivelConhecimento BETWEEN 1 AND 5),
    CONSTRAINT FK_ProfTec_Prof FOREIGN KEY (ProfessorId) REFERENCES dbo.Professores (Id) ON DELETE CASCADE,
    CONSTRAINT FK_ProfTec_Tec FOREIGN KEY (TecnologiaId) REFERENCES dbo.Tecnologias (Id) ON DELETE CASCADE
);
GO

/* ---------- Match / decisão / alocação ---------- */

IF OBJECT_ID(N'dbo.SugestoesMatch', N'U') IS NULL
CREATE TABLE dbo.SugestoesMatch
(
    Id                   UNIQUEIDENTIFIER NOT NULL,
    GrupoTccId           UNIQUEIDENTIFIER NOT NULL,
    ProfessorId          UNIQUEIDENTIFIER NOT NULL,
    Score                DECIMAL(5,2)     NOT NULL,
    Ranking              INT              NOT NULL,
    JustificativaIa      NVARCHAR(2000)   NOT NULL,
    NotasParciaisJson    NVARCHAR(MAX)    NULL,
    Status               INT              NOT NULL,
    GeradoPorUsuarioId   UNIQUEIDENTIFIER NOT NULL,
    CriadoEm             DATETIME2        NOT NULL,
    AtualizadoEm         DATETIME2        NULL,
    CONSTRAINT PK_SugestoesMatch PRIMARY KEY (Id),
    CONSTRAINT UQ_Sugestoes_Grupo_Prof UNIQUE (GrupoTccId, ProfessorId),
    CONSTRAINT UQ_Sugestoes_Grupo_Rank UNIQUE (GrupoTccId, Ranking),
    CONSTRAINT CK_Sugestoes_Score CHECK (Score >= 0 AND Score <= 100),
    CONSTRAINT FK_Sugestoes_Grupo FOREIGN KEY (GrupoTccId) REFERENCES dbo.GruposTcc (Id) ON DELETE CASCADE,
    CONSTRAINT FK_Sugestoes_Prof FOREIGN KEY (ProfessorId) REFERENCES dbo.Professores (Id) ON DELETE CASCADE
);
GO

IF OBJECT_ID(N'dbo.DecisoesOrientacao', N'U') IS NULL
CREATE TABLE dbo.DecisoesOrientacao
(
    Id                     UNIQUEIDENTIFIER NOT NULL,
    SugestaoMatchId        UNIQUEIDENTIFIER NOT NULL,
    CoordenadorUsuarioId   UNIQUEIDENTIFIER NOT NULL,
    Tipo                   INT              NOT NULL,
    Observacao             NVARCHAR(1000)   NULL,
    DecididoEm             DATETIME2        NOT NULL,
    CriadoEm               DATETIME2        NOT NULL,
    AtualizadoEm           DATETIME2        NULL,
    CONSTRAINT PK_DecisoesOrientacao PRIMARY KEY (Id),
    CONSTRAINT UQ_Decisoes_Sugestao UNIQUE (SugestaoMatchId),
    CONSTRAINT FK_Decisoes_Sugestao FOREIGN KEY (SugestaoMatchId) REFERENCES dbo.SugestoesMatch (Id) ON DELETE CASCADE
);
GO

IF OBJECT_ID(N'dbo.Alocacoes', N'U') IS NULL
CREATE TABLE dbo.Alocacoes
(
    Id                     UNIQUEIDENTIFIER NOT NULL,
    GrupoTccId             UNIQUEIDENTIFIER NOT NULL,
    ProfessorId            UNIQUEIDENTIFIER NOT NULL,
    SugestaoMatchId        UNIQUEIDENTIFIER NULL,
    AprovadoPorUsuarioId   UNIQUEIDENTIFIER NOT NULL,
    Status                 INT              NOT NULL,
    Justificativa          NVARCHAR(2000)   NULL,
    UltrapassouLimite      BIT              NOT NULL CONSTRAINT DF_Aloc_Limite DEFAULT (0),
    DataAprovacao          DATETIME2        NULL,
    CriadoEm               DATETIME2        NOT NULL,
    AtualizadoEm           DATETIME2        NULL,
    CONSTRAINT PK_Alocacoes PRIMARY KEY (Id),
    CONSTRAINT UQ_Alocacoes_Grupo UNIQUE (GrupoTccId),
    CONSTRAINT FK_Aloc_Grupo FOREIGN KEY (GrupoTccId) REFERENCES dbo.GruposTcc (Id),
    CONSTRAINT FK_Aloc_Prof FOREIGN KEY (ProfessorId) REFERENCES dbo.Professores (Id),
    CONSTRAINT FK_Aloc_Sugestao FOREIGN KEY (SugestaoMatchId) REFERENCES dbo.SugestoesMatch (Id),
    CONSTRAINT FK_Aloc_Aprovador FOREIGN KEY (AprovadoPorUsuarioId) REFERENCES dbo.Usuarios (Id)
);
GO

IF OBJECT_ID(N'dbo.HistoricosAlocacao', N'U') IS NULL
CREATE TABLE dbo.HistoricosAlocacao
(
    Id                    UNIQUEIDENTIFIER NOT NULL,
    AlocacaoId            UNIQUEIDENTIFIER NOT NULL,
    ProfessorAnteriorId   UNIQUEIDENTIFIER NULL,
    ProfessorNovoId       UNIQUEIDENTIFIER NOT NULL,
    UsuarioId             UNIQUEIDENTIFIER NOT NULL,
    Motivo                NVARCHAR(2000)   NOT NULL,
    StatusAnterior        NVARCHAR(20)     NULL,
    StatusNovo            NVARCHAR(20)     NULL,
    DataAlteracao         DATETIME2        NOT NULL,
    CriadoEm              DATETIME2        NOT NULL,
    AtualizadoEm          DATETIME2        NULL,
    CONSTRAINT PK_HistoricosAlocacao PRIMARY KEY (Id),
    CONSTRAINT FK_Hist_Aloc FOREIGN KEY (AlocacaoId) REFERENCES dbo.Alocacoes (Id) ON DELETE CASCADE,
    CONSTRAINT FK_Hist_ProfAnt FOREIGN KEY (ProfessorAnteriorId) REFERENCES dbo.Professores (Id),
    CONSTRAINT FK_Hist_ProfNovo FOREIGN KEY (ProfessorNovoId) REFERENCES dbo.Professores (Id),
    CONSTRAINT FK_Hist_Usuario FOREIGN KEY (UsuarioId) REFERENCES dbo.Usuarios (Id)
);
GO

IF OBJECT_ID(N'dbo.Notificacoes', N'U') IS NULL
CREATE TABLE dbo.Notificacoes
(
    Id              UNIQUEIDENTIFIER NOT NULL,
    UsuarioId       UNIQUEIDENTIFIER NOT NULL,
    Titulo          NVARCHAR(200)    NOT NULL,
    Mensagem        NVARCHAR(2000)   NOT NULL,
    Tipo            INT              NOT NULL,
    Lida            BIT              NOT NULL CONSTRAINT DF_Notif_Lida DEFAULT (0),
    ReferenciaTipo  NVARCHAR(40)     NULL,
    ReferenciaId    UNIQUEIDENTIFIER NULL,
    DataLeitura     DATETIME2        NULL,
    CriadoEm        DATETIME2        NOT NULL,
    AtualizadoEm    DATETIME2        NULL,
    CONSTRAINT PK_Notificacoes PRIMARY KEY (Id),
    CONSTRAINT FK_Notif_Usuario FOREIGN KEY (UsuarioId) REFERENCES dbo.Usuarios (Id) ON DELETE CASCADE
);
GO

/* ---------- Índices ---------- */

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_Periodos_Status')
    CREATE INDEX IX_Periodos_Status ON dbo.Periodos (Status);
GO

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_Alunos_Matricula' )
    CREATE UNIQUE INDEX IX_Alunos_Matricula ON dbo.Alunos (Matricula) WHERE Matricula IS NOT NULL;
GO

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_Professores_AceitaOrientacao')
    CREATE INDEX IX_Professores_AceitaOrientacao ON dbo.Professores (AceitaOrientacao);
GO

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_GruposTcc_Periodo_Status')
    CREATE INDEX IX_GruposTcc_Periodo_Status ON dbo.GruposTcc (PeriodoId, Status);
GO

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'UX_MembrosGrupo_Aluno_Aceito')
    CREATE UNIQUE INDEX UX_MembrosGrupo_Aluno_Aceito ON dbo.MembrosGrupo (AlunoId) WHERE StatusConvite = 2;
GO

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_Propostas_Grupo_Status')
    CREATE INDEX IX_Propostas_Grupo_Status ON dbo.Propostas (GrupoTccId, Status);
GO

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_SugestoesMatch_Grupo_Score')
    CREATE INDEX IX_SugestoesMatch_Grupo_Score ON dbo.SugestoesMatch (GrupoTccId, Score);
GO

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_Alocacoes_Professor_Status')
    CREATE INDEX IX_Alocacoes_Professor_Status ON dbo.Alocacoes (ProfessorId, Status);
GO

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'UX_Alocacoes_SugestaoMatchId')
    CREATE UNIQUE INDEX UX_Alocacoes_SugestaoMatchId ON dbo.Alocacoes (SugestaoMatchId) WHERE SugestaoMatchId IS NOT NULL;
GO

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_Historicos_Alocacao_Data')
    CREATE INDEX IX_Historicos_Alocacao_Data ON dbo.HistoricosAlocacao (AlocacaoId, DataAlteracao);
GO

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_Notificacoes_Usuario_Lida')
    CREATE INDEX IX_Notificacoes_Usuario_Lida ON dbo.Notificacoes (UsuarioId, Lida, CriadoEm);
GO

PRINT N'Schema OrientAI (TCC/EF) criado.';
GO
