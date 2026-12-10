using OrientAI.Application.Interfaces;

namespace OrientAI.Application.Matches;

public sealed class MatchingDegradedException : InvalidOperationException
{
    public MatchingDegradedException(string message) : base(message) { }
}

public static class MatchingProvenance
{
    public static bool AllowSilentFallback(string? configuredFlag, string? environment)
    {
        if (!string.IsNullOrWhiteSpace(configuredFlag))
            return configuredFlag.Equals("true", StringComparison.OrdinalIgnoreCase) || configuredFlag == "1";
        return !string.Equals(environment, "Production", StringComparison.OrdinalIgnoreCase);
    }

    public static IReadOnlyList<MatchScoreResult> Marcar(
        IEnumerable<MatchScoreResult> itens,
        string engine,
        bool degraded,
        string? reason) =>
        itens.Select(item => item with
        {
            Engine = engine,
            Degraded = degraded,
            DegradedReason = reason
        }).ToList();
}
