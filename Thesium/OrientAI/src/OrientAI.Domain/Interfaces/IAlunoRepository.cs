using OrientAI.Domain.Entities;

namespace OrientAI.Domain.Interfaces;

public interface IAlunoRepository
{
    Task<Aluno?> ObterPorIdAsync(Guid id, CancellationToken ct = default);
    Task<Aluno?> ObterPorUsuarioIdAsync(Guid usuarioId, CancellationToken ct = default);
    Task<IReadOnlyList<Aluno>> ListarAsync(CancellationToken ct = default);
    Task AdicionarAsync(Aluno aluno, CancellationToken ct = default);
}
