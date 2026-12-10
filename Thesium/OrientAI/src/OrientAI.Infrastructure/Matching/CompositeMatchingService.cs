using Microsoft.Extensions.Configuration;
using Microsoft.Extensions.Logging;
using OrientAI.Application.Interfaces;
using OrientAI.Application.Matches;
using OrientAI.Infrastructure.OpenAI;

namespace OrientAI.Infrastructure.Matching;

/// <summary>
/// embeddings → LLM → heurística. O ranking padrão na AWS é vetorial (Qdrant).
/// </summary>
public sealed class CompositeMatchingService : IOpenAiMatchingService
{
    private readonly EmbeddingMatchingService _embeddings;
    private readonly OpenAiMatchingService _llm;
    private readonly IConfiguration _configuration;
    private readonly ILogger<CompositeMatchingService> _logger;

    public CompositeMatchingService(
        EmbeddingMatchingService embeddings,
        OpenAiMatchingService llm,
        IConfiguration configuration,
        ILogger<CompositeMatchingService> logger)
    {
        _embeddings = embeddings;
        _llm = llm;
        _configuration = configuration;
        _logger = logger;
    }

    public async Task<IReadOnlyList<MatchScoreResult>> AvaliarCompatibilidadeAsync(
        TemaGrupoInput tema,
        IReadOnlyList<PerfilProfessorInput> professores,
        CancellationToken ct = default)
    {
        var engine = (_configuration["Matching:Engine"] ?? "auto").Trim().ToLowerInvariant();

        if (engine is "embeddings" or "auto")
        {
            try
            {
                var ranked = await _embeddings.AvaliarCompatibilidadeAsync(tema, professores, ct);
                if (ranked.Count > 0)
                    return MatchingProvenance.Marcar(ranked, "embeddings", false, null);
            }
            catch (Exception ex)
            {
                _logger.LogWarning(ex, "Matching por embeddings falhou.");
                if (engine == "embeddings")
                    return Degradar(tema, professores, "embeddings_failed");
            }
        }

        if (engine is "llm" or "auto")
            return await _llm.AvaliarCompatibilidadeAsync(tema, professores, ct);

        if (engine == "heuristic")
            return MatchingProvenance.Marcar(HeuristicMatching.Avaliar(tema, professores), "heuristic", false, null);

        return Degradar(tema, professores, "no_engine");
    }

    private IReadOnlyList<MatchScoreResult> Degradar(
        TemaGrupoInput tema,
        IReadOnlyList<PerfilProfessorInput> professores,
        string reason)
    {
        if (!MatchingProvenance.AllowSilentFallback(
                _configuration["Matching:AllowSilentFallback"],
                _configuration["ASPNETCORE_ENVIRONMENT"] ?? Environment.GetEnvironmentVariable("ASPNETCORE_ENVIRONMENT")))
            throw new MatchingDegradedException($"Matching indisponível ({reason}) e o fallback silencioso está desligado.");
        _logger.LogWarning("Matching degradado para heurística. Motivo: {Reason}", reason);
        return MatchingProvenance.Marcar(HeuristicMatching.Avaliar(tema, professores), "heuristic", true, reason);
    }
}
