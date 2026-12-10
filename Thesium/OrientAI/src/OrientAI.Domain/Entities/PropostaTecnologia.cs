namespace OrientAI.Domain.Entities;

/// <summary>N:N Proposta ↔ Tecnologia (apoio ao match técnico).</summary>
public class PropostaTecnologia
{
    public Guid PropostaId { get; private set; }
    public Guid TecnologiaId { get; private set; }

    public Proposta Proposta { get; private set; } = null!;
    public Tecnologia Tecnologia { get; private set; } = null!;

    private PropostaTecnologia() { }

    public static PropostaTecnologia Criar(Guid propostaId, Guid tecnologiaId)
    {
        return new PropostaTecnologia
        {
            PropostaId = propostaId,
            TecnologiaId = tecnologiaId
        };
    }
}
