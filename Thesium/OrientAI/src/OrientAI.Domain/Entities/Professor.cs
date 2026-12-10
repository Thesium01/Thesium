using OrientAI.Domain.Common;

namespace OrientAI.Domain.Entities;

public class Professor : EntityBase
{
    public Guid UsuarioId { get; private set; }
    public string? Biografia { get; private set; }
    public string? PalavrasChave { get; private set; }
    public int VagasDisponiveis { get; private set; }
    public bool AceitaOrientacao { get; private set; } = true;

    public Usuario Usuario { get; private set; } = null!;
    public ICollection<ProfessorArea> Areas { get; private set; } = new List<ProfessorArea>();
    public ICollection<ProfessorTecnologia> Tecnologias { get; private set; } = new List<ProfessorTecnologia>();
    public ICollection<SugestaoMatch> Sugestoes { get; private set; } = new List<SugestaoMatch>();

    private Professor() { }

    public static Professor Criar(Guid usuarioId, int vagasDisponiveis = 3)
    {
        return new Professor
        {
            UsuarioId = usuarioId,
            VagasDisponiveis = Math.Max(0, vagasDisponiveis)
        };
    }

    public void AtualizarPerfil(string? biografia, string? palavrasChave, int vagasDisponiveis, bool aceitaOrientacao)
    {
        Biografia = biografia;
        PalavrasChave = palavrasChave;
        VagasDisponiveis = Math.Max(0, vagasDisponiveis);
        AceitaOrientacao = aceitaOrientacao;
        MarcarAtualizado();
    }

    public bool EstaElegivel() => AceitaOrientacao && VagasDisponiveis > 0;

    public void ConsumirVaga()
    {
        if (VagasDisponiveis <= 0)
            throw new InvalidOperationException("Professor sem vagas disponíveis.");

        VagasDisponiveis--;
        MarcarAtualizado();
    }

    public string MontarPerfilTexto()
    {
        var areas = string.Join(", ", Areas.Select(a => a.AreaPesquisa.Nome));
        var techs = string.Join(", ", Tecnologias.Select(t => t.Tecnologia.Nome));
        return $"Biografia: {Biografia}. Palavras-chave: {PalavrasChave}. Áreas: {areas}. Tecnologias: {techs}";
    }
}
