using MediatR;
using OrientAI.Application.Common;
using OrientAI.Domain.Interfaces;

namespace OrientAI.Application.Periodos.Queries;

public record PeriodoDto(Guid Id, string Nome, string Status, DateOnly DataInicio, DateOnly? DataFim);
public record ListarPeriodosQuery : IRequest<Result<IReadOnlyList<PeriodoDto>>>;

public class ListarPeriodosQueryHandler : IRequestHandler<ListarPeriodosQuery, Result<IReadOnlyList<PeriodoDto>>>
{
    private readonly IPeriodoRepository _periodos;
    public ListarPeriodosQueryHandler(IPeriodoRepository periodos) => _periodos = periodos;

    public async Task<Result<IReadOnlyList<PeriodoDto>>> Handle(ListarPeriodosQuery request, CancellationToken ct)
    {
        var lista = await _periodos.ListarAsync(ct);
        return Result<IReadOnlyList<PeriodoDto>>.Ok(
            lista.Select(p => new PeriodoDto(
                p.Id,
                p.Nome,
                p.Status.ToString(),
                p.DataInicio,
                p.DataFim ?? p.DataFimInscricao)).ToList());
    }
}
