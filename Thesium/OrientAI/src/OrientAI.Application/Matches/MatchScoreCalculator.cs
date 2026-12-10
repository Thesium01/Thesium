using OrientAI.Application.Interfaces;

namespace OrientAI.Application.Matches;

public static class MatchScoreCalculator
{
    public const decimal PesoTematica = 0.40m;
    public const decimal PesoTecnologias = 0.25m;
    public const decimal PesoArea = 0.15m;
    public const decimal PesoExperiencia = 0.10m;
    public const decimal PesoDisponibilidade = 0.05m;
    public const decimal PesoBalanceamento = 0.05m;

    public record Pesos(
        decimal Tematica = PesoTematica,
        decimal Tecnologias = PesoTecnologias,
        decimal Area = PesoArea,
        decimal Experiencia = PesoExperiencia,
        decimal Disponibilidade = PesoDisponibilidade,
        decimal Balanceamento = PesoBalanceamento);

    public static decimal CalcularFinal(NotasParciais n, Pesos? pesos = null)
    {
        var p = pesos ?? new Pesos();
        return Math.Round(
            p.Tematica * Clamp(n.Tematica)
            + p.Tecnologias * Clamp(n.Tecnologias)
            + p.Area * Clamp(n.Area)
            + p.Experiencia * Clamp(n.Experiencia)
            + p.Disponibilidade * Clamp(n.Disponibilidade)
            + p.Balanceamento * Clamp(n.Balanceamento),
            2);
    }

    public static decimal CalcularArea(IReadOnlyList<string> areasGrupo, IReadOnlyList<string> areasProfessor)
    {
        var a = Normalize(areasGrupo);
        var b = Normalize(areasProfessor);
        if (a.Count == 0 || b.Count == 0)
            return 0;

        var inter = a.Intersect(b, StringComparer.OrdinalIgnoreCase).Count();
        var uni = a.Union(b, StringComparer.OrdinalIgnoreCase).Count();
        return uni == 0 ? 0 : Math.Round((decimal)inter / uni * 100m, 2);
    }

    public static decimal CalcularDisponibilidade(int vagasDisponiveis) =>
        vagasDisponiveis switch
        {
            <= 0 => 0,
            1 => 40,
            2 => 70,
            _ => 100
        };

    public static decimal CalcularBalanceamento(int cargaOrientacoes) =>
        cargaOrientacoes switch
        {
            <= 0 => 100,
            1 => 80,
            2 => 60,
            3 => 40,
            _ => 20
        };

    public static NotasParciais Montar(
        decimal tematica,
        decimal tecnologias,
        decimal experiencia,
        IReadOnlyList<string> areasGrupo,
        PerfilProfessorInput professor)
    {
        var area = CalcularArea(areasGrupo, professor.Areas);
        var disponibilidade = CalcularDisponibilidade(professor.VagasDisponiveis);
        var balanceamento = CalcularBalanceamento(professor.CargaOrientacoes);

        return new NotasParciais(
            Clamp(tematica),
            Clamp(tecnologias),
            area,
            Clamp(experiencia),
            disponibilidade,
            balanceamento);
    }

    private static decimal Clamp(decimal value) => Math.Clamp(value, 0, 100);

    private static HashSet<string> Normalize(IReadOnlyList<string> items) =>
        items
            .Where(x => !string.IsNullOrWhiteSpace(x))
            .Select(x => x.Trim().ToLowerInvariant())
            .ToHashSet(StringComparer.OrdinalIgnoreCase);
}
