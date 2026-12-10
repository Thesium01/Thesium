using Microsoft.EntityFrameworkCore;
using OrientAI.Domain.Entities;
using OrientAI.Domain.Enums;
using OrientAI.Domain.Interfaces;

namespace OrientAI.Infrastructure.Persistence.Repositories;

public class UsuarioRepository : IUsuarioRepository
{
    private readonly AppDbContext _db;
    public UsuarioRepository(AppDbContext db) => _db = db;

    public Task AdicionarAsync(Usuario usuario, CancellationToken ct = default)
    {
        _db.Usuarios.Add(usuario);
        return Task.CompletedTask;
    }

    public Task<bool> EmailExisteAsync(string email, CancellationToken ct = default) =>
        _db.Usuarios.AnyAsync(u => u.Email == email.Trim().ToLowerInvariant(), ct);

    public Task<Usuario?> ObterPorEmailAsync(string email, CancellationToken ct = default) =>
        _db.Usuarios.FirstOrDefaultAsync(u => u.Email == email.Trim().ToLowerInvariant(), ct);

    public Task<Usuario?> ObterPorIdAsync(Guid id, CancellationToken ct = default) =>
        _db.Usuarios.FirstOrDefaultAsync(u => u.Id == id, ct);

    public async Task<(IReadOnlyList<Usuario> Items, int Total)> ListarPaginadoAsync(
        string? search, int skip, int take, CancellationToken ct = default)
    {
        var q = _db.Usuarios.AsQueryable();
        if (!string.IsNullOrWhiteSpace(search))
        {
            var s = search.Trim().ToLowerInvariant();
            q = q.Where(u => u.Nome.ToLower().Contains(s) || u.Email.ToLower().Contains(s));
        }

        var total = await q.CountAsync(ct);
        var items = await q.OrderBy(u => u.Nome).Skip(skip).Take(take).ToListAsync(ct);
        return (items, total);
    }
}

public class AlunoRepository : IAlunoRepository
{
    private readonly AppDbContext _db;
    public AlunoRepository(AppDbContext db) => _db = db;

    public Task AdicionarAsync(Aluno aluno, CancellationToken ct = default)
    {
        _db.Alunos.Add(aluno);
        return Task.CompletedTask;
    }

    public Task<Aluno?> ObterPorIdAsync(Guid id, CancellationToken ct = default) =>
        _db.Alunos.Include(a => a.Usuario).FirstOrDefaultAsync(a => a.Id == id, ct);

    public Task<Aluno?> ObterPorUsuarioIdAsync(Guid usuarioId, CancellationToken ct = default) =>
        _db.Alunos.Include(a => a.Usuario).FirstOrDefaultAsync(a => a.UsuarioId == usuarioId, ct);

    public async Task<IReadOnlyList<Aluno>> ListarAsync(CancellationToken ct = default) =>
        await _db.Alunos.Include(a => a.Usuario).OrderBy(a => a.Usuario.Nome).ToListAsync(ct);
}

public class ProfessorRepository : IProfessorRepository
{
    private readonly AppDbContext _db;
    public ProfessorRepository(AppDbContext db) => _db = db;

    public Task AdicionarAsync(Professor professor, CancellationToken ct = default)
    {
        _db.Professores.Add(professor);
        return Task.CompletedTask;
    }

    private IQueryable<Professor> QueryCompleta() =>
        _db.Professores
            .Include(p => p.Usuario)
            .Include(p => p.Areas).ThenInclude(a => a.AreaPesquisa)
            .Include(p => p.Tecnologias).ThenInclude(t => t.Tecnologia);

    public Task<Professor?> ObterPorIdAsync(Guid id, CancellationToken ct = default) =>
        QueryCompleta().FirstOrDefaultAsync(p => p.Id == id, ct);

    public Task<Professor?> ObterPorUsuarioIdAsync(Guid usuarioId, CancellationToken ct = default) =>
        QueryCompleta().FirstOrDefaultAsync(p => p.UsuarioId == usuarioId, ct);

    public async Task<IReadOnlyList<Professor>> ListarElegiveisAsync(CancellationToken ct = default) =>
        await QueryCompleta()
            .Where(p => p.AceitaOrientacao && p.VagasDisponiveis > 0 && p.Usuario.Ativo)
            .ToListAsync(ct);

    public async Task<IReadOnlyList<Professor>> ListarTodosAsync(CancellationToken ct = default) =>
        await QueryCompleta().OrderBy(p => p.Usuario.Nome).ToListAsync(ct);
}

public class GrupoTccRepository : IGrupoTccRepository
{
    private readonly AppDbContext _db;
    public GrupoTccRepository(AppDbContext db) => _db = db;

    public Task AdicionarAsync(GrupoTcc grupo, CancellationToken ct = default)
    {
        _db.GruposTcc.Add(grupo);
        return Task.CompletedTask;
    }

    public Task AdicionarMembroAsync(MembroGrupo membro, CancellationToken ct = default)
    {
        _db.MembrosGrupo.Add(membro);
        return Task.CompletedTask;
    }

    public Task<GrupoTcc?> ObterPorIdAsync(Guid id, CancellationToken ct = default) =>
        _db.GruposTcc
            .Include(g => g.Membros).ThenInclude(m => m.Aluno).ThenInclude(a => a.Usuario)
            .Include(g => g.Orientador).ThenInclude(p => p!.Usuario)
            .Include(g => g.Propostas).ThenInclude(p => p.Tecnologias).ThenInclude(t => t.Tecnologia)
            .Include(g => g.Propostas).ThenInclude(p => p.AreaPrincipal)
            .FirstOrDefaultAsync(g => g.Id == id, ct);

    public async Task<IReadOnlyList<GrupoTcc>> ListarAsync(CancellationToken ct = default) =>
        await _db.GruposTcc
            .Include(g => g.Orientador).ThenInclude(p => p!.Usuario)
            .OrderByDescending(g => g.CriadoEm)
            .ToListAsync(ct);

    public async Task<IReadOnlyList<GrupoTcc>> ListarPorOrientadorAsync(
        Guid professorId,
        CancellationToken ct = default) =>
        await _db.GruposTcc
            .Include(g => g.Membros)
            .Where(g => g.OrientadorId == professorId && g.Status == StatusGrupo.Orientado)
            .OrderByDescending(g => g.CriadoEm)
            .ToListAsync(ct);

    public async Task<IReadOnlyList<MembroGrupo>> ListarMembrosAsync(Guid grupoId, CancellationToken ct = default) =>
        await _db.MembrosGrupo
            .Include(m => m.Aluno).ThenInclude(a => a.Usuario)
            .Where(m => m.GrupoTccId == grupoId)
            .ToListAsync(ct);

    public async Task<Dictionary<Guid, int>> ContarOrientacoesPorProfessoresAsync(
        IEnumerable<Guid> professorIds,
        CancellationToken ct = default)
    {
        var ids = professorIds.Distinct().ToList();
        if (ids.Count == 0)
            return new Dictionary<Guid, int>();

        var rows = await _db.GruposTcc
            .Where(g => g.OrientadorId.HasValue && ids.Contains(g.OrientadorId.Value) && g.Status == StatusGrupo.Orientado)
            .GroupBy(g => g.OrientadorId!.Value)
            .Select(g => new { ProfessorId = g.Key, Count = g.Count() })
            .ToListAsync(ct);

        return ids.ToDictionary(id => id, id => rows.FirstOrDefault(r => r.ProfessorId == id)?.Count ?? 0);
    }
}

public class SugestaoMatchRepository : ISugestaoMatchRepository
{
    private readonly AppDbContext _db;
    public SugestaoMatchRepository(AppDbContext db) => _db = db;

    public Task AdicionarRangeAsync(IEnumerable<SugestaoMatch> sugestoes, CancellationToken ct = default)
    {
        _db.SugestoesMatch.AddRange(sugestoes);
        return Task.CompletedTask;
    }

    public async Task<IReadOnlyList<SugestaoMatch>> ListarPorGrupoAsync(Guid grupoId, CancellationToken ct = default) =>
        await _db.SugestoesMatch
            .Include(s => s.Professor).ThenInclude(p => p.Usuario)
            .Where(s => s.GrupoTccId == grupoId)
            .OrderBy(s => s.Ranking)
            .ToListAsync(ct);

    public Task<SugestaoMatch?> ObterPorIdAsync(Guid id, CancellationToken ct = default) =>
        _db.SugestoesMatch
            .Include(s => s.Professor).ThenInclude(p => p.Usuario)
            .FirstOrDefaultAsync(s => s.Id == id, ct);

    public async Task SubstituirPendentesDoGrupoAsync(Guid grupoId, CancellationToken ct = default)
    {
        // Unique (GrupoTccId, ProfessorId) e (GrupoTccId, Ranking): marcar
        // Substituida e inserir de novo estoura o índice. Remove o que não tem
        // decisão/alocação para o gerar poder ser idempotente.
        var atuais = await _db.SugestoesMatch
            .Include(s => s.Decisao)
            .Include(s => s.Alocacao)
            .Where(s => s.GrupoTccId == grupoId && s.Status != StatusSugestaoMatch.Aprovada)
            .ToListAsync(ct);

        _db.SugestoesMatch.RemoveRange(
            atuais.Where(s => s.Decisao is null && s.Alocacao is null));

        foreach (var s in atuais.Where(s => s.Decisao is not null || s.Alocacao is not null))
            s.Substituir();
    }

    public async Task<IReadOnlyList<SugestaoMatch>> ListarPendentesAsync(CancellationToken ct = default) =>
        await _db.SugestoesMatch
            .Where(s => s.Status == StatusSugestaoMatch.Pendente)
            .ToListAsync(ct);
}

public class AreaPesquisaRepository : IAreaPesquisaRepository
{
    private readonly AppDbContext _db;
    public AreaPesquisaRepository(AppDbContext db) => _db = db;

    public async Task<IReadOnlyList<AreaPesquisa>> ListarAsync(CancellationToken ct = default) =>
        await _db.AreasPesquisa.OrderBy(a => a.Nome).ToListAsync(ct);

    public async Task<IReadOnlyList<AreaPesquisa>> ObterPorIdsAsync(IEnumerable<Guid> ids, CancellationToken ct = default)
    {
        var idList = ids.Distinct().ToList();
        return await _db.AreasPesquisa.Where(a => idList.Contains(a.Id)).ToListAsync(ct);
    }
}

public class DecisaoOrientacaoRepository : IDecisaoOrientacaoRepository
{
    private readonly AppDbContext _db;
    public DecisaoOrientacaoRepository(AppDbContext db) => _db = db;

    public Task AdicionarAsync(DecisaoOrientacao decisao, CancellationToken ct = default)
    {
        _db.DecisoesOrientacao.Add(decisao);
        return Task.CompletedTask;
    }
}

public class PeriodoRepository : IPeriodoRepository
{
    private readonly AppDbContext _db;
    public PeriodoRepository(AppDbContext db) => _db = db;

    public Task<Periodo?> ObterAbertoAsync(CancellationToken ct = default) =>
        _db.Periodos
            .Where(p => p.Status == StatusPeriodo.Aberto)
            .OrderByDescending(p => p.DataInicio)
            .FirstOrDefaultAsync(ct);

    public Task<Periodo?> ObterPorIdAsync(Guid id, CancellationToken ct = default) =>
        _db.Periodos.FirstOrDefaultAsync(p => p.Id == id, ct);

    public async Task<IReadOnlyList<Periodo>> ListarAsync(CancellationToken ct = default) =>
        await _db.Periodos.OrderByDescending(p => p.DataInicio).ToListAsync(ct);
}

public class TecnologiaRepository : ITecnologiaRepository
{
    private readonly AppDbContext _db;
    public TecnologiaRepository(AppDbContext db) => _db = db;

    public async Task<IReadOnlyList<Tecnologia>> ListarAsync(CancellationToken ct = default) =>
        await _db.Tecnologias.Where(t => t.Ativo).OrderBy(t => t.Nome).ToListAsync(ct);

    public async Task<IReadOnlyList<Tecnologia>> ObterPorIdsAsync(IEnumerable<Guid> ids, CancellationToken ct = default)
    {
        var idList = ids.Distinct().ToList();
        return await _db.Tecnologias.Where(t => idList.Contains(t.Id)).ToListAsync(ct);
    }
}

public class PropostaRepository : IPropostaRepository
{
    private readonly AppDbContext _db;
    public PropostaRepository(AppDbContext db) => _db = db;

    public Task AdicionarAsync(Proposta proposta, CancellationToken ct = default)
    {
        _db.Propostas.Add(proposta);
        return Task.CompletedTask;
    }

    public Task<Proposta?> ObterPorIdAsync(Guid id, CancellationToken ct = default) =>
        _db.Propostas
            .Include(p => p.AreaPrincipal)
            .Include(p => p.Tecnologias).ThenInclude(t => t.Tecnologia)
            .Include(p => p.PreferenciaProfessor).ThenInclude(pr => pr!.Usuario)
            .FirstOrDefaultAsync(p => p.Id == id, ct);

    public async Task<IReadOnlyList<Proposta>> ListarPorGrupoAsync(Guid grupoId, CancellationToken ct = default) =>
        await _db.Propostas
            .Include(p => p.AreaPrincipal)
            .Include(p => p.Tecnologias).ThenInclude(t => t.Tecnologia)
            .Where(p => p.GrupoTccId == grupoId)
            .OrderByDescending(p => p.Versao)
            .ToListAsync(ct);
}

public class AlocacaoRepository : IAlocacaoRepository
{
    private readonly AppDbContext _db;
    public AlocacaoRepository(AppDbContext db) => _db = db;

    public Task AdicionarAsync(Alocacao alocacao, CancellationToken ct = default)
    {
        _db.Alocacoes.Add(alocacao);
        return Task.CompletedTask;
    }

    public Task AdicionarHistoricoAsync(HistoricoAlocacao historico, CancellationToken ct = default)
    {
        _db.HistoricosAlocacao.Add(historico);
        return Task.CompletedTask;
    }

    public Task<Alocacao?> ObterPorGrupoAsync(Guid grupoId, CancellationToken ct = default) =>
        _db.Alocacoes.FirstOrDefaultAsync(a => a.GrupoTccId == grupoId, ct);

    public async Task<int> ContarConfirmadasAsync(Guid? periodoId, CancellationToken ct = default)
    {
        var query = _db.Alocacoes.AsQueryable().Where(a => a.Status == StatusAlocacao.Confirmada);
        if (periodoId.HasValue)
        {
            query = query.Where(a => _db.GruposTcc.Any(g => g.Id == a.GrupoTccId && g.PeriodoId == periodoId));
        }

        return await query.CountAsync(ct);
    }
}

public class NotificacaoRepository : INotificacaoRepository
{
    private readonly AppDbContext _db;
    public NotificacaoRepository(AppDbContext db) => _db = db;

    public Task AdicionarAsync(Notificacao notificacao, CancellationToken ct = default)
    {
        _db.Notificacoes.Add(notificacao);
        return Task.CompletedTask;
    }

    public Task AdicionarRangeAsync(IEnumerable<Notificacao> notificacoes, CancellationToken ct = default)
    {
        _db.Notificacoes.AddRange(notificacoes);
        return Task.CompletedTask;
    }

    public async Task<IReadOnlyList<Notificacao>> ListarPorUsuarioAsync(Guid usuarioId, CancellationToken ct = default) =>
        await _db.Notificacoes
            .Where(n => n.UsuarioId == usuarioId)
            .OrderByDescending(n => n.CriadoEm)
            .Take(50)
            .ToListAsync(ct);

    public Task<Notificacao?> ObterPorIdAsync(Guid id, CancellationToken ct = default) =>
        _db.Notificacoes.FirstOrDefaultAsync(n => n.Id == id, ct);
}

public class CatalogoAdminRepository : ICatalogoAdminRepository
{
    private readonly AppDbContext _db;
    public CatalogoAdminRepository(AppDbContext db) => _db = db;

    public async Task<IReadOnlyList<Curso>> ListarCursosAsync(CancellationToken ct = default) =>
        await _db.Cursos.OrderBy(c => c.Nome).ToListAsync(ct);
    public Task<Curso?> ObterCursoAsync(Guid id, CancellationToken ct = default) =>
        _db.Cursos.FirstOrDefaultAsync(c => c.Id == id, ct);
    public Task AdicionarCursoAsync(Curso curso, CancellationToken ct = default)
    { _db.Cursos.Add(curso); return Task.CompletedTask; }

    public async Task<IReadOnlyList<Turma>> ListarTurmasAsync(Guid? cursoId, CancellationToken ct = default)
    {
        var q = _db.Turmas.Include(t => t.Curso).AsQueryable();
        if (cursoId.HasValue) q = q.Where(t => t.CursoId == cursoId);
        return await q.OrderBy(t => t.Nome).ToListAsync(ct);
    }
    public Task<Turma?> ObterTurmaAsync(Guid id, CancellationToken ct = default) =>
        _db.Turmas.Include(t => t.Curso).FirstOrDefaultAsync(t => t.Id == id, ct);
    public Task AdicionarTurmaAsync(Turma turma, CancellationToken ct = default)
    { _db.Turmas.Add(turma); return Task.CompletedTask; }

    public async Task<IReadOnlyList<LinhaPesquisa>> ListarLinhasAsync(CancellationToken ct = default) =>
        await _db.LinhasPesquisa.Include(l => l.AreaPesquisa).OrderBy(l => l.Nome).ToListAsync(ct);
    public Task<LinhaPesquisa?> ObterLinhaAsync(Guid id, CancellationToken ct = default) =>
        _db.LinhasPesquisa.FirstOrDefaultAsync(l => l.Id == id, ct);
    public Task AdicionarLinhaAsync(LinhaPesquisa linha, CancellationToken ct = default)
    { _db.LinhasPesquisa.Add(linha); return Task.CompletedTask; }

    public Task AdicionarPeriodoAsync(Periodo periodo, CancellationToken ct = default)
    { _db.Periodos.Add(periodo); return Task.CompletedTask; }
    public Task AdicionarAreaAsync(AreaPesquisa area, CancellationToken ct = default)
    { _db.AreasPesquisa.Add(area); return Task.CompletedTask; }
    public Task AdicionarTecnologiaAsync(Tecnologia tech, CancellationToken ct = default)
    { _db.Tecnologias.Add(tech); return Task.CompletedTask; }

    public Task<ConfiguracaoSistema?> ObterConfigAsync(string chave, CancellationToken ct = default) =>
        _db.ConfiguracoesSistema.FirstOrDefaultAsync(c => c.Chave == chave, ct);
    public Task AdicionarConfigAsync(ConfiguracaoSistema cfg, CancellationToken ct = default)
    { _db.ConfiguracoesSistema.Add(cfg); return Task.CompletedTask; }

    public Task AdicionarAuditoriaAsync(AuditoriaLog log, CancellationToken ct = default)
    { _db.AuditoriaLogs.Add(log); return Task.CompletedTask; }

    public async Task<(IReadOnlyList<AuditoriaLog> Items, int Total)> ListarAuditoriaAsync(int skip, int take, CancellationToken ct = default)
    {
        var q = _db.AuditoriaLogs.AsQueryable();
        var total = await q.CountAsync(ct);
        var items = await q.OrderByDescending(a => a.CriadoEm).Skip(skip).Take(take).ToListAsync(ct);
        return (items, total);
    }

    public Task AdicionarTokenAsync(UsuarioToken token, CancellationToken ct = default)
    { _db.UsuarioTokens.Add(token); return Task.CompletedTask; }
    public Task<UsuarioToken?> ObterTokenAsync(string token, CancellationToken ct = default) =>
        _db.UsuarioTokens.Include(t => t.Usuario).FirstOrDefaultAsync(t => t.Token == token, ct);

    public Task AdicionarEmailAsync(EmailOutbox email, CancellationToken ct = default)
    { _db.EmailsOutbox.Add(email); return Task.CompletedTask; }

    public async Task<(IReadOnlyList<EmailOutbox> Items, int Total)> ListarEmailsAsync(int skip, int take, CancellationToken ct = default)
    {
        var total = await _db.EmailsOutbox.CountAsync(ct);
        var items = await _db.EmailsOutbox.OrderByDescending(e => e.CriadoEm).Skip(skip).Take(take).ToListAsync(ct);
        return (items, total);
    }

    public Task AdicionarDocumentoAsync(DocumentoProposta doc, CancellationToken ct = default)
    { _db.DocumentosProposta.Add(doc); return Task.CompletedTask; }
    public async Task<IReadOnlyList<DocumentoProposta>> ListarDocumentosAsync(Guid propostaId, CancellationToken ct = default) =>
        await _db.DocumentosProposta.Where(d => d.PropostaId == propostaId).OrderByDescending(d => d.CriadoEm).ToListAsync(ct);

    public Task AdicionarComentarioAsync(ComentarioProposta c, CancellationToken ct = default)
    { _db.ComentariosProposta.Add(c); return Task.CompletedTask; }
    public async Task<IReadOnlyList<ComentarioProposta>> ListarComentariosAsync(Guid propostaId, CancellationToken ct = default) =>
        await _db.ComentariosProposta.Include(c => c.Autor)
            .Where(c => c.PropostaId == propostaId).OrderByDescending(c => c.CriadoEm).ToListAsync(ct);
}
