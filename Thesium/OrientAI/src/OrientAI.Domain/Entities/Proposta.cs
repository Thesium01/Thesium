using OrientAI.Domain.Common;
using OrientAI.Domain.Enums;

namespace OrientAI.Domain.Entities;

/// <summary>Proposta formal de TCC do grupo (conceito: Proposta).</summary>
public class Proposta : EntityBase
{
    public Guid GrupoTccId { get; private set; }
    public string Titulo { get; private set; } = string.Empty;
    public string Problema { get; private set; } = string.Empty;
    public string Objetivo { get; private set; } = string.Empty;
    public string Resumo { get; private set; } = string.Empty;
    public Guid AreaPrincipalId { get; private set; }
    public Guid? PreferenciaProfessorId { get; private set; }
    public StatusProposta Status { get; private set; } = StatusProposta.Rascunho;
    public int Versao { get; private set; } = 1;
    public DateTime? DataEnvio { get; private set; }

    public GrupoTcc GrupoTcc { get; private set; } = null!;
    public AreaPesquisa AreaPrincipal { get; private set; } = null!;
    public Professor? PreferenciaProfessor { get; private set; }
    public ICollection<PropostaTecnologia> Tecnologias { get; private set; } = new List<PropostaTecnologia>();

    private Proposta() { }

    public static Proposta Criar(
        Guid grupoTccId,
        string titulo,
        string problema,
        string objetivo,
        string resumo,
        Guid areaPrincipalId,
        Guid? preferenciaProfessorId = null)
    {
        return new Proposta
        {
            GrupoTccId = grupoTccId,
            Titulo = titulo.Trim(),
            Problema = problema.Trim(),
            Objetivo = objetivo.Trim(),
            Resumo = resumo.Trim(),
            AreaPrincipalId = areaPrincipalId,
            PreferenciaProfessorId = preferenciaProfessorId,
            Status = StatusProposta.Rascunho,
            Versao = 1
        };
    }

    public void Atualizar(
        string titulo,
        string problema,
        string objetivo,
        string resumo,
        Guid areaPrincipalId,
        Guid? preferenciaProfessorId)
    {
        if (Status is not (StatusProposta.Rascunho or StatusProposta.Arquivada))
            throw new InvalidOperationException("Somente rascunhos podem ser editados.");

        Titulo = titulo.Trim();
        Problema = problema.Trim();
        Objetivo = objetivo.Trim();
        Resumo = resumo.Trim();
        AreaPrincipalId = areaPrincipalId;
        PreferenciaProfessorId = preferenciaProfessorId;
        MarcarAtualizado();
    }

    public void Enviar()
    {
        if (Status is not (StatusProposta.Rascunho or StatusProposta.Arquivada))
            throw new InvalidOperationException("Somente rascunhos podem ser enviados.");

        Status = StatusProposta.Enviada;
        DataEnvio = DateTime.UtcNow;
        MarcarAtualizado();
    }

    public void MarcarEmAnalise()
    {
        Status = StatusProposta.EmAnalise;
        MarcarAtualizado();
    }
}
