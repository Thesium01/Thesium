using MediatR;
using OrientAI.Application.Common;
using OrientAI.Domain.Interfaces;

namespace OrientAI.Application.Areas.Queries;

public record AreaPesquisaDto(Guid Id, string Nome, string? Descricao);
public record ListarAreasQuery : IRequest<Result<IReadOnlyList<AreaPesquisaDto>>>;

public class ListarAreasQueryHandler : IRequestHandler<ListarAreasQuery, Result<IReadOnlyList<AreaPesquisaDto>>>
{
    private readonly IAreaPesquisaRepository _areas;

    public ListarAreasQueryHandler(IAreaPesquisaRepository areas) => _areas = areas;

    public async Task<Result<IReadOnlyList<AreaPesquisaDto>>> Handle(
        ListarAreasQuery request,
        CancellationToken cancellationToken)
    {
        var areas = await _areas.ListarAsync(cancellationToken);
        return Result<IReadOnlyList<AreaPesquisaDto>>.Ok(
            areas.Select(a => new AreaPesquisaDto(a.Id, a.Nome, a.Descricao)).ToList());
    }
}
