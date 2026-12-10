using OrientAI.Application.Interfaces;

namespace OrientAI.Application.Matches;

/// <summary>
/// Fallback lexical (Jaccard). Usado quando embeddings/Qdrant/LLM não estão disponíveis.
/// </summary>
public static class HeuristicMatching
{
    public static IReadOnlyList<MatchScoreResult> Avaliar(
        TemaGrupoInput tema,
        IReadOnlyList<PerfilProfessorInput> professores)
    {
        var tokensTema = Tokenizar($"{tema.Titulo} {tema.Tema} {tema.Resumo} {tema.PalavrasChave} {tema.Objetivos}");
        var techsGrupo = tema.Tecnologias.Select(t => t.Trim().ToLowerInvariant()).Where(t => t.Length > 0).ToHashSet();

        return professores.Select(p =>
        {
            var tokensProf = Tokenizar($"{p.Nome} {p.Biografia} {p.PalavrasChave} {string.Join(' ', p.Areas)}");
            var tematica = JaccardPercent(tokensTema, tokensProf);

            var techsProf = p.Tecnologias.Select(t => t.Trim().ToLowerInvariant()).Where(t => t.Length > 0).ToHashSet();
            var tecnologias = techsGrupo.Count == 0 || techsProf.Count == 0
                ? JaccardPercent(tokensTema, Tokenizar(string.Join(' ', p.Tecnologias)))
                : JaccardPercent(techsGrupo, techsProf);

            var tokensExp = Tokenizar($"{p.Biografia} {p.PalavrasChave} {string.Join(' ', p.Areas)} {string.Join(' ', p.Tecnologias)}");
            var experiencia = JaccardPercent(tokensTema, tokensExp);

            var notas = MatchScoreCalculator.Montar(tematica, tecnologias, experiencia, tema.Areas, p);
            var score = MatchScoreCalculator.CalcularFinal(notas);

            var comuns = tokensTema.Intersect(tokensProf).Take(5).ToList();
            var justificativa = comuns.Count > 0
                ? $"Sobreposição de termos: {string.Join(", ", comuns)}. Score ponderado: {score}."
                : $"Baixa sobreposição lexical; score ponderado {score}. Revisão manual recomendada.";

            return new MatchScoreResult(p.ProfessorId, score, justificativa, notas, "heuristic", false, null);
        })
        .OrderByDescending(x => x.Score)
        .ToList();
    }

    private static decimal JaccardPercent(HashSet<string> a, HashSet<string> b)
    {
        if (a.Count == 0 || b.Count == 0) return 0;
        var inter = a.Intersect(b).Count();
        var uni = a.Union(b).Count();
        return uni == 0 ? 0 : Math.Round((decimal)inter / uni * 100m, 2);
    }

    private static HashSet<string> Tokenizar(string texto) =>
        texto.ToLowerInvariant()
            .Split([' ', ',', '.', ';', ':', '-', '_', '/', '\\', '\n', '\r', '\t'],
                StringSplitOptions.RemoveEmptyEntries | StringSplitOptions.TrimEntries)
            .Where(t => t.Length > 3)
            .ToHashSet();
}
