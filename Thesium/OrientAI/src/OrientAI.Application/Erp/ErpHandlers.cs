using System.Text.Json;
using FluentValidation;
using MediatR;
using OrientAI.Application.Common;
using OrientAI.Application.Interfaces;
using OrientAI.Domain.Entities;
using OrientAI.Domain.Enums;
using OrientAI.Domain.Interfaces;

namespace OrientAI.Application.Erp;

// ——— DTOs ———
public record UsuarioAdminDto(Guid Id, string Nome, string Email, string Perfil, bool Ativo, bool Bloqueado, bool DeveTrocarSenha, DateTime? UltimoAcessoEm);
public record CursoDto(Guid Id, string Nome, string? Codigo, string? Descricao, bool Ativo);
public record TurmaDto(Guid Id, Guid CursoId, string CursoNome, string Nome, string? AnoSemestre, bool Ativo);
public record LinhaDto(Guid Id, string Nome, string? Descricao, Guid? AreaPesquisaId, string? AreaNome, bool Ativo);
public record PeriodoAdminDto(Guid Id, string Nome, string Status, DateOnly DataInicio, DateOnly DataFimInscricao, DateOnly? DataFim);
public record AreaAdminDto(Guid Id, string Nome, string? Descricao, bool Ativo);
public record TechAdminDto(Guid Id, string Nome, string? Categoria, bool Ativo);
public record AuditoriaDto(Guid Id, Guid? UsuarioId, string Acao, string Entidade, string? EntidadeId, string? Detalhes, DateTime CriadoEm);
public record ConfigDto(string Chave, string ValorJson, string? Descricao);
public record ComentarioDto(Guid Id, string Texto, string AutorNome, DateTime CriadoEm);
public record DocumentoDto(Guid Id, string NomeArquivo, string ContentType, long TamanhoBytes, DateTime CriadoEm);
public record EmailDto(Guid Id, string Destinatario, string Assunto, string Status, DateTime CriadoEm, DateTime? EnviadoEm);
public record DashboardPerfilDto(string Perfil, IReadOnlyList<KpiMini> Kpis, IReadOnlyList<string> Atalhos);
public record KpiMini(string Rotulo, decimal Valor);

// ——— Usuários ———
public record ListarUsuariosQuery(int Page = 1, int PageSize = 25, string? Search = null)
    : IRequest<Result<PagedResult<UsuarioAdminDto>>>;
public record CriarUsuarioCommand(string Nome, string Email, string SenhaTemporaria, PerfilUsuario Perfil)
    : IRequest<Result<UsuarioAdminDto>>;
public record AtualizarUsuarioCommand(Guid Id, string Nome, PerfilUsuario Perfil) : IRequest<Result<UsuarioAdminDto>>;
public record AlternarUsuarioCommand(Guid Id, string Acao) : IRequest<Result>; // ativar|desativar|bloquear|desbloquear|reset
public record AlterarSenhaCommand(Guid UsuarioId, string SenhaAtual, string NovaSenha) : IRequest<Result>;
public record SolicitarResetSenhaCommand(string Email) : IRequest<Result>;
public record RedefinirSenhaCommand(string Token, string NovaSenha) : IRequest<Result>;

public class ListarUsuariosQueryHandler : IRequestHandler<ListarUsuariosQuery, Result<PagedResult<UsuarioAdminDto>>>
{
    private readonly IUsuarioRepository _usuarios;
    public ListarUsuariosQueryHandler(IUsuarioRepository usuarios) => _usuarios = usuarios;

    public async Task<Result<PagedResult<UsuarioAdminDto>>> Handle(ListarUsuariosQuery r, CancellationToken ct)
    {
        var req = new PagedRequest(r.Page, r.PageSize, r.Search);
        var (items, total) = await _usuarios.ListarPaginadoAsync(req.Search, req.Skip, req.Take, ct);
        var dtos = items.Select(u => new UsuarioAdminDto(u.Id, u.Nome, u.Email, u.Perfil.ToString(), u.Ativo, u.Bloqueado, u.DeveTrocarSenha, u.UltimoAcessoEm)).ToList();
        return Result<PagedResult<UsuarioAdminDto>>.Ok(new PagedResult<UsuarioAdminDto>(dtos, total, req.Page, req.Take));
    }
}

public class CriarUsuarioCommandHandler : IRequestHandler<CriarUsuarioCommand, Result<UsuarioAdminDto>>
{
    private readonly IUsuarioRepository _usuarios;
    private readonly IAlunoRepository _alunos;
    private readonly IProfessorRepository _professores;
    private readonly IPasswordHasher _hasher;
    private readonly ICatalogoAdminRepository _admin;
    private readonly IUnitOfWork _uow;

    public CriarUsuarioCommandHandler(IUsuarioRepository usuarios, IAlunoRepository alunos, IProfessorRepository professores,
        IPasswordHasher hasher, ICatalogoAdminRepository admin, IUnitOfWork uow)
    {
        _usuarios = usuarios; _alunos = alunos; _professores = professores; _hasher = hasher; _admin = admin; _uow = uow;
    }

    public async Task<Result<UsuarioAdminDto>> Handle(CriarUsuarioCommand r, CancellationToken ct)
    {
        if (await _usuarios.EmailExisteAsync(r.Email, ct))
            return Result<UsuarioAdminDto>.Fail("E-mail já cadastrado.");

        var u = Usuario.Criar(r.Nome, r.Email, _hasher.Hash(r.SenhaTemporaria), r.Perfil, deveTrocarSenha: true);
        await _usuarios.AdicionarAsync(u, ct);
        if (r.Perfil == PerfilUsuario.Aluno)
            await _alunos.AdicionarAsync(Aluno.Criar(u.Id), ct);
        if (r.Perfil == PerfilUsuario.Professor)
            await _professores.AdicionarAsync(Professor.Criar(u.Id), ct);

        await _admin.AdicionarEmailAsync(EmailOutbox.Criar(u.Email, "Bem-vindo ao OrientAI",
            $"Olá {u.Nome}, sua conta foi criada. Senha temporária: {r.SenhaTemporaria}"), ct);
        await _admin.AdicionarAuditoriaAsync(AuditoriaLog.Criar(null, "Criar", "Usuario", u.Id.ToString(), u.Email, null), ct);
        await _uow.SaveChangesAsync(ct);
        return Result<UsuarioAdminDto>.Ok(new UsuarioAdminDto(u.Id, u.Nome, u.Email, u.Perfil.ToString(), u.Ativo, u.Bloqueado, u.DeveTrocarSenha, u.UltimoAcessoEm));
    }
}

public class AtualizarUsuarioCommandHandler : IRequestHandler<AtualizarUsuarioCommand, Result<UsuarioAdminDto>>
{
    private readonly IUsuarioRepository _usuarios;
    private readonly IUnitOfWork _uow;
    public AtualizarUsuarioCommandHandler(IUsuarioRepository usuarios, IUnitOfWork uow) { _usuarios = usuarios; _uow = uow; }

    public async Task<Result<UsuarioAdminDto>> Handle(AtualizarUsuarioCommand r, CancellationToken ct)
    {
        var u = await _usuarios.ObterPorIdAsync(r.Id, ct);
        if (u is null) return Result<UsuarioAdminDto>.Fail("Usuário não encontrado.");
        u.Atualizar(r.Nome, r.Perfil);
        await _uow.SaveChangesAsync(ct);
        return Result<UsuarioAdminDto>.Ok(new UsuarioAdminDto(u.Id, u.Nome, u.Email, u.Perfil.ToString(), u.Ativo, u.Bloqueado, u.DeveTrocarSenha, u.UltimoAcessoEm));
    }
}

public class AlternarUsuarioCommandHandler : IRequestHandler<AlternarUsuarioCommand, Result>
{
    private readonly IUsuarioRepository _usuarios;
    private readonly IPasswordHasher _hasher;
    private readonly ICatalogoAdminRepository _admin;
    private readonly IUnitOfWork _uow;

    public AlternarUsuarioCommandHandler(IUsuarioRepository usuarios, IPasswordHasher hasher, ICatalogoAdminRepository admin, IUnitOfWork uow)
    { _usuarios = usuarios; _hasher = hasher; _admin = admin; _uow = uow; }

    public async Task<Result> Handle(AlternarUsuarioCommand r, CancellationToken ct)
    {
        var u = await _usuarios.ObterPorIdAsync(r.Id, ct);
        if (u is null) return Result.Fail("Usuário não encontrado.");
        switch (r.Acao.ToLowerInvariant())
        {
            case "ativar": u.Ativar(); break;
            case "desativar": u.Desativar(); break;
            case "bloquear": u.Bloquear(); break;
            case "desbloquear": u.Desbloquear(); break;
            case "reset":
                var temp = $"Temp@{Guid.NewGuid().ToString("N")[..8]}";
                u.AtualizarSenha(_hasher.Hash(temp), limparTrocaObrigatoria: false);
                u.ForcarTrocaSenha();
                await _admin.AdicionarEmailAsync(EmailOutbox.Criar(u.Email, "Reset de senha OrientAI", $"Nova senha temporária: {temp}"), ct);
                break;
            default: return Result.Fail("Ação inválida.");
        }
        await _admin.AdicionarAuditoriaAsync(AuditoriaLog.Criar(null, r.Acao, "Usuario", u.Id.ToString(), null, null), ct);
        await _uow.SaveChangesAsync(ct);
        return Result.Ok();
    }
}

public class AlterarSenhaCommandHandler : IRequestHandler<AlterarSenhaCommand, Result>
{
    private readonly IUsuarioRepository _usuarios;
    private readonly IPasswordHasher _hasher;
    private readonly IUnitOfWork _uow;
    public AlterarSenhaCommandHandler(IUsuarioRepository usuarios, IPasswordHasher hasher, IUnitOfWork uow)
    { _usuarios = usuarios; _hasher = hasher; _uow = uow; }

    public async Task<Result> Handle(AlterarSenhaCommand r, CancellationToken ct)
    {
        var u = await _usuarios.ObterPorIdAsync(r.UsuarioId, ct);
        if (u is null || !_hasher.Verificar(r.SenhaAtual, u.SenhaHash))
            return Result.Fail("Senha atual inválida.");
        if (r.NovaSenha.Length < 6) return Result.Fail("Nova senha deve ter ao menos 6 caracteres.");
        u.AtualizarSenha(_hasher.Hash(r.NovaSenha));
        await _uow.SaveChangesAsync(ct);
        return Result.Ok();
    }
}

public class SolicitarResetSenhaCommandHandler : IRequestHandler<SolicitarResetSenhaCommand, Result>
{
    private readonly IUsuarioRepository _usuarios;
    private readonly ICatalogoAdminRepository _admin;
    private readonly IUnitOfWork _uow;
    public SolicitarResetSenhaCommandHandler(IUsuarioRepository usuarios, ICatalogoAdminRepository admin, IUnitOfWork uow)
    { _usuarios = usuarios; _admin = admin; _uow = uow; }

    public async Task<Result> Handle(SolicitarResetSenhaCommand r, CancellationToken ct)
    {
        var u = await _usuarios.ObterPorEmailAsync(r.Email, ct);
        // Resposta genérica por segurança
        if (u is null) return Result.Ok();
        var token = UsuarioToken.Criar(u.Id, "ResetSenha", TimeSpan.FromHours(2));
        await _admin.AdicionarTokenAsync(token, ct);
        await _admin.AdicionarEmailAsync(EmailOutbox.Criar(u.Email, "Recuperação de senha",
            $"Use o token {token.Token} para redefinir sua senha no OrientAI."), ct);
        await _uow.SaveChangesAsync(ct);
        return Result.Ok();
    }
}

public class RedefinirSenhaCommandHandler : IRequestHandler<RedefinirSenhaCommand, Result>
{
    private readonly ICatalogoAdminRepository _admin;
    private readonly IPasswordHasher _hasher;
    private readonly IUnitOfWork _uow;
    public RedefinirSenhaCommandHandler(ICatalogoAdminRepository admin, IPasswordHasher hasher, IUnitOfWork uow)
    { _admin = admin; _hasher = hasher; _uow = uow; }

    public async Task<Result> Handle(RedefinirSenhaCommand r, CancellationToken ct)
    {
        var token = await _admin.ObterTokenAsync(r.Token, ct);
        if (token is null || !token.EstaValido()) return Result.Fail("Token inválido ou expirado.");
        if (r.NovaSenha.Length < 6) return Result.Fail("Senha inválida.");
        token.Usuario.AtualizarSenha(_hasher.Hash(r.NovaSenha));
        token.MarcarUsado();
        await _uow.SaveChangesAsync(ct);
        return Result.Ok();
    }
}

// ——— Catálogos ———
public record ListarCursosQuery : IRequest<Result<IReadOnlyList<CursoDto>>>;
public record SalvarCursoCommand(Guid? Id, string Nome, string? Codigo, string? Descricao) : IRequest<Result<CursoDto>>;
public record AlternarCursoCommand(Guid Id, bool Ativar) : IRequest<Result>;

public record ListarTurmasQuery(Guid? CursoId) : IRequest<Result<IReadOnlyList<TurmaDto>>>;
public record SalvarTurmaCommand(Guid? Id, Guid CursoId, string Nome, string? AnoSemestre) : IRequest<Result<TurmaDto>>;
public record AlternarTurmaCommand(Guid Id, bool Ativar) : IRequest<Result>;

public record ListarLinhasQuery : IRequest<Result<IReadOnlyList<LinhaDto>>>;
public record SalvarLinhaCommand(Guid? Id, string Nome, string? Descricao, Guid? AreaPesquisaId) : IRequest<Result<LinhaDto>>;
public record AlternarLinhaCommand(Guid Id, bool Ativar) : IRequest<Result>;

public record SalvarPeriodoCommand(Guid? Id, string Nome, DateOnly DataInicio, DateOnly DataFimInscricao, DateOnly? DataFim) : IRequest<Result<PeriodoAdminDto>>;
public record EncerrarPeriodoCommand(Guid Id) : IRequest<Result>;

public record SalvarAreaCommand(Guid? Id, string Nome, string? Descricao) : IRequest<Result<AreaAdminDto>>;
public record AlternarAreaCommand(Guid Id, bool Ativar) : IRequest<Result>;
public record SalvarTechCommand(Guid? Id, string Nome, string? Categoria) : IRequest<Result<TechAdminDto>>;
public record AlternarTechCommand(Guid Id, bool Ativar) : IRequest<Result>;

public class CatalogoHandlers :
    IRequestHandler<ListarCursosQuery, Result<IReadOnlyList<CursoDto>>>,
    IRequestHandler<SalvarCursoCommand, Result<CursoDto>>,
    IRequestHandler<AlternarCursoCommand, Result>,
    IRequestHandler<ListarTurmasQuery, Result<IReadOnlyList<TurmaDto>>>,
    IRequestHandler<SalvarTurmaCommand, Result<TurmaDto>>,
    IRequestHandler<AlternarTurmaCommand, Result>,
    IRequestHandler<ListarLinhasQuery, Result<IReadOnlyList<LinhaDto>>>,
    IRequestHandler<SalvarLinhaCommand, Result<LinhaDto>>,
    IRequestHandler<AlternarLinhaCommand, Result>,
    IRequestHandler<SalvarPeriodoCommand, Result<PeriodoAdminDto>>,
    IRequestHandler<EncerrarPeriodoCommand, Result>,
    IRequestHandler<SalvarAreaCommand, Result<AreaAdminDto>>,
    IRequestHandler<AlternarAreaCommand, Result>,
    IRequestHandler<SalvarTechCommand, Result<TechAdminDto>>,
    IRequestHandler<AlternarTechCommand, Result>
{
    private readonly ICatalogoAdminRepository _admin;
    private readonly IPeriodoRepository _periodos;
    private readonly IAreaPesquisaRepository _areas;
    private readonly ITecnologiaRepository _techs;
    private readonly IUnitOfWork _uow;

    public CatalogoHandlers(ICatalogoAdminRepository admin, IPeriodoRepository periodos, IAreaPesquisaRepository areas,
        ITecnologiaRepository techs, IUnitOfWork uow)
    { _admin = admin; _periodos = periodos; _areas = areas; _techs = techs; _uow = uow; }

    public async Task<Result<IReadOnlyList<CursoDto>>> Handle(ListarCursosQuery r, CancellationToken ct)
    {
        var list = await _admin.ListarCursosAsync(ct);
        return Result<IReadOnlyList<CursoDto>>.Ok(list.Select(c => new CursoDto(c.Id, c.Nome, c.Codigo, c.Descricao, c.Ativo)).ToList());
    }

    public async Task<Result<CursoDto>> Handle(SalvarCursoCommand r, CancellationToken ct)
    {
        Curso curso;
        if (r.Id is null)
        {
            curso = Curso.Criar(r.Nome, r.Codigo, r.Descricao);
            await _admin.AdicionarCursoAsync(curso, ct);
        }
        else
        {
            var existing = await _admin.ObterCursoAsync(r.Id.Value, ct);
            if (existing is null) return Result<CursoDto>.Fail("Curso não encontrado.");
            curso = existing;
            curso.Atualizar(r.Nome, r.Codigo, r.Descricao);
        }
        await _uow.SaveChangesAsync(ct);
        return Result<CursoDto>.Ok(new CursoDto(curso.Id, curso.Nome, curso.Codigo, curso.Descricao, curso.Ativo));
    }

    public async Task<Result> Handle(AlternarCursoCommand r, CancellationToken ct)
    {
        var c = await _admin.ObterCursoAsync(r.Id, ct);
        if (c is null) return Result.Fail("Curso não encontrado.");
        if (r.Ativar) c.Ativar(); else c.Desativar();
        await _uow.SaveChangesAsync(ct);
        return Result.Ok();
    }

    public async Task<Result<IReadOnlyList<TurmaDto>>> Handle(ListarTurmasQuery r, CancellationToken ct)
    {
        var list = await _admin.ListarTurmasAsync(r.CursoId, ct);
        return Result<IReadOnlyList<TurmaDto>>.Ok(list.Select(t => new TurmaDto(t.Id, t.CursoId, t.Curso?.Nome ?? "", t.Nome, t.AnoSemestre, t.Ativo)).ToList());
    }

    public async Task<Result<TurmaDto>> Handle(SalvarTurmaCommand r, CancellationToken ct)
    {
        Turma turma;
        if (r.Id is null)
        {
            turma = Turma.Criar(r.CursoId, r.Nome, r.AnoSemestre);
            await _admin.AdicionarTurmaAsync(turma, ct);
        }
        else
        {
            turma = (await _admin.ObterTurmaAsync(r.Id.Value, ct))!;
            if (turma is null) return Result<TurmaDto>.Fail("Turma não encontrada.");
            turma.Atualizar(r.Nome, r.AnoSemestre);
        }
        await _uow.SaveChangesAsync(ct);
        var loaded = await _admin.ObterTurmaAsync(turma.Id, ct);
        return Result<TurmaDto>.Ok(new TurmaDto(loaded!.Id, loaded.CursoId, loaded.Curso?.Nome ?? "", loaded.Nome, loaded.AnoSemestre, loaded.Ativo));
    }

    public async Task<Result> Handle(AlternarTurmaCommand r, CancellationToken ct)
    {
        var t = await _admin.ObterTurmaAsync(r.Id, ct);
        if (t is null) return Result.Fail("Turma não encontrada.");
        if (r.Ativar) t.Ativar(); else t.Desativar();
        await _uow.SaveChangesAsync(ct);
        return Result.Ok();
    }

    public async Task<Result<IReadOnlyList<LinhaDto>>> Handle(ListarLinhasQuery r, CancellationToken ct)
    {
        var list = await _admin.ListarLinhasAsync(ct);
        return Result<IReadOnlyList<LinhaDto>>.Ok(list.Select(l => new LinhaDto(l.Id, l.Nome, l.Descricao, l.AreaPesquisaId, l.AreaPesquisa?.Nome, l.Ativo)).ToList());
    }

    public async Task<Result<LinhaDto>> Handle(SalvarLinhaCommand r, CancellationToken ct)
    {
        LinhaPesquisa linha;
        if (r.Id is null)
        {
            linha = LinhaPesquisa.Criar(r.Nome, r.Descricao, r.AreaPesquisaId);
            await _admin.AdicionarLinhaAsync(linha, ct);
        }
        else
        {
            linha = (await _admin.ObterLinhaAsync(r.Id.Value, ct))!;
            if (linha is null) return Result<LinhaDto>.Fail("Linha não encontrada.");
            linha.Atualizar(r.Nome, r.Descricao, r.AreaPesquisaId);
        }
        await _uow.SaveChangesAsync(ct);
        return Result<LinhaDto>.Ok(new LinhaDto(linha.Id, linha.Nome, linha.Descricao, linha.AreaPesquisaId, null, linha.Ativo));
    }

    public async Task<Result> Handle(AlternarLinhaCommand r, CancellationToken ct)
    {
        var l = await _admin.ObterLinhaAsync(r.Id, ct);
        if (l is null) return Result.Fail("Linha não encontrada.");
        if (r.Ativar) l.Ativar(); else l.Desativar();
        await _uow.SaveChangesAsync(ct);
        return Result.Ok();
    }

    public async Task<Result<PeriodoAdminDto>> Handle(SalvarPeriodoCommand r, CancellationToken ct)
    {
        Periodo p;
        if (r.Id is null)
        {
            p = Periodo.Criar(r.Nome, r.DataInicio, r.DataFimInscricao, r.DataFim);
            await _admin.AdicionarPeriodoAsync(p, ct);
        }
        else
        {
            p = (await _periodos.ObterPorIdAsync(r.Id.Value, ct))!;
            if (p is null) return Result<PeriodoAdminDto>.Fail("Período não encontrado.");
            p.Atualizar(r.Nome, r.DataInicio, r.DataFimInscricao, r.DataFim);
        }
        await _uow.SaveChangesAsync(ct);
        return Result<PeriodoAdminDto>.Ok(new PeriodoAdminDto(p.Id, p.Nome, p.Status.ToString(), p.DataInicio, p.DataFimInscricao, p.DataFim));
    }

    public async Task<Result> Handle(EncerrarPeriodoCommand r, CancellationToken ct)
    {
        var p = await _periodos.ObterPorIdAsync(r.Id, ct);
        if (p is null) return Result.Fail("Período não encontrado.");
        p.Encerrar();
        await _uow.SaveChangesAsync(ct);
        return Result.Ok();
    }

    public async Task<Result<AreaAdminDto>> Handle(SalvarAreaCommand r, CancellationToken ct)
    {
        AreaPesquisa a;
        if (r.Id is null)
        {
            a = AreaPesquisa.Criar(r.Nome, r.Descricao);
            await _admin.AdicionarAreaAsync(a, ct);
        }
        else
        {
            var all = await _areas.ListarAsync(ct);
            a = all.FirstOrDefault(x => x.Id == r.Id)!;
            if (a is null) return Result<AreaAdminDto>.Fail("Área não encontrada.");
            a.Atualizar(r.Nome, r.Descricao);
        }
        await _uow.SaveChangesAsync(ct);
        return Result<AreaAdminDto>.Ok(new AreaAdminDto(a.Id, a.Nome, a.Descricao, a.Ativo));
    }

    public async Task<Result> Handle(AlternarAreaCommand r, CancellationToken ct)
    {
        var all = await _areas.ListarAsync(ct);
        var a = all.FirstOrDefault(x => x.Id == r.Id);
        if (a is null) return Result.Fail("Área não encontrada.");
        if (r.Ativar) a.Ativar(); else a.Desativar();
        await _uow.SaveChangesAsync(ct);
        return Result.Ok();
    }

    public async Task<Result<TechAdminDto>> Handle(SalvarTechCommand r, CancellationToken ct)
    {
        Tecnologia t;
        if (r.Id is null)
        {
            t = Tecnologia.Criar(r.Nome, r.Categoria);
            await _admin.AdicionarTecnologiaAsync(t, ct);
        }
        else
        {
            var all = await _techs.ListarAsync(ct);
            t = all.FirstOrDefault(x => x.Id == r.Id)!;
            if (t is null) return Result<TechAdminDto>.Fail("Tecnologia não encontrada.");
            t.Atualizar(r.Nome, r.Categoria);
        }
        await _uow.SaveChangesAsync(ct);
        return Result<TechAdminDto>.Ok(new TechAdminDto(t.Id, t.Nome, t.Categoria, t.Ativo));
    }

    public async Task<Result> Handle(AlternarTechCommand r, CancellationToken ct)
    {
        var all = await _techs.ListarAsync(ct);
        var t = all.FirstOrDefault(x => x.Id == r.Id);
        if (t is null) return Result.Fail("Tecnologia não encontrada.");
        if (r.Ativar) t.Ativar(); else t.Desativar();
        await _uow.SaveChangesAsync(ct);
        return Result.Ok();
    }
}

// ——— Config / Audit / Ops ———
public record ObterConfigQuery(string Chave) : IRequest<Result<ConfigDto>>;
public record SalvarConfigCommand(string Chave, string ValorJson, string? Descricao) : IRequest<Result<ConfigDto>>;
public record ListarAuditoriaQuery(int Page = 1, int PageSize = 25) : IRequest<Result<PagedResult<AuditoriaDto>>>;
public record ListarEmailsQuery(int Page = 1, int PageSize = 25) : IRequest<Result<PagedResult<EmailDto>>>;
public record ObterDashboardPerfilQuery(Guid UsuarioId, string Perfil) : IRequest<Result<DashboardPerfilDto>>;
public record AdicionarComentarioCommand(Guid PropostaId, Guid UsuarioId, string Texto) : IRequest<Result<ComentarioDto>>;
public record ListarComentariosQuery(Guid PropostaId) : IRequest<Result<IReadOnlyList<ComentarioDto>>>;
public record ListarDocumentosQuery(Guid PropostaId) : IRequest<Result<IReadOnlyList<DocumentoDto>>>;
public record AceitarConviteCommand(Guid GrupoId, Guid UsuarioId) : IRequest<Result>;
public record RecusarConviteCommand(Guid GrupoId, Guid UsuarioId) : IRequest<Result>;

public record ImportarAlunosCsvCommand(Guid CoordenadorId, string Csv) : IRequest<Result<string>>;

public class ImportarAlunosCsvCommandHandler : IRequestHandler<ImportarAlunosCsvCommand, Result<string>>
{
    private readonly IUsuarioRepository _usuarios;
    private readonly IAlunoRepository _alunos;
    private readonly IPasswordHasher _hasher;
    private readonly ICatalogoAdminRepository _admin;
    private readonly IUnitOfWork _uow;

    public ImportarAlunosCsvCommandHandler(
        IUsuarioRepository usuarios, IAlunoRepository alunos, IPasswordHasher hasher,
        ICatalogoAdminRepository admin, IUnitOfWork uow)
    {
        _usuarios = usuarios; _alunos = alunos; _hasher = hasher; _admin = admin; _uow = uow;
    }

    public async Task<Result<string>> Handle(ImportarAlunosCsvCommand r, CancellationToken ct)
    {
        var lines = r.Csv.Split(['\r', '\n'], StringSplitOptions.RemoveEmptyEntries | StringSplitOptions.TrimEntries);
        var criados = 0;
        foreach (var line in lines.Skip(1)) // header: nome;email;matricula;curso;turma
        {
            var parts = line.Split([';', ','], StringSplitOptions.TrimEntries);
            if (parts.Length < 2) continue;
            var nome = parts[0];
            var email = parts[1];
            if (await _usuarios.EmailExisteAsync(email, ct)) continue;
            var u = Usuario.Criar(nome, email, _hasher.Hash("Temp@123456"), PerfilUsuario.Aluno, deveTrocarSenha: true);
            await _usuarios.AdicionarAsync(u, ct);
            await _alunos.AdicionarAsync(Aluno.Criar(u.Id, parts.ElementAtOrDefault(2), parts.ElementAtOrDefault(3), parts.ElementAtOrDefault(4)), ct);
            criados++;
        }
        await _admin.AdicionarAuditoriaAsync(AuditoriaLog.Criar(r.CoordenadorId, "ImportCsv", "Aluno", null, $"{criados} criados", null), ct);
        await _uow.SaveChangesAsync(ct);
        return Result<string>.Ok($"{criados} alunos importados.");
    }
}

public class OpsHandlers :
    IRequestHandler<ObterConfigQuery, Result<ConfigDto>>,
    IRequestHandler<SalvarConfigCommand, Result<ConfigDto>>,
    IRequestHandler<ListarAuditoriaQuery, Result<PagedResult<AuditoriaDto>>>,
    IRequestHandler<ListarEmailsQuery, Result<PagedResult<EmailDto>>>,
    IRequestHandler<ObterDashboardPerfilQuery, Result<DashboardPerfilDto>>,
    IRequestHandler<AdicionarComentarioCommand, Result<ComentarioDto>>,
    IRequestHandler<ListarComentariosQuery, Result<IReadOnlyList<ComentarioDto>>>,
    IRequestHandler<ListarDocumentosQuery, Result<IReadOnlyList<DocumentoDto>>>,
    IRequestHandler<AceitarConviteCommand, Result>,
    IRequestHandler<RecusarConviteCommand, Result>
{
    private readonly ICatalogoAdminRepository _admin;
    private readonly IGrupoTccRepository _grupos;
    private readonly IAlunoRepository _alunos;
    private readonly IProfessorRepository _professores;
    private readonly ISugestaoMatchRepository _sugestoes;
    private readonly IUnitOfWork _uow;

    public OpsHandlers(ICatalogoAdminRepository admin, IGrupoTccRepository grupos, IAlunoRepository alunos,
        IProfessorRepository professores, ISugestaoMatchRepository sugestoes, IUnitOfWork uow)
    {
        _admin = admin; _grupos = grupos; _alunos = alunos; _professores = professores; _sugestoes = sugestoes; _uow = uow;
    }

    public async Task<Result<ConfigDto>> Handle(ObterConfigQuery r, CancellationToken ct)
    {
        var c = await _admin.ObterConfigAsync(r.Chave, ct);
        if (c is null)
        {
            if (r.Chave == "MatchPesos")
            {
                var json = JsonSerializer.Serialize(new
                {
                    tematica = 0.40, tecnologias = 0.25, area = 0.15, experiencia = 0.10, disponibilidade = 0.05, balanceamento = 0.05
                });
                return Result<ConfigDto>.Ok(new ConfigDto(r.Chave, json, "Pesos do algoritmo de match"));
            }
            return Result<ConfigDto>.Fail("Configuração não encontrada.");
        }
        return Result<ConfigDto>.Ok(new ConfigDto(c.Chave, c.ValorJson, c.Descricao));
    }

    public async Task<Result<ConfigDto>> Handle(SalvarConfigCommand r, CancellationToken ct)
    {
        var c = await _admin.ObterConfigAsync(r.Chave, ct);
        if (c is null)
        {
            c = ConfiguracaoSistema.Criar(r.Chave, r.ValorJson, r.Descricao);
            await _admin.AdicionarConfigAsync(c, ct);
        }
        else c.AtualizarValor(r.ValorJson);
        await _admin.AdicionarAuditoriaAsync(AuditoriaLog.Criar(null, "SalvarConfig", "ConfiguracaoSistema", r.Chave, null, null), ct);
        await _uow.SaveChangesAsync(ct);
        return Result<ConfigDto>.Ok(new ConfigDto(c.Chave, c.ValorJson, c.Descricao));
    }

    public async Task<Result<PagedResult<AuditoriaDto>>> Handle(ListarAuditoriaQuery r, CancellationToken ct)
    {
        var req = new PagedRequest(r.Page, r.PageSize);
        var (items, total) = await _admin.ListarAuditoriaAsync(req.Skip, req.Take, ct);
        var dtos = items.Select(a => new AuditoriaDto(a.Id, a.UsuarioId, a.Acao, a.Entidade, a.EntidadeId, a.Detalhes, a.CriadoEm)).ToList();
        return Result<PagedResult<AuditoriaDto>>.Ok(new PagedResult<AuditoriaDto>(dtos, total, req.Page, req.Take));
    }

    public async Task<Result<PagedResult<EmailDto>>> Handle(ListarEmailsQuery r, CancellationToken ct)
    {
        var req = new PagedRequest(r.Page, r.PageSize);
        var (items, total) = await _admin.ListarEmailsAsync(req.Skip, req.Take, ct);
        var dtos = items.Select(e => new EmailDto(e.Id, e.Destinatario, e.Assunto, e.Status, e.CriadoEm, e.EnviadoEm)).ToList();
        return Result<PagedResult<EmailDto>>.Ok(new PagedResult<EmailDto>(dtos, total, req.Page, req.Take));
    }

    public async Task<Result<DashboardPerfilDto>> Handle(ObterDashboardPerfilQuery r, CancellationToken ct)
    {
        var grupos = await _grupos.ListarAsync(ct);
        var professores = await _professores.ListarTodosAsync(ct);
        var pendentes = await _sugestoes.ListarPendentesAsync(ct);

        if (r.Perfil is "Coordenador" or "Admin")
        {
            return Result<DashboardPerfilDto>.Ok(new DashboardPerfilDto(r.Perfil, new[]
            {
                new KpiMini("Grupos", grupos.Count),
                new KpiMini("Sem orientador", grupos.Count(g => g.OrientadorId is null)),
                new KpiMini("Sugestões pendentes", pendentes.Count),
                new KpiMini("Professores", professores.Count)
            }, new[] { "/coordenador", "/grupos", "/matches", "/usuarios", "/periodos" }));
        }

        if (r.Perfil == "Professor")
        {
            var me = await _professores.ObterPorUsuarioIdAsync(r.UsuarioId, ct);
            var meus = me is null ? 0 : grupos.Count(g => g.OrientadorId == me.Id);
            return Result<DashboardPerfilDto>.Ok(new DashboardPerfilDto(r.Perfil, new[]
            {
                new KpiMini("Grupos orientados", meus),
                new KpiMini("Vagas", me?.VagasDisponiveis ?? 0),
                new KpiMini("Aceita orientação", me?.AceitaOrientacao == true ? 1 : 0)
            }, new[] { "/professores/me", "/grupos", "/notificacoes" }));
        }

        var aluno = await _alunos.ObterPorUsuarioIdAsync(r.UsuarioId, ct);
        var meuGrupo = aluno is null ? 0 : grupos.Count(g => g.Membros.Any(m => m.AlunoId == aluno.Id) || g.CriadoPorAlunoId == aluno.Id);
        return Result<DashboardPerfilDto>.Ok(new DashboardPerfilDto(r.Perfil, new[]
        {
            new KpiMini("Meus grupos", meuGrupo),
            new KpiMini("Pendências", 0)
        }, new[] { "/grupos", "/configuracoes", "/notificacoes" }));
    }

    public async Task<Result<ComentarioDto>> Handle(AdicionarComentarioCommand r, CancellationToken ct)
    {
        var c = ComentarioProposta.Criar(r.PropostaId, r.UsuarioId, r.Texto);
        await _admin.AdicionarComentarioAsync(c, ct);
        await _uow.SaveChangesAsync(ct);
        var list = await _admin.ListarComentariosAsync(r.PropostaId, ct);
        var created = list.First(x => x.Id == c.Id);
        return Result<ComentarioDto>.Ok(new ComentarioDto(created.Id, created.Texto, created.Autor?.Nome ?? "", created.CriadoEm));
    }

    public async Task<Result<IReadOnlyList<ComentarioDto>>> Handle(ListarComentariosQuery r, CancellationToken ct)
    {
        var list = await _admin.ListarComentariosAsync(r.PropostaId, ct);
        return Result<IReadOnlyList<ComentarioDto>>.Ok(list.Select(c => new ComentarioDto(c.Id, c.Texto, c.Autor?.Nome ?? "", c.CriadoEm)).ToList());
    }

    public async Task<Result<IReadOnlyList<DocumentoDto>>> Handle(ListarDocumentosQuery r, CancellationToken ct)
    {
        var list = await _admin.ListarDocumentosAsync(r.PropostaId, ct);
        return Result<IReadOnlyList<DocumentoDto>>.Ok(list.Select(d => new DocumentoDto(d.Id, d.NomeArquivo, d.ContentType, d.TamanhoBytes, d.CriadoEm)).ToList());
    }

    public async Task<Result> Handle(AceitarConviteCommand r, CancellationToken ct)
    {
        var aluno = await _alunos.ObterPorUsuarioIdAsync(r.UsuarioId, ct);
        if (aluno is null) return Result.Fail("Aluno não encontrado.");
        var membros = await _grupos.ListarMembrosAsync(r.GrupoId, ct);
        var m = membros.FirstOrDefault(x => x.AlunoId == aluno.Id);
        if (m is null) return Result.Fail("Convite não encontrado.");
        m.Aceitar();
        await _uow.SaveChangesAsync(ct);
        return Result.Ok();
    }

    public async Task<Result> Handle(RecusarConviteCommand r, CancellationToken ct)
    {
        var aluno = await _alunos.ObterPorUsuarioIdAsync(r.UsuarioId, ct);
        if (aluno is null) return Result.Fail("Aluno não encontrado.");
        var membros = await _grupos.ListarMembrosAsync(r.GrupoId, ct);
        var m = membros.FirstOrDefault(x => x.AlunoId == aluno.Id);
        if (m is null) return Result.Fail("Convite não encontrado.");
        m.Recusar();
        await _uow.SaveChangesAsync(ct);
        return Result.Ok();
    }
}
