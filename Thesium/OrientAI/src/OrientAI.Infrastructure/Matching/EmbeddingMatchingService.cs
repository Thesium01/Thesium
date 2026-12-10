using Microsoft.Extensions.Logging;
using OrientAI.Application.Interfaces;
using OrientAI.Application.Matches;

namespace OrientAI.Infrastructure.Matching;

/// <summary>
/// Ranking semântico: embeddings (Ollama, Voyage ou Jina) persistidos e consultados no Qdrant.
/// Área, vagas e balanceamento continuam determinísticos.
/// </summary>
public sealed class EmbeddingMatchingService
{
    private readonly IEmbeddingClient _embeddings;
    private readonly IVectorIndex _index;
    private readonly ILogger<EmbeddingMatchingService> _logger;

    public EmbeddingMatchingService(
        IEmbeddingClient embeddings,
        IVectorIndex index,
        ILogger<EmbeddingMatchingService> logger)
    {
        _embeddings = embeddings;
        _index = index;
        _logger = logger;
    }

    public async Task<IReadOnlyList<MatchScoreResult>> AvaliarCompatibilidadeAsync(
        TemaGrupoInput tema,
        IReadOnlyList<PerfilProfessorInput> professores,
        CancellationToken ct = default)
    {
        if (professores.Count == 0)
            return [];

        var groupTheme = Join(tema.Titulo, tema.Tema, tema.Resumo, tema.PalavrasChave, tema.Objetivos, string.Join(' ', tema.Areas));
        var groupTech = tema.Tecnologias.Count > 0 ? string.Join(", ", tema.Tecnologias) : groupTheme;
        var groupExp = Join(tema.Tema, tema.Resumo, tema.Objetivos, tema.PalavrasChave);

        var queryTexts = new List<string> { groupTheme, groupTech, groupExp };
        var documentTexts = new List<string>(professores.Count * 3);
        foreach (var professor in professores)
        {
            documentTexts.Add(ThemeText(professor));
            documentTexts.Add(TechText(professor));
            documentTexts.Add(ExpText(professor));
        }

        var queryVectors = await _embeddings.EmbedManyAsync(queryTexts, EmbeddingInputKind.Query, ct);
        var documentVectors = await _embeddings.EmbedManyAsync(documentTexts, EmbeddingInputKind.Document, ct);
        if (queryVectors.Count != queryTexts.Count || documentVectors.Count != documentTexts.Count)
            throw new InvalidOperationException(
                $"Embeddings: esperado {queryTexts.Count + documentTexts.Count} vetores, " +
                $"veio {queryVectors.Count + documentVectors.Count}.");

        var queryTheme = queryVectors[0];
        var queryTech = queryVectors[1];
        var queryExp = queryVectors[2];
        if (queryTheme.Count == 0)
            throw new InvalidOperationException("Embedding do tema do grupo veio vazio.");

        var dimensions = queryTheme.Count;
        await _index.EnsureCollectionAsync(dimensions, ct);

        var points = new List<ProfessorVectorPoint>(professores.Count);
        for (var i = 0; i < professores.Count; i++)
        {
            var professor = professores[i];
            var offset = i * 3;
            points.Add(new ProfessorVectorPoint(
                professor.ProfessorId,
                Pad(documentVectors[offset], dimensions),
                Pad(documentVectors[offset + 1], dimensions),
                Pad(documentVectors[offset + 2], dimensions),
                professor.Nome));
        }

        await _index.UpsertProfessorsAsync(points, ct);

        var limit = professores.Count;
        var themeHits = await _index.SearchAsync("theme", queryTheme, limit, ct);
        var techHits = await _index.SearchAsync("technical", queryTech, limit, ct);
        var expHits = await _index.SearchAsync("experience", queryExp, limit, ct);

        var themeById = themeHits.ToDictionary(h => h.ProfessorId, h => h.Score);
        var techById = techHits.ToDictionary(h => h.ProfessorId, h => h.Score);
        var expById = expHits.ToDictionary(h => h.ProfessorId, h => h.Score);

        _logger.LogInformation(
            "Matching vetorial via Qdrant modelo {Model} ({Dimensions}d) para {Count} professores.",
            _embeddings.ModelName, dimensions, professores.Count);

        return professores.Select(professor =>
        {
            var tematica = ToPercent(themeById.GetValueOrDefault(professor.ProfessorId));
            var tecnologias = ToPercent(techById.GetValueOrDefault(professor.ProfessorId));
            var experiencia = ToPercent(expById.GetValueOrDefault(professor.ProfessorId));
            var notas = MatchScoreCalculator.Montar(tematica, tecnologias, experiencia, tema.Areas, professor);
            var score = MatchScoreCalculator.CalcularFinal(notas);
            var justificativa =
                $"Ranking por embeddings ({_embeddings.ModelName}) no Qdrant: " +
                $"temática {tematica:0.##}, tecnologias {tecnologias:0.##}, experiência {experiencia:0.##}. " +
                $"Score ponderado {score}.";
            return new MatchScoreResult(professor.ProfessorId, score, justificativa, notas, "embeddings", false, null);
        })
        .OrderByDescending(x => x.Score)
        .ToList();
    }

    private static IReadOnlyList<float> Pad(IReadOnlyList<float> vector, int dimensions)
    {
        if (vector.Count == 0)
            return UnitEpsilon(dimensions);
        IReadOnlyList<float> padded = vector.Count == dimensions
            ? vector
            : vector.Count > dimensions
                ? vector.Take(dimensions).ToArray()
                : vector.Concat(Enumerable.Repeat(0f, dimensions - vector.Count)).ToArray();
        return padded.All(v => v == 0f) ? UnitEpsilon(dimensions) : padded;
    }

    private static IReadOnlyList<float> UnitEpsilon(int dimensions)
    {
        var vector = new float[Math.Max(1, dimensions)];
        vector[0] = 1e-6f;
        return vector;
    }

    private static decimal ToPercent(float cosine) =>
        Math.Round((decimal)Math.Clamp(cosine, 0f, 1f) * 100m, 2);

    private static string ThemeText(PerfilProfessorInput p) =>
        Join(p.Nome, string.Join(", ", p.Areas), p.PalavrasChave, p.Biografia);

    private static string TechText(PerfilProfessorInput p) =>
        p.Tecnologias.Count > 0 ? string.Join(", ", p.Tecnologias) : ThemeText(p);

    private static string ExpText(PerfilProfessorInput p) =>
        Join(p.Biografia, p.PalavrasChave, string.Join(", ", p.Areas), string.Join(", ", p.Tecnologias));

    private static string Join(params string?[] parts) =>
        string.Join(" ", parts.Where(p => !string.IsNullOrWhiteSpace(p)));
}
