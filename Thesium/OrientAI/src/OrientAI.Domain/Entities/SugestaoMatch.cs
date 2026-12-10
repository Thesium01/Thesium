using OrientAI.Domain.Common;
using OrientAI.Domain.Enums;

namespace OrientAI.Domain.Entities;

/// <summary>Sugestão de match IA (conceito: Match). Tabela: SugestoesMatch.</summary>
public class SugestaoMatch : EntityBase
{
    public Guid GrupoTccId { get; private set; }
    public Guid ProfessorId { get; private set; }
    public decimal Score { get; private set; }
    public int Ranking { get; private set; }
    public string JustificativaIa { get; private set; } = string.Empty;
    /// <summary>JSON com notas parciais (temática, técnica, área, experiência...).</summary>
    public string? NotasParciaisJson { get; private set; }
    public StatusSugestaoMatch Status { get; private set; } = StatusSugestaoMatch.Pendente;
    public Guid GeradoPorUsuarioId { get; private set; }

    public GrupoTcc GrupoTcc { get; private set; } = null!;
    public Professor Professor { get; private set; } = null!;
    public DecisaoOrientacao? Decisao { get; private set; }
    public Alocacao? Alocacao { get; private set; }

    private SugestaoMatch() { }

    public static SugestaoMatch Criar(
        Guid grupoTccId,
        Guid professorId,
        decimal score,
        int ranking,
        string justificativaIa,
        Guid geradoPorUsuarioId,
        string? notasParciaisJson = null)
    {
        return new SugestaoMatch
        {
            GrupoTccId = grupoTccId,
            ProfessorId = professorId,
            Score = Math.Clamp(score, 0, 100),
            Ranking = ranking,
            JustificativaIa = justificativaIa,
            NotasParciaisJson = notasParciaisJson,
            GeradoPorUsuarioId = geradoPorUsuarioId,
            Status = StatusSugestaoMatch.Pendente
        };
    }

    public void Aprovar()
    {
        if (Status != StatusSugestaoMatch.Pendente)
            throw new InvalidOperationException("Somente sugestões pendentes podem ser aprovadas.");

        Status = StatusSugestaoMatch.Aprovada;
        MarcarAtualizado();
    }

    public void Rejeitar()
    {
        if (Status != StatusSugestaoMatch.Pendente)
            throw new InvalidOperationException("Somente sugestões pendentes podem ser rejeitadas.");

        Status = StatusSugestaoMatch.Rejeitada;
        MarcarAtualizado();
    }

    public void Substituir()
    {
        Status = StatusSugestaoMatch.Substituida;
        MarcarAtualizado();
    }
}
