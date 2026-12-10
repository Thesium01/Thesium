using FluentValidation;
using MediatR;
using OrientAI.Application.Common;
using OrientAI.Domain.Entities;
using OrientAI.Domain.Enums;
using OrientAI.Domain.Interfaces;

namespace OrientAI.Application.Propostas;

public record PropostaDto(
    Guid Id,
    Guid GrupoTccId,
    string Titulo,
    string Problema,
    string Objetivo,
    string Resumo,
    Guid AreaPrincipalId,
    string AreaPrincipalNome,
    Guid? PreferenciaProfessorId,
    string Status,
    int Versao,
    IReadOnlyList<string> Tecnologias);

public record ListarPropostasPorGrupoQuery(Guid GrupoId) : IRequest<Result<IReadOnlyList<PropostaDto>>>;
public record ObterPropostaQuery(Guid Id) : IRequest<Result<PropostaDto>>;

public record CriarPropostaCommand(
    Guid UsuarioId,
    Guid GrupoId,
    string Titulo,
    string Problema,
    string Objetivo,
    string Resumo,
    Guid AreaPrincipalId,
    Guid? PreferenciaProfessorId,
    IReadOnlyList<Guid> TecnologiaIds) : IRequest<Result<PropostaDto>>;

public record AtualizarPropostaCommand(
    Guid UsuarioId,
    Guid PropostaId,
    string Titulo,
    string Problema,
    string Objetivo,
    string Resumo,
    Guid AreaPrincipalId,
    Guid? PreferenciaProfessorId,
    IReadOnlyList<Guid> TecnologiaIds) : IRequest<Result<PropostaDto>>;

public record EnviarPropostaCommand(Guid UsuarioId, Guid PropostaId) : IRequest<Result<PropostaDto>>;

public class CriarPropostaCommandValidator : AbstractValidator<CriarPropostaCommand>
{
    public CriarPropostaCommandValidator()
    {
        RuleFor(x => x.Titulo).NotEmpty().MaximumLength(200);
        RuleFor(x => x.Problema).NotEmpty().MaximumLength(4000);
        RuleFor(x => x.Objetivo).NotEmpty().MaximumLength(4000);
        RuleFor(x => x.Resumo).NotEmpty().MaximumLength(4000);
        RuleFor(x => x.AreaPrincipalId).NotEmpty();
    }
}

public class AtualizarPropostaCommandValidator : AbstractValidator<AtualizarPropostaCommand>
{
    public AtualizarPropostaCommandValidator()
    {
        RuleFor(x => x.Titulo).NotEmpty().MaximumLength(200);
        RuleFor(x => x.Problema).NotEmpty().MaximumLength(4000);
        RuleFor(x => x.Objetivo).NotEmpty().MaximumLength(4000);
        RuleFor(x => x.Resumo).NotEmpty().MaximumLength(4000);
    }
}

internal static class PropostaMapper
{
    public static PropostaDto Map(Proposta p) => new(
        p.Id,
        p.GrupoTccId,
        p.Titulo,
        p.Problema,
        p.Objetivo,
        p.Resumo,
        p.AreaPrincipalId,
        p.AreaPrincipal?.Nome ?? string.Empty,
        p.PreferenciaProfessorId,
        p.Status.ToString(),
        p.Versao,
        p.Tecnologias.Select(t => t.Tecnologia?.Nome ?? string.Empty).Where(n => n.Length > 0).ToList());
}

public class ListarPropostasPorGrupoQueryHandler
    : IRequestHandler<ListarPropostasPorGrupoQuery, Result<IReadOnlyList<PropostaDto>>>
{
    private readonly IPropostaRepository _propostas;
    public ListarPropostasPorGrupoQueryHandler(IPropostaRepository propostas) => _propostas = propostas;

    public async Task<Result<IReadOnlyList<PropostaDto>>> Handle(ListarPropostasPorGrupoQuery request, CancellationToken ct)
    {
        var lista = await _propostas.ListarPorGrupoAsync(request.GrupoId, ct);
        return Result<IReadOnlyList<PropostaDto>>.Ok(lista.Select(PropostaMapper.Map).ToList());
    }
}

public class ObterPropostaQueryHandler : IRequestHandler<ObterPropostaQuery, Result<PropostaDto>>
{
    private readonly IPropostaRepository _propostas;
    public ObterPropostaQueryHandler(IPropostaRepository propostas) => _propostas = propostas;

    public async Task<Result<PropostaDto>> Handle(ObterPropostaQuery request, CancellationToken ct)
    {
        var p = await _propostas.ObterPorIdAsync(request.Id, ct);
        return p is null
            ? Result<PropostaDto>.Fail("Proposta não encontrada.")
            : Result<PropostaDto>.Ok(PropostaMapper.Map(p));
    }
}

public class CriarPropostaCommandHandler : IRequestHandler<CriarPropostaCommand, Result<PropostaDto>>
{
    private readonly IPropostaRepository _propostas;
    private readonly IGrupoTccRepository _grupos;
    private readonly IAlunoRepository _alunos;
    private readonly IAreaPesquisaRepository _areas;
    private readonly ITecnologiaRepository _tecnologias;
    private readonly INotificacaoRepository _notificacoes;
    private readonly IUnitOfWork _uow;

    public CriarPropostaCommandHandler(
        IPropostaRepository propostas,
        IGrupoTccRepository grupos,
        IAlunoRepository alunos,
        IAreaPesquisaRepository areas,
        ITecnologiaRepository tecnologias,
        INotificacaoRepository notificacoes,
        IUnitOfWork uow)
    {
        _propostas = propostas;
        _grupos = grupos;
        _alunos = alunos;
        _areas = areas;
        _tecnologias = tecnologias;
        _notificacoes = notificacoes;
        _uow = uow;
    }

    public async Task<Result<PropostaDto>> Handle(CriarPropostaCommand request, CancellationToken ct)
    {
        var aluno = await _alunos.ObterPorUsuarioIdAsync(request.UsuarioId, ct);
        if (aluno is null)
            return Result<PropostaDto>.Fail("Somente alunos podem criar propostas.");

        var grupo = await _grupos.ObterPorIdAsync(request.GrupoId, ct);
        if (grupo is null)
            return Result<PropostaDto>.Fail("Grupo não encontrado.");

        if (!grupo.Membros.Any(m => m.AlunoId == aluno.Id && m.StatusConvite == StatusConviteGrupo.Aceito))
            return Result<PropostaDto>.Fail("Você não é membro deste grupo.");

        var areas = await _areas.ObterPorIdsAsync(new[] { request.AreaPrincipalId }, ct);
        if (areas.Count == 0)
            return Result<PropostaDto>.Fail("Área principal inválida.");

        var techs = await _tecnologias.ObterPorIdsAsync(request.TecnologiaIds, ct);
        if (techs.Count != request.TecnologiaIds.Distinct().Count())
            return Result<PropostaDto>.Fail("Uma ou mais tecnologias são inválidas.");

        var proposta = Proposta.Criar(
            request.GrupoId,
            request.Titulo,
            request.Problema,
            request.Objetivo,
            request.Resumo,
            request.AreaPrincipalId,
            request.PreferenciaProfessorId);

        foreach (var t in techs)
            proposta.Tecnologias.Add(PropostaTecnologia.Criar(proposta.Id, t.Id));

        await _propostas.AdicionarAsync(proposta, ct);
        await _uow.SaveChangesAsync(ct);

        var criada = await _propostas.ObterPorIdAsync(proposta.Id, ct);
        return Result<PropostaDto>.Ok(PropostaMapper.Map(criada!));
    }
}

public class AtualizarPropostaCommandHandler : IRequestHandler<AtualizarPropostaCommand, Result<PropostaDto>>
{
    private readonly IPropostaRepository _propostas;
    private readonly IGrupoTccRepository _grupos;
    private readonly IAlunoRepository _alunos;
    private readonly IAreaPesquisaRepository _areas;
    private readonly ITecnologiaRepository _tecnologias;
    private readonly IUnitOfWork _uow;

    public AtualizarPropostaCommandHandler(
        IPropostaRepository propostas,
        IGrupoTccRepository grupos,
        IAlunoRepository alunos,
        IAreaPesquisaRepository areas,
        ITecnologiaRepository tecnologias,
        IUnitOfWork uow)
    {
        _propostas = propostas;
        _grupos = grupos;
        _alunos = alunos;
        _areas = areas;
        _tecnologias = tecnologias;
        _uow = uow;
    }

    public async Task<Result<PropostaDto>> Handle(AtualizarPropostaCommand request, CancellationToken ct)
    {
        var aluno = await _alunos.ObterPorUsuarioIdAsync(request.UsuarioId, ct);
        if (aluno is null)
            return Result<PropostaDto>.Fail("Somente alunos podem editar propostas.");

        var proposta = await _propostas.ObterPorIdAsync(request.PropostaId, ct);
        if (proposta is null)
            return Result<PropostaDto>.Fail("Proposta não encontrada.");

        var grupo = await _grupos.ObterPorIdAsync(proposta.GrupoTccId, ct);
        if (grupo is null || !grupo.Membros.Any(m => m.AlunoId == aluno.Id && m.StatusConvite == StatusConviteGrupo.Aceito))
            return Result<PropostaDto>.Fail("Você não é membro deste grupo.");

        var areas = await _areas.ObterPorIdsAsync(new[] { request.AreaPrincipalId }, ct);
        if (areas.Count == 0)
            return Result<PropostaDto>.Fail("Área principal inválida.");

        var techs = await _tecnologias.ObterPorIdsAsync(request.TecnologiaIds, ct);
        if (techs.Count != request.TecnologiaIds.Distinct().Count())
            return Result<PropostaDto>.Fail("Uma ou mais tecnologias são inválidas.");

        try
        {
            proposta.Atualizar(
                request.Titulo,
                request.Problema,
                request.Objetivo,
                request.Resumo,
                request.AreaPrincipalId,
                request.PreferenciaProfessorId);
        }
        catch (InvalidOperationException ex)
        {
            return Result<PropostaDto>.Fail(ex.Message);
        }

        proposta.Tecnologias.Clear();
        foreach (var t in techs)
            proposta.Tecnologias.Add(PropostaTecnologia.Criar(proposta.Id, t.Id));

        await _uow.SaveChangesAsync(ct);
        var atualizada = await _propostas.ObterPorIdAsync(proposta.Id, ct);
        return Result<PropostaDto>.Ok(PropostaMapper.Map(atualizada!));
    }
}

public class EnviarPropostaCommandHandler : IRequestHandler<EnviarPropostaCommand, Result<PropostaDto>>
{
    private readonly IPropostaRepository _propostas;
    private readonly IGrupoTccRepository _grupos;
    private readonly IAlunoRepository _alunos;
    private readonly INotificacaoRepository _notificacoes;
    private readonly IUnitOfWork _uow;

    public EnviarPropostaCommandHandler(
        IPropostaRepository propostas,
        IGrupoTccRepository grupos,
        IAlunoRepository alunos,
        INotificacaoRepository notificacoes,
        IUnitOfWork uow)
    {
        _propostas = propostas;
        _grupos = grupos;
        _alunos = alunos;
        _notificacoes = notificacoes;
        _uow = uow;
    }

    public async Task<Result<PropostaDto>> Handle(EnviarPropostaCommand request, CancellationToken ct)
    {
        var aluno = await _alunos.ObterPorUsuarioIdAsync(request.UsuarioId, ct);
        if (aluno is null)
            return Result<PropostaDto>.Fail("Somente alunos podem enviar propostas.");

        var proposta = await _propostas.ObterPorIdAsync(request.PropostaId, ct);
        if (proposta is null)
            return Result<PropostaDto>.Fail("Proposta não encontrada.");

        var grupo = await _grupos.ObterPorIdAsync(proposta.GrupoTccId, ct);
        if (grupo is null || !grupo.Membros.Any(m => m.AlunoId == aluno.Id))
            return Result<PropostaDto>.Fail("Você não é membro deste grupo.");

        try
        {
            proposta.Enviar();
        }
        catch (InvalidOperationException ex)
        {
            return Result<PropostaDto>.Fail(ex.Message);
        }

        await _notificacoes.AdicionarAsync(Notificacao.Criar(
            request.UsuarioId,
            "Proposta enviada",
            $"A proposta \"{proposta.Titulo}\" foi enviada para análise.",
            TipoNotificacao.PropostaEnviada,
            "Proposta",
            proposta.Id), ct);

        await _uow.SaveChangesAsync(ct);
        return Result<PropostaDto>.Ok(PropostaMapper.Map(proposta));
    }
}
