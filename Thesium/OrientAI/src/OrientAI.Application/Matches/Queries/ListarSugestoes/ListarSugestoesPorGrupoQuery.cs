using MediatR;
using OrientAI.Application.Common;
using OrientAI.Application.Matches.Commands.GerarSugestoes;
using OrientAI.Domain.Interfaces;

namespace OrientAI.Application.Matches.Queries.ListarSugestoes;

public record ListarSugestoesPorGrupoQuery(Guid GrupoId)
    : IRequest<Result<IReadOnlyList<SugestaoMatchDto>>>;

public class ListarSugestoesPorGrupoQueryHandler
    : IRequestHandler<ListarSugestoesPorGrupoQuery, Result<IReadOnlyList<SugestaoMatchDto>>>
{
    private readonly ISugestaoMatchRepository _sugestoes;

    public ListarSugestoesPorGrupoQueryHandler(ISugestaoMatchRepository sugestoes) => _sugestoes = sugestoes;

    public async Task<Result<IReadOnlyList<SugestaoMatchDto>>> Handle(
        ListarSugestoesPorGrupoQuery request,
        CancellationToken cancellationToken)
    {
        var lista = await _sugestoes.ListarPorGrupoAsync(request.GrupoId, cancellationToken);
        var dtos = lista.Select(s => new SugestaoMatchDto(
            s.Id,
            s.GrupoTccId,
            s.ProfessorId,
            s.Professor?.Usuario?.Nome ?? string.Empty,
            s.Score,
            s.Ranking,
            s.JustificativaIa,
            s.Status.ToString(),
            s.NotasParciaisJson)).ToList();

        return Result<IReadOnlyList<SugestaoMatchDto>>.Ok(dtos);
    }
}
