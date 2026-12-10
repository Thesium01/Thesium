namespace OrientAI.Domain.Entities;

/// <summary>N:N Professor ↔ Area (conceito: ProfessorArea). Tabela: ProfessoresAreas.</summary>
public class ProfessorArea
{
    public Guid ProfessorId { get; private set; }
    public Guid AreaPesquisaId { get; private set; }
    public byte NivelConhecimento { get; private set; } = 3;

    public Professor Professor { get; private set; } = null!;
    public AreaPesquisa AreaPesquisa { get; private set; } = null!;

    private ProfessorArea() { }

    public static ProfessorArea Criar(Guid professorId, Guid areaPesquisaId, byte nivelConhecimento = 3)
    {
        if (nivelConhecimento is < 1 or > 5)
            throw new ArgumentOutOfRangeException(nameof(nivelConhecimento), "Nível deve ser entre 1 e 5.");

        return new ProfessorArea
        {
            ProfessorId = professorId,
            AreaPesquisaId = areaPesquisaId,
            NivelConhecimento = nivelConhecimento
        };
    }
}
