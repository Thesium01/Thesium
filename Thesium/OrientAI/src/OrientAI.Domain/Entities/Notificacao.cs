using OrientAI.Domain.Common;
using OrientAI.Domain.Enums;

namespace OrientAI.Domain.Entities;

/// <summary>Notificação in-app (conceito: Notificacao).</summary>
public class Notificacao : EntityBase
{
    public Guid UsuarioId { get; private set; }
    public string Titulo { get; private set; } = string.Empty;
    public string Mensagem { get; private set; } = string.Empty;
    public TipoNotificacao Tipo { get; private set; }
    public bool Lida { get; private set; }
    public string? ReferenciaTipo { get; private set; }
    public Guid? ReferenciaId { get; private set; }
    public DateTime? DataLeitura { get; private set; }

    public Usuario Usuario { get; private set; } = null!;

    private Notificacao() { }

    public static Notificacao Criar(
        Guid usuarioId,
        string titulo,
        string mensagem,
        TipoNotificacao tipo,
        string? referenciaTipo = null,
        Guid? referenciaId = null)
    {
        return new Notificacao
        {
            UsuarioId = usuarioId,
            Titulo = titulo.Trim(),
            Mensagem = mensagem.Trim(),
            Tipo = tipo,
            ReferenciaTipo = referenciaTipo,
            ReferenciaId = referenciaId
        };
    }

    public void MarcarLida()
    {
        Lida = true;
        DataLeitura = DateTime.UtcNow;
        MarcarAtualizado();
    }
}
