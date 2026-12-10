using OrientAI.Domain.Common;

namespace OrientAI.Domain.Entities;

/// <summary>Catálogo de tecnologia (conceito: Tecnologia).</summary>
public class Tecnologia : EntityBase
{
    public string Nome { get; private set; } = string.Empty;
    public string? Categoria { get; private set; }
    public bool Ativo { get; private set; } = true;

    public ICollection<ProfessorTecnologia> Professores { get; private set; } = new List<ProfessorTecnologia>();
    public ICollection<PropostaTecnologia> Propostas { get; private set; } = new List<PropostaTecnologia>();

    private Tecnologia() { }

    public static Tecnologia Criar(string nome, string? categoria = null)
    {
        return new Tecnologia
        {
            Nome = nome.Trim(),
            Categoria = categoria
        };
    }

    public void Atualizar(string nome, string? categoria)
    {
        Nome = nome.Trim();
        Categoria = categoria;
        MarcarAtualizado();
    }

    public void Ativar() { Ativo = true; MarcarAtualizado(); }
    public void Desativar() { Ativo = false; MarcarAtualizado(); }
}
