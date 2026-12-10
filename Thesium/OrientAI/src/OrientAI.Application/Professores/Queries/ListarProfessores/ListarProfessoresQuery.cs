using MediatR;
using OrientAI.Application.Common;
using OrientAI.Application.Professores.Commands.AtualizarPerfil;
using OrientAI.Domain.Interfaces;

namespace OrientAI.Application.Professores.Queries.ListarProfessores;

public record ListarProfessoresQuery(
    bool? ComVagas = null,
    string? Area = null,
    string? Tecnologia = null,
    string? Busca = null)
    : IRequest<Result<IReadOnlyList<ProfessorDto>>>;

public class ListarProfessoresQueryHandler
    : IRequestHandler<ListarProfessoresQuery, Result<IReadOnlyList<ProfessorDto>>>
{
    private readonly IProfessorRepository _professores;

    public ListarProfessoresQueryHandler(IProfessorRepository professores) => _professores = professores;

    public async Task<Result<IReadOnlyList<ProfessorDto>>> Handle(
        ListarProfessoresQuery request,
        CancellationToken cancellationToken)
    {
        var lista = request.ComVagas == true
            ? await _professores.ListarElegiveisAsync(cancellationToken)
            : await _professores.ListarTodosAsync(cancellationToken);
        var mapped = lista.Select(AtualizarPerfilProfessorCommandHandler.Map).Where(p => Matches(p, request)).ToList();
        return Result<IReadOnlyList<ProfessorDto>>.Ok(mapped);
    }

    private static bool Matches(ProfessorDto professor, ListarProfessoresQuery request)
    {
        if (!string.IsNullOrWhiteSpace(request.Area)
            && !professor.Areas.Any(a => a.Contains(request.Area, StringComparison.OrdinalIgnoreCase)))
            return false;
        if (!string.IsNullOrWhiteSpace(request.Tecnologia)
            && !professor.Tecnologias.Any(t => t.Contains(request.Tecnologia, StringComparison.OrdinalIgnoreCase)))
            return false;
        if (!string.IsNullOrWhiteSpace(request.Busca))
        {
            var blob = string.Join(' ', new[] { professor.Nome, professor.Biografia, professor.PalavrasChave }
                .Concat(professor.Areas)
                .Concat(professor.Tecnologias)
                .Where(s => !string.IsNullOrWhiteSpace(s)));
            if (!blob.Contains(request.Busca, StringComparison.OrdinalIgnoreCase))
                return false;
        }
        return true;
    }
}
