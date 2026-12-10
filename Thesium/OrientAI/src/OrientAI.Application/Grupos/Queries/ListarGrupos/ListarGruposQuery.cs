using MediatR;
using OrientAI.Application.Common;
using OrientAI.Application.Grupos.Commands.CriarGrupo;
using OrientAI.Domain.Interfaces;

namespace OrientAI.Application.Grupos.Queries.ListarGrupos;

public record ListarGruposQuery(bool? SemOrientador = null, Guid? PeriodoId = null)
    : IRequest<Result<IReadOnlyList<GrupoDto>>>;

public class ListarGruposQueryHandler : IRequestHandler<ListarGruposQuery, Result<IReadOnlyList<GrupoDto>>>
{
    private readonly IGrupoTccRepository _grupos;

    public ListarGruposQueryHandler(IGrupoTccRepository grupos) => _grupos = grupos;

    public async Task<Result<IReadOnlyList<GrupoDto>>> Handle(ListarGruposQuery request, CancellationToken cancellationToken)
    {
        var grupos = await _grupos.ListarAsync(cancellationToken);
        if (request.SemOrientador == true)
            grupos = grupos.Where(g => !g.OrientadorId.HasValue).ToList();
        if (request.PeriodoId.HasValue)
            grupos = grupos.Where(g => g.PeriodoId == request.PeriodoId).ToList();
        return Result<IReadOnlyList<GrupoDto>>.Ok(grupos.Select(CriarGrupoCommandHandler.Map).ToList());
    }
}
