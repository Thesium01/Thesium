using Microsoft.EntityFrameworkCore;
using Microsoft.EntityFrameworkCore.Metadata.Builders;
using OrientAI.Domain.Entities;

namespace OrientAI.Infrastructure.Persistence.Configurations;

public class UsuarioConfiguration : IEntityTypeConfiguration<Usuario>
{
    public void Configure(EntityTypeBuilder<Usuario> builder)
    {
        builder.ToTable("Usuarios");
        builder.HasKey(x => x.Id);
        builder.Property(x => x.Nome).HasMaxLength(150).IsRequired();
        builder.Property(x => x.Email).HasMaxLength(200).IsRequired();
        builder.HasIndex(x => x.Email).IsUnique();
        builder.Property(x => x.SenhaHash).HasMaxLength(200).IsRequired();
        builder.Property(x => x.Perfil).HasConversion<int>();
        builder.Property(x => x.AvatarUrl).HasMaxLength(500);
    }
}

public class AlunoConfiguration : IEntityTypeConfiguration<Aluno>
{
    public void Configure(EntityTypeBuilder<Aluno> builder)
    {
        builder.ToTable("Alunos");
        builder.HasKey(x => x.Id);
        builder.Property(x => x.Matricula).HasMaxLength(50);
        builder.Property(x => x.Curso).HasMaxLength(150);
        builder.Property(x => x.Turma).HasMaxLength(50);
        builder.HasIndex(x => x.Matricula).IsUnique().HasFilter("[Matricula] IS NOT NULL");
        builder.HasOne(x => x.Usuario).WithOne(x => x.Aluno).HasForeignKey<Aluno>(x => x.UsuarioId);
        builder.HasOne(x => x.CursoRef).WithMany(x => x.Alunos).HasForeignKey(x => x.CursoId)
            .OnDelete(DeleteBehavior.Restrict);
        builder.HasOne(x => x.TurmaRef).WithMany(x => x.Alunos).HasForeignKey(x => x.TurmaId)
            .OnDelete(DeleteBehavior.Restrict);
    }
}

public class ProfessorConfiguration : IEntityTypeConfiguration<Professor>
{
    public void Configure(EntityTypeBuilder<Professor> builder)
    {
        builder.ToTable("Professores");
        builder.HasKey(x => x.Id);
        builder.Property(x => x.Biografia).HasMaxLength(2000);
        builder.Property(x => x.PalavrasChave).HasMaxLength(500);
        builder.HasIndex(x => x.AceitaOrientacao);
        builder.HasOne(x => x.Usuario).WithOne(x => x.Professor).HasForeignKey<Professor>(x => x.UsuarioId);
    }
}

public class PeriodoConfiguration : IEntityTypeConfiguration<Periodo>
{
    public void Configure(EntityTypeBuilder<Periodo> builder)
    {
        builder.ToTable("Periodos");
        builder.HasKey(x => x.Id);
        builder.Property(x => x.Nome).HasMaxLength(100).IsRequired();
        builder.HasIndex(x => x.Nome).IsUnique();
        builder.Property(x => x.Status).HasConversion<int>();
        builder.HasIndex(x => x.Status);
    }
}

public class AreaPesquisaConfiguration : IEntityTypeConfiguration<AreaPesquisa>
{
    public void Configure(EntityTypeBuilder<AreaPesquisa> builder)
    {
        builder.ToTable("AreasPesquisa");
        builder.HasKey(x => x.Id);
        builder.Property(x => x.Nome).HasMaxLength(150).IsRequired();
        builder.Property(x => x.Descricao).HasMaxLength(500);
        builder.HasIndex(x => x.Nome).IsUnique();
    }
}

public class TecnologiaConfiguration : IEntityTypeConfiguration<Tecnologia>
{
    public void Configure(EntityTypeBuilder<Tecnologia> builder)
    {
        builder.ToTable("Tecnologias");
        builder.HasKey(x => x.Id);
        builder.Property(x => x.Nome).HasMaxLength(120).IsRequired();
        builder.Property(x => x.Categoria).HasMaxLength(80);
        builder.HasIndex(x => x.Nome).IsUnique();
    }
}

public class ProfessorAreaConfiguration : IEntityTypeConfiguration<ProfessorArea>
{
    public void Configure(EntityTypeBuilder<ProfessorArea> builder)
    {
        builder.ToTable("ProfessoresAreas");
        builder.HasKey(x => new { x.ProfessorId, x.AreaPesquisaId });
        builder.Property(x => x.NivelConhecimento).HasDefaultValue((byte)3);
        builder.HasOne(x => x.Professor).WithMany(x => x.Areas).HasForeignKey(x => x.ProfessorId);
        builder.HasOne(x => x.AreaPesquisa).WithMany(x => x.Professores).HasForeignKey(x => x.AreaPesquisaId);
        builder.HasIndex(x => x.AreaPesquisaId);
    }
}

public class ProfessorTecnologiaConfiguration : IEntityTypeConfiguration<ProfessorTecnologia>
{
    public void Configure(EntityTypeBuilder<ProfessorTecnologia> builder)
    {
        builder.ToTable("ProfessoresTecnologias");
        builder.HasKey(x => new { x.ProfessorId, x.TecnologiaId });
        builder.Property(x => x.NivelConhecimento).HasDefaultValue((byte)3);
        builder.HasOne(x => x.Professor).WithMany(x => x.Tecnologias).HasForeignKey(x => x.ProfessorId);
        builder.HasOne(x => x.Tecnologia).WithMany(x => x.Professores).HasForeignKey(x => x.TecnologiaId);
        builder.HasIndex(x => x.TecnologiaId);
    }
}

public class GrupoTccConfiguration : IEntityTypeConfiguration<GrupoTcc>
{
    public void Configure(EntityTypeBuilder<GrupoTcc> builder)
    {
        builder.ToTable("GruposTcc");
        builder.HasKey(x => x.Id);
        builder.Property(x => x.Titulo).HasMaxLength(200).IsRequired();
        builder.Property(x => x.Tema).HasMaxLength(300).IsRequired();
        builder.Property(x => x.Resumo).HasMaxLength(4000).IsRequired();
        builder.Property(x => x.PalavrasChave).HasMaxLength(500);
        builder.Property(x => x.Status).HasConversion<int>();
        builder.HasIndex(x => new { x.PeriodoId, x.Status });
        builder.HasOne(x => x.Periodo).WithMany(x => x.Grupos).HasForeignKey(x => x.PeriodoId)
            .OnDelete(DeleteBehavior.Restrict);
        builder.HasOne(x => x.CriadoPorAluno).WithMany().HasForeignKey(x => x.CriadoPorAlunoId)
            .OnDelete(DeleteBehavior.Restrict);
        builder.HasOne(x => x.Orientador).WithMany().HasForeignKey(x => x.OrientadorId)
            .OnDelete(DeleteBehavior.Restrict);
        builder.HasOne(x => x.Alocacao).WithOne(x => x.GrupoTcc)
            .HasForeignKey<Alocacao>(x => x.GrupoTccId)
            .OnDelete(DeleteBehavior.Restrict);
    }
}

public class MembroGrupoConfiguration : IEntityTypeConfiguration<MembroGrupo>
{
    public void Configure(EntityTypeBuilder<MembroGrupo> builder)
    {
        builder.ToTable("MembrosGrupo");
        builder.HasKey(x => new { x.GrupoTccId, x.AlunoId });
        builder.Property(x => x.StatusConvite).HasConversion<int>();
        builder.HasOne(x => x.GrupoTcc).WithMany(x => x.Membros).HasForeignKey(x => x.GrupoTccId);
        builder.HasOne(x => x.Aluno).WithMany(x => x.Membresias).HasForeignKey(x => x.AlunoId);
        builder.HasIndex(x => x.AlunoId);
        builder.HasIndex(x => x.AlunoId)
            .IsUnique()
            .HasFilter("[StatusConvite] = 2")
            .HasDatabaseName("UX_MembrosGrupo_Aluno_Aceito");
    }
}

public class PropostaConfiguration : IEntityTypeConfiguration<Proposta>
{
    public void Configure(EntityTypeBuilder<Proposta> builder)
    {
        builder.ToTable("Propostas");
        builder.HasKey(x => x.Id);
        builder.Property(x => x.Titulo).HasMaxLength(250).IsRequired();
        builder.Property(x => x.Problema).HasMaxLength(2000).IsRequired();
        builder.Property(x => x.Objetivo).HasMaxLength(2000).IsRequired();
        builder.Property(x => x.Resumo).HasMaxLength(4000).IsRequired();
        builder.Property(x => x.Status).HasConversion<int>();
        builder.HasIndex(x => new { x.GrupoTccId, x.Status });
        builder.HasOne(x => x.GrupoTcc).WithMany(x => x.Propostas).HasForeignKey(x => x.GrupoTccId)
            .OnDelete(DeleteBehavior.Cascade);
        builder.HasOne(x => x.AreaPrincipal).WithMany(x => x.Propostas).HasForeignKey(x => x.AreaPrincipalId)
            .OnDelete(DeleteBehavior.Restrict);
        builder.HasOne(x => x.PreferenciaProfessor).WithMany().HasForeignKey(x => x.PreferenciaProfessorId)
            .OnDelete(DeleteBehavior.SetNull);
    }
}

public class PropostaTecnologiaConfiguration : IEntityTypeConfiguration<PropostaTecnologia>
{
    public void Configure(EntityTypeBuilder<PropostaTecnologia> builder)
    {
        builder.ToTable("PropostasTecnologias");
        builder.HasKey(x => new { x.PropostaId, x.TecnologiaId });
        builder.HasOne(x => x.Proposta).WithMany(x => x.Tecnologias).HasForeignKey(x => x.PropostaId);
        builder.HasOne(x => x.Tecnologia).WithMany(x => x.Propostas).HasForeignKey(x => x.TecnologiaId);
    }
}

public class SugestaoMatchConfiguration : IEntityTypeConfiguration<SugestaoMatch>
{
    public void Configure(EntityTypeBuilder<SugestaoMatch> builder)
    {
        builder.ToTable("SugestoesMatch");
        builder.HasKey(x => x.Id);
        builder.Property(x => x.Score).HasPrecision(5, 2);
        builder.Property(x => x.JustificativaIa).HasMaxLength(2000).IsRequired();
        builder.Property(x => x.NotasParciaisJson).HasColumnType("nvarchar(max)");
        builder.Property(x => x.Status).HasConversion<int>();
        builder.HasIndex(x => new { x.GrupoTccId, x.ProfessorId }).IsUnique();
        builder.HasIndex(x => new { x.GrupoTccId, x.Ranking }).IsUnique();
        builder.HasIndex(x => new { x.GrupoTccId, x.Score });
        builder.HasOne(x => x.GrupoTcc).WithMany(x => x.Sugestoes).HasForeignKey(x => x.GrupoTccId);
        builder.HasOne(x => x.Professor).WithMany(x => x.Sugestoes).HasForeignKey(x => x.ProfessorId);
        builder.HasOne(x => x.Alocacao).WithOne(x => x.SugestaoMatch)
            .HasForeignKey<Alocacao>(x => x.SugestaoMatchId)
            .OnDelete(DeleteBehavior.NoAction);
    }
}

public class DecisaoOrientacaoConfiguration : IEntityTypeConfiguration<DecisaoOrientacao>
{
    public void Configure(EntityTypeBuilder<DecisaoOrientacao> builder)
    {
        builder.ToTable("DecisoesOrientacao");
        builder.HasKey(x => x.Id);
        builder.Property(x => x.Tipo).HasConversion<int>();
        builder.Property(x => x.Observacao).HasMaxLength(1000);
        builder.HasOne(x => x.SugestaoMatch).WithOne(x => x.Decisao)
            .HasForeignKey<DecisaoOrientacao>(x => x.SugestaoMatchId);
    }
}

public class AlocacaoConfiguration : IEntityTypeConfiguration<Alocacao>
{
    public void Configure(EntityTypeBuilder<Alocacao> builder)
    {
        builder.ToTable("Alocacoes");
        builder.HasKey(x => x.Id);
        builder.Property(x => x.Status).HasConversion<int>();
        builder.Property(x => x.Justificativa).HasMaxLength(2000);
        builder.HasIndex(x => x.GrupoTccId).IsUnique();
        builder.HasIndex(x => x.SugestaoMatchId).IsUnique().HasFilter("[SugestaoMatchId] IS NOT NULL");
        builder.HasIndex(x => new { x.ProfessorId, x.Status });
        builder.HasOne(x => x.Professor).WithMany().HasForeignKey(x => x.ProfessorId)
            .OnDelete(DeleteBehavior.Restrict);
        builder.HasOne(x => x.AprovadoPor).WithMany().HasForeignKey(x => x.AprovadoPorUsuarioId)
            .OnDelete(DeleteBehavior.Restrict);
    }
}

public class HistoricoAlocacaoConfiguration : IEntityTypeConfiguration<HistoricoAlocacao>
{
    public void Configure(EntityTypeBuilder<HistoricoAlocacao> builder)
    {
        builder.ToTable("HistoricosAlocacao");
        builder.HasKey(x => x.Id);
        builder.Property(x => x.Motivo).HasMaxLength(2000).IsRequired();
        builder.Property(x => x.StatusAnterior).HasMaxLength(20);
        builder.Property(x => x.StatusNovo).HasMaxLength(20);
        builder.HasIndex(x => new { x.AlocacaoId, x.DataAlteracao });
        builder.HasOne(x => x.Alocacao).WithMany(x => x.Historicos).HasForeignKey(x => x.AlocacaoId)
            .OnDelete(DeleteBehavior.Cascade);
        builder.HasOne(x => x.ProfessorAnterior).WithMany().HasForeignKey(x => x.ProfessorAnteriorId)
            .OnDelete(DeleteBehavior.Restrict);
        builder.HasOne(x => x.ProfessorNovo).WithMany().HasForeignKey(x => x.ProfessorNovoId)
            .OnDelete(DeleteBehavior.Restrict);
        builder.HasOne(x => x.Usuario).WithMany().HasForeignKey(x => x.UsuarioId)
            .OnDelete(DeleteBehavior.Restrict);
    }
}

public class NotificacaoConfiguration : IEntityTypeConfiguration<Notificacao>
{
    public void Configure(EntityTypeBuilder<Notificacao> builder)
    {
        builder.ToTable("Notificacoes");
        builder.HasKey(x => x.Id);
        builder.Property(x => x.Titulo).HasMaxLength(200).IsRequired();
        builder.Property(x => x.Mensagem).HasMaxLength(2000).IsRequired();
        builder.Property(x => x.Tipo).HasConversion<int>();
        builder.Property(x => x.ReferenciaTipo).HasMaxLength(40);
        builder.HasIndex(x => new { x.UsuarioId, x.Lida, x.CriadoEm });
        builder.HasOne(x => x.Usuario).WithMany(x => x.Notificacoes).HasForeignKey(x => x.UsuarioId)
            .OnDelete(DeleteBehavior.Cascade);
    }
}

public class CursoConfiguration : IEntityTypeConfiguration<Curso>
{
    public void Configure(EntityTypeBuilder<Curso> builder)
    {
        builder.ToTable("Cursos");
        builder.HasKey(x => x.Id);
        builder.Property(x => x.Nome).HasMaxLength(150).IsRequired();
        builder.Property(x => x.Codigo).HasMaxLength(30);
        builder.Property(x => x.Descricao).HasMaxLength(500);
        builder.HasIndex(x => x.Nome).IsUnique();
    }
}

public class TurmaConfiguration : IEntityTypeConfiguration<Turma>
{
    public void Configure(EntityTypeBuilder<Turma> builder)
    {
        builder.ToTable("Turmas");
        builder.HasKey(x => x.Id);
        builder.Property(x => x.Nome).HasMaxLength(100).IsRequired();
        builder.Property(x => x.AnoSemestre).HasMaxLength(20);
        builder.HasOne(x => x.Curso).WithMany(x => x.Turmas).HasForeignKey(x => x.CursoId)
            .OnDelete(DeleteBehavior.Restrict);
        builder.HasIndex(x => new { x.CursoId, x.Nome }).IsUnique();
    }
}

public class LinhaPesquisaConfiguration : IEntityTypeConfiguration<LinhaPesquisa>
{
    public void Configure(EntityTypeBuilder<LinhaPesquisa> builder)
    {
        builder.ToTable("LinhasPesquisa");
        builder.HasKey(x => x.Id);
        builder.Property(x => x.Nome).HasMaxLength(150).IsRequired();
        builder.Property(x => x.Descricao).HasMaxLength(500);
        builder.HasIndex(x => x.Nome).IsUnique();
        builder.HasOne(x => x.AreaPesquisa).WithMany().HasForeignKey(x => x.AreaPesquisaId)
            .OnDelete(DeleteBehavior.SetNull);
    }
}

public class UsuarioTokenConfiguration : IEntityTypeConfiguration<UsuarioToken>
{
    public void Configure(EntityTypeBuilder<UsuarioToken> builder)
    {
        builder.ToTable("UsuarioTokens");
        builder.HasKey(x => x.Id);
        builder.Property(x => x.Token).HasMaxLength(128).IsRequired();
        builder.Property(x => x.Tipo).HasMaxLength(40).IsRequired();
        builder.HasIndex(x => x.Token).IsUnique();
        builder.HasOne(x => x.Usuario).WithMany().HasForeignKey(x => x.UsuarioId)
            .OnDelete(DeleteBehavior.Cascade);
    }
}

public class AuditoriaLogConfiguration : IEntityTypeConfiguration<AuditoriaLog>
{
    public void Configure(EntityTypeBuilder<AuditoriaLog> builder)
    {
        builder.ToTable("AuditoriaLogs");
        builder.HasKey(x => x.Id);
        builder.Property(x => x.Acao).HasMaxLength(80).IsRequired();
        builder.Property(x => x.Entidade).HasMaxLength(80).IsRequired();
        builder.Property(x => x.EntidadeId).HasMaxLength(60);
        builder.Property(x => x.Detalhes).HasMaxLength(4000);
        builder.Property(x => x.Ip).HasMaxLength(60);
        builder.HasIndex(x => new { x.Entidade, x.CriadoEm });
    }
}

public class ConfiguracaoSistemaConfiguration : IEntityTypeConfiguration<ConfiguracaoSistema>
{
    public void Configure(EntityTypeBuilder<ConfiguracaoSistema> builder)
    {
        builder.ToTable("ConfiguracoesSistema");
        builder.HasKey(x => x.Id);
        builder.Property(x => x.Chave).HasMaxLength(100).IsRequired();
        builder.Property(x => x.ValorJson).HasColumnType("nvarchar(max)").IsRequired();
        builder.Property(x => x.Descricao).HasMaxLength(300);
        builder.HasIndex(x => x.Chave).IsUnique();
    }
}

public class DocumentoPropostaConfiguration : IEntityTypeConfiguration<DocumentoProposta>
{
    public void Configure(EntityTypeBuilder<DocumentoProposta> builder)
    {
        builder.ToTable("DocumentosProposta");
        builder.HasKey(x => x.Id);
        builder.Property(x => x.NomeArquivo).HasMaxLength(260).IsRequired();
        builder.Property(x => x.Caminho).HasMaxLength(500).IsRequired();
        builder.Property(x => x.ContentType).HasMaxLength(120).IsRequired();
        builder.HasOne(x => x.Proposta).WithMany().HasForeignKey(x => x.PropostaId)
            .OnDelete(DeleteBehavior.Cascade);
    }
}

public class ComentarioPropostaConfiguration : IEntityTypeConfiguration<ComentarioProposta>
{
    public void Configure(EntityTypeBuilder<ComentarioProposta> builder)
    {
        builder.ToTable("ComentariosProposta");
        builder.HasKey(x => x.Id);
        builder.Property(x => x.Texto).HasMaxLength(4000).IsRequired();
        builder.HasOne(x => x.Proposta).WithMany().HasForeignKey(x => x.PropostaId)
            .OnDelete(DeleteBehavior.Cascade);
        builder.HasOne(x => x.Autor).WithMany().HasForeignKey(x => x.AutorUsuarioId)
            .OnDelete(DeleteBehavior.Restrict);
    }
}

public class EmailOutboxConfiguration : IEntityTypeConfiguration<EmailOutbox>
{
    public void Configure(EntityTypeBuilder<EmailOutbox> builder)
    {
        builder.ToTable("EmailsOutbox");
        builder.HasKey(x => x.Id);
        builder.Property(x => x.Destinatario).HasMaxLength(200).IsRequired();
        builder.Property(x => x.Assunto).HasMaxLength(250).IsRequired();
        builder.Property(x => x.Corpo).HasColumnType("nvarchar(max)").IsRequired();
        builder.Property(x => x.Status).HasMaxLength(30).IsRequired();
        builder.Property(x => x.Erro).HasMaxLength(2000);
        builder.HasIndex(x => new { x.Status, x.CriadoEm });
    }
}
