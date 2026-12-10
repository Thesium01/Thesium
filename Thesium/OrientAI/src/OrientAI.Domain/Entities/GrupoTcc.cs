using OrientAI.Domain.Common;
using OrientAI.Domain.Enums;

namespace OrientAI.Domain.Entities;

/// <summary>Grupo de TCC (conceito: Grupo). Tabela: GruposTcc.</summary>
public class GrupoTcc : EntityBase
{
    public string Titulo { get; private set; } = string.Empty;
    public string Tema { get; private set; } = string.Empty;
    public string Resumo { get; private set; } = string.Empty;
    public string? PalavrasChave { get; private set; }
    public StatusGrupo Status { get; private set; } = StatusGrupo.AguardandoOrientador;
    public Guid? PeriodoId { get; private set; }
    public Guid? OrientadorId { get; private set; }
    public Guid CriadoPorAlunoId { get; private set; }

    public Periodo? Periodo { get; private set; }
    public Professor? Orientador { get; private set; }
    public Aluno CriadoPorAluno { get; private set; } = null!;
    public ICollection<MembroGrupo> Membros { get; private set; } = new List<MembroGrupo>();
    public ICollection<SugestaoMatch> Sugestoes { get; private set; } = new List<SugestaoMatch>();
    public ICollection<Proposta> Propostas { get; private set; } = new List<Proposta>();
    public Alocacao? Alocacao { get; private set; }

    private GrupoTcc() { }

    public static GrupoTcc Criar(
        string titulo,
        string tema,
        string resumo,
        string? palavrasChave,
        Guid criadoPorAlunoId,
        Guid? periodoId = null)
    {
        var grupo = new GrupoTcc
        {
            Titulo = titulo.Trim(),
            Tema = tema.Trim(),
            Resumo = resumo.Trim(),
            PalavrasChave = palavrasChave,
            CriadoPorAlunoId = criadoPorAlunoId,
            PeriodoId = periodoId,
            Status = StatusGrupo.AguardandoOrientador
        };

        grupo.Membros.Add(MembroGrupo.Criar(grupo.Id, criadoPorAlunoId, ehLider: true));
        return grupo;
    }

    public void AtualizarDados(string titulo, string tema, string resumo, string? palavrasChave)
    {
        if (OrientadorId.HasValue)
            throw new InvalidOperationException("Não é possível editar um grupo já orientado.");

        Titulo = titulo.Trim();
        Tema = tema.Trim();
        Resumo = resumo.Trim();
        PalavrasChave = palavrasChave;
        MarcarAtualizado();
    }

    public void VincularPeriodo(Guid periodoId)
    {
        PeriodoId = periodoId;
        MarcarAtualizado();
    }

    public void MarcarEmAnalise()
    {
        Status = StatusGrupo.EmAnalise;
        MarcarAtualizado();
    }

    public void AtribuirOrientador(Guid professorId)
    {
        if (OrientadorId.HasValue)
            throw new InvalidOperationException("Grupo já possui orientador.");

        OrientadorId = professorId;
        Status = StatusGrupo.Orientado;
        MarcarAtualizado();
    }

    public string MontarTemaTexto() =>
        $"Título: {Titulo}. Tema: {Tema}. Resumo: {Resumo}. Palavras-chave: {PalavrasChave}";
}
