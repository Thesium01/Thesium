using OrientAI.Domain.Entities;

namespace OrientAI.Domain.Interfaces;

public interface IProfessorRepository
{
    Task<Professor?> ObterPorIdAsync(Guid id, CancellationToken ct = default);
    Task<Professor?> ObterPorUsuarioIdAsync(Guid usuarioId, CancellationToken ct = default);
    Task<IReadOnlyList<Professor>> ListarElegiveisAsync(CancellationToken ct = default);
    Task<IReadOnlyList<Professor>> ListarTodosAsync(CancellationToken ct = default);
    Task AdicionarAsync(Professor professor, CancellationToken ct = default);
}
