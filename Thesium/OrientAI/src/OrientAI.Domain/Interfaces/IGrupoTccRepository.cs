using OrientAI.Domain.Entities;

namespace OrientAI.Domain.Interfaces;

public interface IGrupoTccRepository
{
    Task<GrupoTcc?> ObterPorIdAsync(Guid id, CancellationToken ct = default);
    Task<IReadOnlyList<GrupoTcc>> ListarAsync(CancellationToken ct = default);
    Task<IReadOnlyList<GrupoTcc>> ListarPorOrientadorAsync(Guid professorId, CancellationToken ct = default);
    Task AdicionarAsync(GrupoTcc grupo, CancellationToken ct = default);
    Task<Dictionary<Guid, int>> ContarOrientacoesPorProfessoresAsync(
        IEnumerable<Guid> professorIds,
        CancellationToken ct = default);
    Task AdicionarMembroAsync(MembroGrupo membro, CancellationToken ct = default);
    Task<IReadOnlyList<MembroGrupo>> ListarMembrosAsync(Guid grupoId, CancellationToken ct = default);
}
