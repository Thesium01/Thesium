using OrientAI.Domain.Entities;

namespace OrientAI.Domain.Interfaces;

public interface ISugestaoMatchRepository
{
    Task<SugestaoMatch?> ObterPorIdAsync(Guid id, CancellationToken ct = default);
    Task<IReadOnlyList<SugestaoMatch>> ListarPorGrupoAsync(Guid grupoId, CancellationToken ct = default);
    Task<IReadOnlyList<SugestaoMatch>> ListarPendentesAsync(CancellationToken ct = default);
    Task AdicionarRangeAsync(IEnumerable<SugestaoMatch> sugestoes, CancellationToken ct = default);
    Task SubstituirPendentesDoGrupoAsync(Guid grupoId, CancellationToken ct = default);
}
