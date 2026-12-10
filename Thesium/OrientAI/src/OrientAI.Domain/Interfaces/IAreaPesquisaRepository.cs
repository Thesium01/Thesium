using OrientAI.Domain.Entities;

namespace OrientAI.Domain.Interfaces;

public interface IAreaPesquisaRepository
{
    Task<IReadOnlyList<AreaPesquisa>> ListarAsync(CancellationToken ct = default);
    Task<IReadOnlyList<AreaPesquisa>> ObterPorIdsAsync(IEnumerable<Guid> ids, CancellationToken ct = default);
}
