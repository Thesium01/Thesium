namespace OrientAI.Domain.Entities;

/// <summary>N:N Professor ↔ Tecnologia (conceito: ProfessorTecnologia).</summary>
public class ProfessorTecnologia
{
    public Guid ProfessorId { get; private set; }
    public Guid TecnologiaId { get; private set; }
    public byte NivelConhecimento { get; private set; } = 3;

    public Professor Professor { get; private set; } = null!;
    public Tecnologia Tecnologia { get; private set; } = null!;

    private ProfessorTecnologia() { }

    public static ProfessorTecnologia Criar(Guid professorId, Guid tecnologiaId, byte nivelConhecimento = 3)
    {
        if (nivelConhecimento is < 1 or > 5)
            throw new ArgumentOutOfRangeException(nameof(nivelConhecimento), "Nível deve ser entre 1 e 5.");

        return new ProfessorTecnologia
        {
            ProfessorId = professorId,
            TecnologiaId = tecnologiaId,
            NivelConhecimento = nivelConhecimento
        };
    }
}
