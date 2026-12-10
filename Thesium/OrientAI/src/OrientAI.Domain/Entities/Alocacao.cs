using OrientAI.Domain.Common;
using OrientAI.Domain.Enums;

namespace OrientAI.Domain.Entities;

/// <summary>
/// Alocação oficial de orientador ao grupo (conceito: Alocacao).
/// Complementa DecisaoOrientacao (auditoria da decisão) e GrupoTcc.OrientadorId.
/// </summary>
public class Alocacao : EntityBase
{
    public Guid GrupoTccId { get; private set; }
    public Guid ProfessorId { get; private set; }
    public Guid? SugestaoMatchId { get; private set; }
    public Guid AprovadoPorUsuarioId { get; private set; }
    public StatusAlocacao Status { get; private set; } = StatusAlocacao.Pendente;
    public string? Justificativa { get; private set; }
    public bool UltrapassouLimite { get; private set; }
    public DateTime? DataAprovacao { get; private set; }

    public GrupoTcc GrupoTcc { get; private set; } = null!;
    public Professor Professor { get; private set; } = null!;
    public SugestaoMatch? SugestaoMatch { get; private set; }
    public Usuario AprovadoPor { get; private set; } = null!;
    public ICollection<HistoricoAlocacao> Historicos { get; private set; } = new List<HistoricoAlocacao>();

    private Alocacao() { }

    public static Alocacao Criar(
        Guid grupoTccId,
        Guid professorId,
        Guid aprovadoPorUsuarioId,
        Guid? sugestaoMatchId = null,
        string? justificativa = null,
        bool ultrapassouLimite = false)
    {
        return new Alocacao
        {
            GrupoTccId = grupoTccId,
            ProfessorId = professorId,
            AprovadoPorUsuarioId = aprovadoPorUsuarioId,
            SugestaoMatchId = sugestaoMatchId,
            Justificativa = justificativa,
            UltrapassouLimite = ultrapassouLimite,
            Status = StatusAlocacao.Confirmada,
            DataAprovacao = DateTime.UtcNow
        };
    }

    public void Cancelar(string motivo)
    {
        Status = StatusAlocacao.Cancelada;
        Justificativa = motivo;
        MarcarAtualizado();
    }
}
