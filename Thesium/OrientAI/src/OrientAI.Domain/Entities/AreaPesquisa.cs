using OrientAI.Domain.Common;

namespace OrientAI.Domain.Entities;

/// <summary>Área de pesquisa (conceito: Area). Tabela: AreasPesquisa.</summary>
public class AreaPesquisa : EntityBase
{
    public string Nome { get; private set; } = string.Empty;
    public string? Descricao { get; private set; }
    public bool Ativo { get; private set; } = true;

    public ICollection<ProfessorArea> Professores { get; private set; } = new List<ProfessorArea>();
    public ICollection<Proposta> Propostas { get; private set; } = new List<Proposta>();

    private AreaPesquisa() { }

    public static AreaPesquisa Criar(string nome, string? descricao = null)
    {
        return new AreaPesquisa
        {
            Nome = nome.Trim(),
            Descricao = descricao
        };
    }

    public void Atualizar(string nome, string? descricao)
    {
        Nome = nome.Trim();
        Descricao = descricao;
        MarcarAtualizado();
    }

    public void Ativar() { Ativo = true; MarcarAtualizado(); }
    public void Desativar() { Ativo = false; MarcarAtualizado(); }
}
