namespace OrientAI.Application.Interfaces;

public record VectorSearchHit(Guid ProfessorId, float Score);

public interface IVectorIndex
{
    Task EnsureCollectionAsync(int dimensions, CancellationToken ct = default);

    Task UpsertProfessorsAsync(
        IReadOnlyList<ProfessorVectorPoint> points,
        CancellationToken ct = default);

    Task<IReadOnlyList<VectorSearchHit>> SearchAsync(
        string vectorName,
        IReadOnlyList<float> query,
        int limit,
        CancellationToken ct = default);
}

public record ProfessorVectorPoint(
    Guid ProfessorId,
    IReadOnlyList<float> Theme,
    IReadOnlyList<float> Technical,
    IReadOnlyList<float> Experience,
    string Nome);
