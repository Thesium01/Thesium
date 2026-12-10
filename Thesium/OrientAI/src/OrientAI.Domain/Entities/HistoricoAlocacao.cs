using OrientAI.Domain.Common;

namespace OrientAI.Domain.Entities;

/// <summary>Histórico de mudanças de alocação (conceito: Historico).</summary>
public class HistoricoAlocacao : EntityBase
{
    public Guid AlocacaoId { get; private set; }
    public Guid? ProfessorAnteriorId { get; private set; }
    public Guid ProfessorNovoId { get; private set; }
    public Guid UsuarioId { get; private set; }
    public string Motivo { get; private set; } = string.Empty;
    public string? StatusAnterior { get; private set; }
    public string? StatusNovo { get; private set; }
    public DateTime DataAlteracao { get; private set; } = DateTime.UtcNow;

    public Alocacao Alocacao { get; private set; } = null!;
    public Professor? ProfessorAnterior { get; private set; }
    public Professor ProfessorNovo { get; private set; } = null!;
    public Usuario Usuario { get; private set; } = null!;

    private HistoricoAlocacao() { }

    public static HistoricoAlocacao Criar(
        Guid alocacaoId,
        Guid? professorAnteriorId,
        Guid professorNovoId,
        Guid usuarioId,
        string motivo,
        string? statusAnterior = null,
        string? statusNovo = null)
    {
        if (string.IsNullOrWhiteSpace(motivo) || motivo.Trim().Length < 5)
            throw new ArgumentException("Motivo deve ter ao menos 5 caracteres.", nameof(motivo));

        return new HistoricoAlocacao
        {
            AlocacaoId = alocacaoId,
            ProfessorAnteriorId = professorAnteriorId,
            ProfessorNovoId = professorNovoId,
            UsuarioId = usuarioId,
            Motivo = motivo.Trim(),
            StatusAnterior = statusAnterior,
            StatusNovo = statusNovo
        };
    }
}
