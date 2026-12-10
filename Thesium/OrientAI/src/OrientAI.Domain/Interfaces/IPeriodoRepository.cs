using OrientAI.Domain.Entities;

namespace OrientAI.Domain.Interfaces;

public interface IPeriodoRepository
{
    Task<Periodo?> ObterAbertoAsync(CancellationToken ct = default);
    Task<Periodo?> ObterPorIdAsync(Guid id, CancellationToken ct = default);
    Task<IReadOnlyList<Periodo>> ListarAsync(CancellationToken ct = default);
}
