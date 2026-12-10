using MediatR;
using OrientAI.Application.Common;
using OrientAI.Domain.Interfaces;

namespace OrientAI.Application.Tecnologias.Queries;

public record TecnologiaDto(Guid Id, string Nome, string? Categoria);
public record ListarTecnologiasQuery : IRequest<Result<IReadOnlyList<TecnologiaDto>>>;

public class ListarTecnologiasQueryHandler
    : IRequestHandler<ListarTecnologiasQuery, Result<IReadOnlyList<TecnologiaDto>>>
{
    private readonly ITecnologiaRepository _tecnologias;
    public ListarTecnologiasQueryHandler(ITecnologiaRepository tecnologias) => _tecnologias = tecnologias;

    public async Task<Result<IReadOnlyList<TecnologiaDto>>> Handle(ListarTecnologiasQuery request, CancellationToken ct)
    {
        var lista = await _tecnologias.ListarAsync(ct);
        return Result<IReadOnlyList<TecnologiaDto>>.Ok(
            lista.Select(t => new TecnologiaDto(t.Id, t.Nome, t.Categoria)).ToList());
    }
}
