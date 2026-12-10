using System.Text.Json;
using FluentValidation;
using MediatR;
using OrientAI.Application.Common;
using OrientAI.Application.Interfaces;
using OrientAI.Domain.Interfaces;

namespace OrientAI.Application.Matches.Queries.RanquearTema;

public record RanquearTemaQuery(
    string Tema,
    int TopN = 3,
    bool ComVagas = true,
    string? Titulo = null,
    string? Resumo = null,
    IReadOnlyList<string>? Tecnologias = null,
    IReadOnlyList<string>? Areas = null) : IRequest<Result<IReadOnlyList<LeadMatchDto>>>;

public record LeadMatchDto(
    Guid ProfessorId,
    string ProfessorNome,
    decimal Score,
    int Ranking,
    string JustificativaIa,
    string? NotasParciaisJson,
    int VagasDisponiveis,
    IReadOnlyList<string> Areas,
    IReadOnlyList<string> Tecnologias);

public class RanquearTemaQueryValidator : AbstractValidator<RanquearTemaQuery>
{
    public RanquearTemaQueryValidator()
    {
        RuleFor(x => x.Tema).NotEmpty().MaximumLength(500);
        RuleFor(x => x.TopN).InclusiveBetween(1, 10);
    }
}

public class RanquearTemaQueryHandler : IRequestHandler<RanquearTemaQuery, Result<IReadOnlyList<LeadMatchDto>>>
{
    private const decimal ScoreMinimo = 15m;
    private readonly IProfessorRepository _professores;
    private readonly IGrupoTccRepository _grupos;
    private readonly IOpenAiMatchingService _matching;

    public RanquearTemaQueryHandler(
        IProfessorRepository professores,
        IGrupoTccRepository grupos,
        IOpenAiMatchingService matching)
    {
        _professores = professores;
        _grupos = grupos;
        _matching = matching;
    }

    public async Task<Result<IReadOnlyList<LeadMatchDto>>> Handle(
        RanquearTemaQuery request,
        CancellationToken cancellationToken)
    {
        var professores = request.ComVagas
            ? await _professores.ListarElegiveisAsync(cancellationToken)
            : await _professores.ListarTodosAsync(cancellationToken);
        if (professores.Count == 0)
            return Result<IReadOnlyList<LeadMatchDto>>.Ok(Array.Empty<LeadMatchDto>());

        var cargas = await _grupos.ContarOrientacoesPorProfessoresAsync(
            professores.Select(p => p.Id), cancellationToken);

        var tema = new TemaGrupoInput(
            Guid.Empty,
            request.Titulo?.Trim() ?? "",
            request.Tema.Trim(),
            request.Resumo?.Trim() ?? request.Tema.Trim(),
            request.Tema.Trim(),
            request.Tecnologias ?? Array.Empty<string>(),
            request.Areas ?? Array.Empty<string>(),
            null);

        var perfis = professores.Select(p => new PerfilProfessorInput(
            p.Id,
            p.Usuario.Nome,
            p.Biografia,
            p.PalavrasChave,
            p.Areas.Select(a => a.AreaPesquisa.Nome).ToList(),
            p.Tecnologias.Select(t => t.Tecnologia?.Nome ?? "").Where(n => n.Length > 0).ToList(),
            p.VagasDisponiveis,
            cargas.GetValueOrDefault(p.Id))).ToList();

        var scores = await _matching.AvaliarCompatibilidadeAsync(tema, perfis, cancellationToken);
        var porId = professores.ToDictionary(p => p.Id);
        var jsonOpts = new JsonSerializerOptions { PropertyNamingPolicy = JsonNamingPolicy.CamelCase };

        var leads = scores
            .Where(s => s.Score >= ScoreMinimo)
            .OrderByDescending(s => s.Score)
            .Take(request.TopN)
            .Select((item, index) =>
            {
                porId.TryGetValue(item.ProfessorId, out var professor);
                return new LeadMatchDto(
                    item.ProfessorId,
                    professor?.Usuario.Nome ?? "",
                    item.Score,
                    index + 1,
                    item.Justificativa,
                    JsonSerializer.Serialize(item.Notas, jsonOpts),
                    professor?.VagasDisponiveis ?? 0,
                    professor?.Areas.Select(a => a.AreaPesquisa.Nome).ToList() ?? new List<string>(),
                    professor?.Tecnologias.Select(t => t.Tecnologia?.Nome ?? "").Where(n => n.Length > 0).ToList()
                        ?? new List<string>());
            })
            .ToList();

        return Result<IReadOnlyList<LeadMatchDto>>.Ok(leads);
    }
}
