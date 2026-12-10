namespace OrientAI.Application.Interfaces;

public record TemaGrupoInput(
    Guid GrupoId,
    string Titulo,
    string Tema,
    string Resumo,
    string? PalavrasChave,
    IReadOnlyList<string> Tecnologias,
    IReadOnlyList<string> Areas,
    string? Objetivos);

public record PerfilProfessorInput(
    Guid ProfessorId,
    string Nome,
    string? Biografia,
    string? PalavrasChave,
    IReadOnlyList<string> Areas,
    IReadOnlyList<string> Tecnologias,
    int VagasDisponiveis,
    int CargaOrientacoes);

public record NotasParciais(
    decimal Tematica,
    decimal Tecnologias,
    decimal Area,
    decimal Experiencia,
    decimal Disponibilidade,
    decimal Balanceamento);

public record MatchScoreResult(
    Guid ProfessorId,
    decimal Score,
    string Justificativa,
    NotasParciais Notas,
    string Engine = "unspecified",
    bool Degraded = false,
    string? DegradedReason = null);

public interface IOpenAiMatchingService
{
    Task<IReadOnlyList<MatchScoreResult>> AvaliarCompatibilidadeAsync(
        TemaGrupoInput tema,
        IReadOnlyList<PerfilProfessorInput> professores,
        CancellationToken ct = default);
}
