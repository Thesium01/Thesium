using Microsoft.EntityFrameworkCore;
using OrientAI.Domain.Entities;

namespace OrientAI.Infrastructure.Persistence;

public class AppDbContext : DbContext
{
    public AppDbContext(DbContextOptions<AppDbContext> options) : base(options) { }

    public DbSet<Usuario> Usuarios => Set<Usuario>();
    public DbSet<Aluno> Alunos => Set<Aluno>();
    public DbSet<Professor> Professores => Set<Professor>();
    public DbSet<Periodo> Periodos => Set<Periodo>();
    public DbSet<AreaPesquisa> AreasPesquisa => Set<AreaPesquisa>();
    public DbSet<Tecnologia> Tecnologias => Set<Tecnologia>();
    public DbSet<ProfessorArea> ProfessoresAreas => Set<ProfessorArea>();
    public DbSet<ProfessorTecnologia> ProfessoresTecnologias => Set<ProfessorTecnologia>();
    public DbSet<GrupoTcc> GruposTcc => Set<GrupoTcc>();
    public DbSet<MembroGrupo> MembrosGrupo => Set<MembroGrupo>();
    public DbSet<Proposta> Propostas => Set<Proposta>();
    public DbSet<PropostaTecnologia> PropostasTecnologias => Set<PropostaTecnologia>();
    public DbSet<SugestaoMatch> SugestoesMatch => Set<SugestaoMatch>();
    public DbSet<DecisaoOrientacao> DecisoesOrientacao => Set<DecisaoOrientacao>();
    public DbSet<Alocacao> Alocacoes => Set<Alocacao>();
    public DbSet<HistoricoAlocacao> HistoricosAlocacao => Set<HistoricoAlocacao>();
    public DbSet<Notificacao> Notificacoes => Set<Notificacao>();
    public DbSet<Curso> Cursos => Set<Curso>();
    public DbSet<Turma> Turmas => Set<Turma>();
    public DbSet<LinhaPesquisa> LinhasPesquisa => Set<LinhaPesquisa>();
    public DbSet<UsuarioToken> UsuarioTokens => Set<UsuarioToken>();
    public DbSet<AuditoriaLog> AuditoriaLogs => Set<AuditoriaLog>();
    public DbSet<ConfiguracaoSistema> ConfiguracoesSistema => Set<ConfiguracaoSistema>();
    public DbSet<DocumentoProposta> DocumentosProposta => Set<DocumentoProposta>();
    public DbSet<ComentarioProposta> ComentariosProposta => Set<ComentarioProposta>();
    public DbSet<EmailOutbox> EmailsOutbox => Set<EmailOutbox>();

    protected override void OnModelCreating(ModelBuilder modelBuilder)
    {
        modelBuilder.ApplyConfigurationsFromAssembly(typeof(AppDbContext).Assembly);
        base.OnModelCreating(modelBuilder);
    }
}
