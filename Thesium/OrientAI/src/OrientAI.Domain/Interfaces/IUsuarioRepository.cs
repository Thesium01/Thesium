using OrientAI.Domain.Entities;

namespace OrientAI.Domain.Interfaces;

public interface IUsuarioRepository
{
    Task<Usuario?> ObterPorEmailAsync(string email, CancellationToken ct = default);
    Task<Usuario?> ObterPorIdAsync(Guid id, CancellationToken ct = default);
    Task AdicionarAsync(Usuario usuario, CancellationToken ct = default);
    Task<bool> EmailExisteAsync(string email, CancellationToken ct = default);
    Task<(IReadOnlyList<Usuario> Items, int Total)> ListarPaginadoAsync(
        string? search, int skip, int take, CancellationToken ct = default);
}
