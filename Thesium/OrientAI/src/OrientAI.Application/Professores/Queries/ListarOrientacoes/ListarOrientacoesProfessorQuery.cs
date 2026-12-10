using MediatR;
using OrientAI.Application.Common;
using OrientAI.Domain.Interfaces;

namespace OrientAI.Application.Professores.Queries.ListarOrientacoes;

public record ListarOrientacoesProfessorQuery(Guid ProfessorId)
    : IRequest<Result<IReadOnlyList<OrientacaoResumoDto>>>;

public record ListarMinhasOrientacoesProfessorQuery(Guid UsuarioId)
    : IRequest<Result<IReadOnlyList<OrientacaoResumoDto>>>;

public record OrientacaoResumoDto(
    Guid GrupoTccId,
    string Titulo,
    string Tema,
    string Status,
    int QtdMembros,
    Guid? PeriodoId);

public class ListarOrientacoesProfessorQueryHandler
    : IRequestHandler<ListarOrientacoesProfessorQuery, Result<IReadOnlyList<OrientacaoResumoDto>>>
{
    private readonly IProfessorRepository _professores;
    private readonly IGrupoTccRepository _grupos;

    public ListarOrientacoesProfessorQueryHandler(
        IProfessorRepository professores,
        IGrupoTccRepository grupos)
    {
        _professores = professores;
        _grupos = grupos;
    }

    public async Task<Result<IReadOnlyList<OrientacaoResumoDto>>> Handle(
        ListarOrientacoesProfessorQuery request,
        CancellationToken cancellationToken)
    {
        var professor = await _professores.ObterPorIdAsync(request.ProfessorId, cancellationToken);
        if (professor is null)
            return Result<IReadOnlyList<OrientacaoResumoDto>>.Fail("Professor não encontrado.");

        var grupos = await _grupos.ListarPorOrientadorAsync(professor.Id, cancellationToken);
        var dtos = grupos.Select(g => new OrientacaoResumoDto(
            g.Id,
            g.Titulo,
            g.Tema,
            g.Status.ToString(),
            g.Membros?.Count ?? 0,
            g.PeriodoId)).ToList();
        return Result<IReadOnlyList<OrientacaoResumoDto>>.Ok(dtos);
    }
}

public class ListarMinhasOrientacoesProfessorQueryHandler
    : IRequestHandler<ListarMinhasOrientacoesProfessorQuery, Result<IReadOnlyList<OrientacaoResumoDto>>>
{
    private readonly IProfessorRepository _professores;
    private readonly IMediator _mediator;

    public ListarMinhasOrientacoesProfessorQueryHandler(IProfessorRepository professores, IMediator mediator)
    {
        _professores = professores;
        _mediator = mediator;
    }

    public async Task<Result<IReadOnlyList<OrientacaoResumoDto>>> Handle(
        ListarMinhasOrientacoesProfessorQuery request,
        CancellationToken cancellationToken)
    {
        var professor = await _professores.ObterPorUsuarioIdAsync(request.UsuarioId, cancellationToken);
        if (professor is null)
            return Result<IReadOnlyList<OrientacaoResumoDto>>.Fail("Perfil de professor não encontrado.");
        return await _mediator.Send(new ListarOrientacoesProfessorQuery(professor.Id), cancellationToken);
    }
}
