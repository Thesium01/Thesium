using MediatR;
using OrientAI.Application.Common;
using OrientAI.Application.Grupos.Commands.CriarGrupo;
using OrientAI.Domain.Interfaces;

namespace OrientAI.Application.Grupos.Queries.ObterGrupo;

public record ObterGrupoQuery(Guid Id) : IRequest<Result<GrupoDto>>;

public class ObterGrupoQueryHandler : IRequestHandler<ObterGrupoQuery, Result<GrupoDto>>
{
    private readonly IGrupoTccRepository _grupos;

    public ObterGrupoQueryHandler(IGrupoTccRepository grupos) => _grupos = grupos;

    public async Task<Result<GrupoDto>> Handle(ObterGrupoQuery request, CancellationToken cancellationToken)
    {
        var grupo = await _grupos.ObterPorIdAsync(request.Id, cancellationToken);
        if (grupo is null)
            return Result<GrupoDto>.Fail("Grupo não encontrado.");

        return Result<GrupoDto>.Ok(CriarGrupoCommandHandler.Map(grupo));
    }
}
