using System;
using Microsoft.EntityFrameworkCore.Migrations;

#nullable disable

namespace OrientAI.Infrastructure.Persistence.Migrations
{
    /// <inheritdoc />
    public partial class ExpandModeloCompleto : Migration
    {
        /// <inheritdoc />
        protected override void Up(MigrationBuilder migrationBuilder)
        {
            migrationBuilder.DropIndex(
                name: "IX_SugestoesMatch_GrupoTccId",
                table: "SugestoesMatch");

            migrationBuilder.DropIndex(
                name: "IX_MembrosGrupo_AlunoId",
                table: "MembrosGrupo");

            migrationBuilder.AddColumn<string>(
                name: "NotasParciaisJson",
                table: "SugestoesMatch",
                type: "nvarchar(max)",
                nullable: true);

            migrationBuilder.AddColumn<byte>(
                name: "NivelConhecimento",
                table: "ProfessoresAreas",
                type: "tinyint",
                nullable: false,
                defaultValue: (byte)3);

            migrationBuilder.AddColumn<DateTime>(
                name: "DataResposta",
                table: "MembrosGrupo",
                type: "datetime2",
                nullable: true);

            migrationBuilder.AddColumn<int>(
                name: "StatusConvite",
                table: "MembrosGrupo",
                type: "int",
                nullable: false,
                defaultValue: 0);

            migrationBuilder.AddColumn<Guid>(
                name: "PeriodoId",
                table: "GruposTcc",
                type: "uniqueidentifier",
                nullable: true);

            migrationBuilder.AddColumn<bool>(
                name: "Ativo",
                table: "AreasPesquisa",
                type: "bit",
                nullable: false,
                defaultValue: false);

            migrationBuilder.AddColumn<string>(
                name: "Turma",
                table: "Alunos",
                type: "nvarchar(50)",
                maxLength: 50,
                nullable: true);

            migrationBuilder.CreateTable(
                name: "Alocacoes",
                columns: table => new
                {
                    Id = table.Column<Guid>(type: "uniqueidentifier", nullable: false),
                    GrupoTccId = table.Column<Guid>(type: "uniqueidentifier", nullable: false),
                    ProfessorId = table.Column<Guid>(type: "uniqueidentifier", nullable: false),
                    SugestaoMatchId = table.Column<Guid>(type: "uniqueidentifier", nullable: true),
                    AprovadoPorUsuarioId = table.Column<Guid>(type: "uniqueidentifier", nullable: false),
                    Status = table.Column<int>(type: "int", nullable: false),
                    Justificativa = table.Column<string>(type: "nvarchar(2000)", maxLength: 2000, nullable: true),
                    UltrapassouLimite = table.Column<bool>(type: "bit", nullable: false),
                    DataAprovacao = table.Column<DateTime>(type: "datetime2", nullable: true),
                    CriadoEm = table.Column<DateTime>(type: "datetime2", nullable: false),
                    AtualizadoEm = table.Column<DateTime>(type: "datetime2", nullable: true)
                },
                constraints: table =>
                {
                    table.PrimaryKey("PK_Alocacoes", x => x.Id);
                    table.ForeignKey(
                        name: "FK_Alocacoes_GruposTcc_GrupoTccId",
                        column: x => x.GrupoTccId,
                        principalTable: "GruposTcc",
                        principalColumn: "Id",
                        onDelete: ReferentialAction.Restrict);
                    table.ForeignKey(
                        name: "FK_Alocacoes_Professores_ProfessorId",
                        column: x => x.ProfessorId,
                        principalTable: "Professores",
                        principalColumn: "Id",
                        onDelete: ReferentialAction.Restrict);
                    table.ForeignKey(
                        name: "FK_Alocacoes_SugestoesMatch_SugestaoMatchId",
                        column: x => x.SugestaoMatchId,
                        principalTable: "SugestoesMatch",
                        principalColumn: "Id",
                        onDelete: ReferentialAction.NoAction);
                    table.ForeignKey(
                        name: "FK_Alocacoes_Usuarios_AprovadoPorUsuarioId",
                        column: x => x.AprovadoPorUsuarioId,
                        principalTable: "Usuarios",
                        principalColumn: "Id",
                        onDelete: ReferentialAction.Restrict);
                });

            migrationBuilder.CreateTable(
                name: "Notificacoes",
                columns: table => new
                {
                    Id = table.Column<Guid>(type: "uniqueidentifier", nullable: false),
                    UsuarioId = table.Column<Guid>(type: "uniqueidentifier", nullable: false),
                    Titulo = table.Column<string>(type: "nvarchar(200)", maxLength: 200, nullable: false),
                    Mensagem = table.Column<string>(type: "nvarchar(2000)", maxLength: 2000, nullable: false),
                    Tipo = table.Column<int>(type: "int", nullable: false),
                    Lida = table.Column<bool>(type: "bit", nullable: false),
                    ReferenciaTipo = table.Column<string>(type: "nvarchar(40)", maxLength: 40, nullable: true),
                    ReferenciaId = table.Column<Guid>(type: "uniqueidentifier", nullable: true),
                    DataLeitura = table.Column<DateTime>(type: "datetime2", nullable: true),
                    CriadoEm = table.Column<DateTime>(type: "datetime2", nullable: false),
                    AtualizadoEm = table.Column<DateTime>(type: "datetime2", nullable: true)
                },
                constraints: table =>
                {
                    table.PrimaryKey("PK_Notificacoes", x => x.Id);
                    table.ForeignKey(
                        name: "FK_Notificacoes_Usuarios_UsuarioId",
                        column: x => x.UsuarioId,
                        principalTable: "Usuarios",
                        principalColumn: "Id",
                        onDelete: ReferentialAction.Cascade);
                });

            migrationBuilder.CreateTable(
                name: "Periodos",
                columns: table => new
                {
                    Id = table.Column<Guid>(type: "uniqueidentifier", nullable: false),
                    Nome = table.Column<string>(type: "nvarchar(100)", maxLength: 100, nullable: false),
                    DataInicio = table.Column<DateOnly>(type: "date", nullable: false),
                    DataFimInscricao = table.Column<DateOnly>(type: "date", nullable: false),
                    DataFim = table.Column<DateOnly>(type: "date", nullable: true),
                    Status = table.Column<int>(type: "int", nullable: false),
                    CriadoEm = table.Column<DateTime>(type: "datetime2", nullable: false),
                    AtualizadoEm = table.Column<DateTime>(type: "datetime2", nullable: true)
                },
                constraints: table =>
                {
                    table.PrimaryKey("PK_Periodos", x => x.Id);
                });

            migrationBuilder.CreateTable(
                name: "Propostas",
                columns: table => new
                {
                    Id = table.Column<Guid>(type: "uniqueidentifier", nullable: false),
                    GrupoTccId = table.Column<Guid>(type: "uniqueidentifier", nullable: false),
                    Titulo = table.Column<string>(type: "nvarchar(250)", maxLength: 250, nullable: false),
                    Problema = table.Column<string>(type: "nvarchar(2000)", maxLength: 2000, nullable: false),
                    Objetivo = table.Column<string>(type: "nvarchar(2000)", maxLength: 2000, nullable: false),
                    Resumo = table.Column<string>(type: "nvarchar(4000)", maxLength: 4000, nullable: false),
                    AreaPrincipalId = table.Column<Guid>(type: "uniqueidentifier", nullable: false),
                    PreferenciaProfessorId = table.Column<Guid>(type: "uniqueidentifier", nullable: true),
                    Status = table.Column<int>(type: "int", nullable: false),
                    Versao = table.Column<int>(type: "int", nullable: false),
                    DataEnvio = table.Column<DateTime>(type: "datetime2", nullable: true),
                    CriadoEm = table.Column<DateTime>(type: "datetime2", nullable: false),
                    AtualizadoEm = table.Column<DateTime>(type: "datetime2", nullable: true)
                },
                constraints: table =>
                {
                    table.PrimaryKey("PK_Propostas", x => x.Id);
                    table.ForeignKey(
                        name: "FK_Propostas_AreasPesquisa_AreaPrincipalId",
                        column: x => x.AreaPrincipalId,
                        principalTable: "AreasPesquisa",
                        principalColumn: "Id",
                        onDelete: ReferentialAction.Restrict);
                    table.ForeignKey(
                        name: "FK_Propostas_GruposTcc_GrupoTccId",
                        column: x => x.GrupoTccId,
                        principalTable: "GruposTcc",
                        principalColumn: "Id",
                        onDelete: ReferentialAction.Cascade);
                    table.ForeignKey(
                        name: "FK_Propostas_Professores_PreferenciaProfessorId",
                        column: x => x.PreferenciaProfessorId,
                        principalTable: "Professores",
                        principalColumn: "Id",
                        onDelete: ReferentialAction.SetNull);
                });

            migrationBuilder.CreateTable(
                name: "Tecnologias",
                columns: table => new
                {
                    Id = table.Column<Guid>(type: "uniqueidentifier", nullable: false),
                    Nome = table.Column<string>(type: "nvarchar(120)", maxLength: 120, nullable: false),
                    Categoria = table.Column<string>(type: "nvarchar(80)", maxLength: 80, nullable: true),
                    Ativo = table.Column<bool>(type: "bit", nullable: false),
                    CriadoEm = table.Column<DateTime>(type: "datetime2", nullable: false),
                    AtualizadoEm = table.Column<DateTime>(type: "datetime2", nullable: true)
                },
                constraints: table =>
                {
                    table.PrimaryKey("PK_Tecnologias", x => x.Id);
                });

            migrationBuilder.CreateTable(
                name: "HistoricosAlocacao",
                columns: table => new
                {
                    Id = table.Column<Guid>(type: "uniqueidentifier", nullable: false),
                    AlocacaoId = table.Column<Guid>(type: "uniqueidentifier", nullable: false),
                    ProfessorAnteriorId = table.Column<Guid>(type: "uniqueidentifier", nullable: true),
                    ProfessorNovoId = table.Column<Guid>(type: "uniqueidentifier", nullable: false),
                    UsuarioId = table.Column<Guid>(type: "uniqueidentifier", nullable: false),
                    Motivo = table.Column<string>(type: "nvarchar(2000)", maxLength: 2000, nullable: false),
                    StatusAnterior = table.Column<string>(type: "nvarchar(20)", maxLength: 20, nullable: true),
                    StatusNovo = table.Column<string>(type: "nvarchar(20)", maxLength: 20, nullable: true),
                    DataAlteracao = table.Column<DateTime>(type: "datetime2", nullable: false),
                    CriadoEm = table.Column<DateTime>(type: "datetime2", nullable: false),
                    AtualizadoEm = table.Column<DateTime>(type: "datetime2", nullable: true)
                },
                constraints: table =>
                {
                    table.PrimaryKey("PK_HistoricosAlocacao", x => x.Id);
                    table.ForeignKey(
                        name: "FK_HistoricosAlocacao_Alocacoes_AlocacaoId",
                        column: x => x.AlocacaoId,
                        principalTable: "Alocacoes",
                        principalColumn: "Id",
                        onDelete: ReferentialAction.Cascade);
                    table.ForeignKey(
                        name: "FK_HistoricosAlocacao_Professores_ProfessorAnteriorId",
                        column: x => x.ProfessorAnteriorId,
                        principalTable: "Professores",
                        principalColumn: "Id",
                        onDelete: ReferentialAction.Restrict);
                    table.ForeignKey(
                        name: "FK_HistoricosAlocacao_Professores_ProfessorNovoId",
                        column: x => x.ProfessorNovoId,
                        principalTable: "Professores",
                        principalColumn: "Id",
                        onDelete: ReferentialAction.Restrict);
                    table.ForeignKey(
                        name: "FK_HistoricosAlocacao_Usuarios_UsuarioId",
                        column: x => x.UsuarioId,
                        principalTable: "Usuarios",
                        principalColumn: "Id",
                        onDelete: ReferentialAction.Restrict);
                });

            migrationBuilder.CreateTable(
                name: "ProfessoresTecnologias",
                columns: table => new
                {
                    ProfessorId = table.Column<Guid>(type: "uniqueidentifier", nullable: false),
                    TecnologiaId = table.Column<Guid>(type: "uniqueidentifier", nullable: false),
                    NivelConhecimento = table.Column<byte>(type: "tinyint", nullable: false, defaultValue: (byte)3)
                },
                constraints: table =>
                {
                    table.PrimaryKey("PK_ProfessoresTecnologias", x => new { x.ProfessorId, x.TecnologiaId });
                    table.ForeignKey(
                        name: "FK_ProfessoresTecnologias_Professores_ProfessorId",
                        column: x => x.ProfessorId,
                        principalTable: "Professores",
                        principalColumn: "Id",
                        onDelete: ReferentialAction.Cascade);
                    table.ForeignKey(
                        name: "FK_ProfessoresTecnologias_Tecnologias_TecnologiaId",
                        column: x => x.TecnologiaId,
                        principalTable: "Tecnologias",
                        principalColumn: "Id",
                        onDelete: ReferentialAction.Cascade);
                });

            migrationBuilder.CreateTable(
                name: "PropostasTecnologias",
                columns: table => new
                {
                    PropostaId = table.Column<Guid>(type: "uniqueidentifier", nullable: false),
                    TecnologiaId = table.Column<Guid>(type: "uniqueidentifier", nullable: false)
                },
                constraints: table =>
                {
                    table.PrimaryKey("PK_PropostasTecnologias", x => new { x.PropostaId, x.TecnologiaId });
                    table.ForeignKey(
                        name: "FK_PropostasTecnologias_Propostas_PropostaId",
                        column: x => x.PropostaId,
                        principalTable: "Propostas",
                        principalColumn: "Id",
                        onDelete: ReferentialAction.Cascade);
                    table.ForeignKey(
                        name: "FK_PropostasTecnologias_Tecnologias_TecnologiaId",
                        column: x => x.TecnologiaId,
                        principalTable: "Tecnologias",
                        principalColumn: "Id",
                        onDelete: ReferentialAction.Cascade);
                });

            migrationBuilder.CreateIndex(
                name: "IX_SugestoesMatch_GrupoTccId_ProfessorId",
                table: "SugestoesMatch",
                columns: new[] { "GrupoTccId", "ProfessorId" },
                unique: true);

            migrationBuilder.CreateIndex(
                name: "IX_SugestoesMatch_GrupoTccId_Ranking",
                table: "SugestoesMatch",
                columns: new[] { "GrupoTccId", "Ranking" },
                unique: true);

            migrationBuilder.CreateIndex(
                name: "IX_SugestoesMatch_GrupoTccId_Score",
                table: "SugestoesMatch",
                columns: new[] { "GrupoTccId", "Score" });

            migrationBuilder.CreateIndex(
                name: "IX_Professores_AceitaOrientacao",
                table: "Professores",
                column: "AceitaOrientacao");

            migrationBuilder.CreateIndex(
                name: "UX_MembrosGrupo_Aluno_Aceito",
                table: "MembrosGrupo",
                column: "AlunoId",
                unique: true,
                filter: "[StatusConvite] = 2");

            migrationBuilder.CreateIndex(
                name: "IX_GruposTcc_PeriodoId_Status",
                table: "GruposTcc",
                columns: new[] { "PeriodoId", "Status" });

            migrationBuilder.CreateIndex(
                name: "IX_Alunos_Matricula",
                table: "Alunos",
                column: "Matricula",
                unique: true,
                filter: "[Matricula] IS NOT NULL");

            migrationBuilder.CreateIndex(
                name: "IX_Alocacoes_AprovadoPorUsuarioId",
                table: "Alocacoes",
                column: "AprovadoPorUsuarioId");

            migrationBuilder.CreateIndex(
                name: "IX_Alocacoes_GrupoTccId",
                table: "Alocacoes",
                column: "GrupoTccId",
                unique: true);

            migrationBuilder.CreateIndex(
                name: "IX_Alocacoes_ProfessorId_Status",
                table: "Alocacoes",
                columns: new[] { "ProfessorId", "Status" });

            migrationBuilder.CreateIndex(
                name: "IX_Alocacoes_SugestaoMatchId",
                table: "Alocacoes",
                column: "SugestaoMatchId",
                unique: true,
                filter: "[SugestaoMatchId] IS NOT NULL");

            migrationBuilder.CreateIndex(
                name: "IX_HistoricosAlocacao_AlocacaoId_DataAlteracao",
                table: "HistoricosAlocacao",
                columns: new[] { "AlocacaoId", "DataAlteracao" });

            migrationBuilder.CreateIndex(
                name: "IX_HistoricosAlocacao_ProfessorAnteriorId",
                table: "HistoricosAlocacao",
                column: "ProfessorAnteriorId");

            migrationBuilder.CreateIndex(
                name: "IX_HistoricosAlocacao_ProfessorNovoId",
                table: "HistoricosAlocacao",
                column: "ProfessorNovoId");

            migrationBuilder.CreateIndex(
                name: "IX_HistoricosAlocacao_UsuarioId",
                table: "HistoricosAlocacao",
                column: "UsuarioId");

            migrationBuilder.CreateIndex(
                name: "IX_Notificacoes_UsuarioId_Lida_CriadoEm",
                table: "Notificacoes",
                columns: new[] { "UsuarioId", "Lida", "CriadoEm" });

            migrationBuilder.CreateIndex(
                name: "IX_Periodos_Nome",
                table: "Periodos",
                column: "Nome",
                unique: true);

            migrationBuilder.CreateIndex(
                name: "IX_Periodos_Status",
                table: "Periodos",
                column: "Status");

            migrationBuilder.CreateIndex(
                name: "IX_ProfessoresTecnologias_TecnologiaId",
                table: "ProfessoresTecnologias",
                column: "TecnologiaId");

            migrationBuilder.CreateIndex(
                name: "IX_Propostas_AreaPrincipalId",
                table: "Propostas",
                column: "AreaPrincipalId");

            migrationBuilder.CreateIndex(
                name: "IX_Propostas_GrupoTccId_Status",
                table: "Propostas",
                columns: new[] { "GrupoTccId", "Status" });

            migrationBuilder.CreateIndex(
                name: "IX_Propostas_PreferenciaProfessorId",
                table: "Propostas",
                column: "PreferenciaProfessorId");

            migrationBuilder.CreateIndex(
                name: "IX_PropostasTecnologias_TecnologiaId",
                table: "PropostasTecnologias",
                column: "TecnologiaId");

            migrationBuilder.CreateIndex(
                name: "IX_Tecnologias_Nome",
                table: "Tecnologias",
                column: "Nome",
                unique: true);

            migrationBuilder.AddForeignKey(
                name: "FK_GruposTcc_Periodos_PeriodoId",
                table: "GruposTcc",
                column: "PeriodoId",
                principalTable: "Periodos",
                principalColumn: "Id",
                onDelete: ReferentialAction.Restrict);
        }

        /// <inheritdoc />
        protected override void Down(MigrationBuilder migrationBuilder)
        {
            migrationBuilder.DropForeignKey(
                name: "FK_GruposTcc_Periodos_PeriodoId",
                table: "GruposTcc");

            migrationBuilder.DropTable(
                name: "HistoricosAlocacao");

            migrationBuilder.DropTable(
                name: "Notificacoes");

            migrationBuilder.DropTable(
                name: "Periodos");

            migrationBuilder.DropTable(
                name: "ProfessoresTecnologias");

            migrationBuilder.DropTable(
                name: "PropostasTecnologias");

            migrationBuilder.DropTable(
                name: "Alocacoes");

            migrationBuilder.DropTable(
                name: "Propostas");

            migrationBuilder.DropTable(
                name: "Tecnologias");

            migrationBuilder.DropIndex(
                name: "IX_SugestoesMatch_GrupoTccId_ProfessorId",
                table: "SugestoesMatch");

            migrationBuilder.DropIndex(
                name: "IX_SugestoesMatch_GrupoTccId_Ranking",
                table: "SugestoesMatch");

            migrationBuilder.DropIndex(
                name: "IX_SugestoesMatch_GrupoTccId_Score",
                table: "SugestoesMatch");

            migrationBuilder.DropIndex(
                name: "IX_Professores_AceitaOrientacao",
                table: "Professores");

            migrationBuilder.DropIndex(
                name: "UX_MembrosGrupo_Aluno_Aceito",
                table: "MembrosGrupo");

            migrationBuilder.DropIndex(
                name: "IX_GruposTcc_PeriodoId_Status",
                table: "GruposTcc");

            migrationBuilder.DropIndex(
                name: "IX_Alunos_Matricula",
                table: "Alunos");

            migrationBuilder.DropColumn(
                name: "NotasParciaisJson",
                table: "SugestoesMatch");

            migrationBuilder.DropColumn(
                name: "NivelConhecimento",
                table: "ProfessoresAreas");

            migrationBuilder.DropColumn(
                name: "DataResposta",
                table: "MembrosGrupo");

            migrationBuilder.DropColumn(
                name: "StatusConvite",
                table: "MembrosGrupo");

            migrationBuilder.DropColumn(
                name: "PeriodoId",
                table: "GruposTcc");

            migrationBuilder.DropColumn(
                name: "Ativo",
                table: "AreasPesquisa");

            migrationBuilder.DropColumn(
                name: "Turma",
                table: "Alunos");

            migrationBuilder.CreateIndex(
                name: "IX_SugestoesMatch_GrupoTccId",
                table: "SugestoesMatch",
                column: "GrupoTccId");

            migrationBuilder.CreateIndex(
                name: "IX_MembrosGrupo_AlunoId",
                table: "MembrosGrupo",
                column: "AlunoId");
        }
    }
}
