using OrientAI.Domain.Common;
using OrientAI.Domain.Enums;

namespace OrientAI.Domain.Entities;

public class Usuario : EntityBase
{
    public string Nome { get; private set; } = string.Empty;
    public string Email { get; private set; } = string.Empty;
    public string SenhaHash { get; private set; } = string.Empty;
    public PerfilUsuario Perfil { get; private set; }
    public bool Ativo { get; private set; } = true;
    public bool Bloqueado { get; private set; }
    public bool DeveTrocarSenha { get; private set; }
    public DateTime? UltimoAcessoEm { get; private set; }
    public string? AvatarUrl { get; private set; }

    public Aluno? Aluno { get; private set; }
    public Professor? Professor { get; private set; }
    public ICollection<Notificacao> Notificacoes { get; private set; } = new List<Notificacao>();

    private Usuario() { }

    public static Usuario Criar(
        string nome,
        string email,
        string senhaHash,
        PerfilUsuario perfil,
        bool deveTrocarSenha = false)
    {
        return new Usuario
        {
            Nome = nome.Trim(),
            Email = email.Trim().ToLowerInvariant(),
            SenhaHash = senhaHash,
            Perfil = perfil,
            DeveTrocarSenha = deveTrocarSenha,
            Ativo = true
        };
    }

    public void Atualizar(string nome, PerfilUsuario perfil, string? avatarUrl = null)
    {
        Nome = nome.Trim();
        Perfil = perfil;
        AvatarUrl = avatarUrl;
        MarcarAtualizado();
    }

    public void AtualizarSenha(string senhaHash, bool limparTrocaObrigatoria = true)
    {
        SenhaHash = senhaHash;
        if (limparTrocaObrigatoria)
            DeveTrocarSenha = false;
        MarcarAtualizado();
    }

    public void ForcarTrocaSenha()
    {
        DeveTrocarSenha = true;
        MarcarAtualizado();
    }

    public void Ativar() { Ativo = true; Bloqueado = false; MarcarAtualizado(); }
    public void Desativar() { Ativo = false; MarcarAtualizado(); }
    public void Bloquear() { Bloqueado = true; MarcarAtualizado(); }
    public void Desbloquear() { Bloqueado = false; MarcarAtualizado(); }
    public void RegistrarAcesso() { UltimoAcessoEm = DateTime.UtcNow; MarcarAtualizado(); }
}
