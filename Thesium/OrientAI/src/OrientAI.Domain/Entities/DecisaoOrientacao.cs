using OrientAI.Domain.Common;
using OrientAI.Domain.Enums;

namespace OrientAI.Domain.Entities;

/// <summary>
/// Registro imutável da decisão humana do coordenador.
/// A IA sugere; o coordenador decide.
/// </summary>
public class DecisaoOrientacao : EntityBase
{
    public Guid SugestaoMatchId { get; private set; }
    public Guid CoordenadorUsuarioId { get; private set; }
    public TipoDecisao Tipo { get; private set; }
    public string? Observacao { get; private set; }
    public DateTime DecididoEm { get; private set; } = DateTime.UtcNow;

    public SugestaoMatch SugestaoMatch { get; private set; } = null!;

    private DecisaoOrientacao() { }

    public static DecisaoOrientacao Criar(
        Guid sugestaoMatchId,
        Guid coordenadorUsuarioId,
        TipoDecisao tipo,
        string? observacao)
    {
        return new DecisaoOrientacao
        {
            SugestaoMatchId = sugestaoMatchId,
            CoordenadorUsuarioId = coordenadorUsuarioId,
            Tipo = tipo,
            Observacao = observacao
        };
    }
}
