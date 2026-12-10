using OrientAI.Domain.Entities;

namespace OrientAI.Domain.Interfaces;

public interface ITecnologiaRepository
{
    Task<IReadOnlyList<Tecnologia>> ListarAsync(CancellationToken ct = default);
    Task<IReadOnlyList<Tecnologia>> ObterPorIdsAsync(IEnumerable<Guid> ids, CancellationToken ct = default);
}

public interface IPropostaRepository
{
    Task<Proposta?> ObterPorIdAsync(Guid id, CancellationToken ct = default);
    Task<IReadOnlyList<Proposta>> ListarPorGrupoAsync(Guid grupoId, CancellationToken ct = default);
    Task AdicionarAsync(Proposta proposta, CancellationToken ct = default);
}

public interface IAlocacaoRepository
{
    Task<Alocacao?> ObterPorGrupoAsync(Guid grupoId, CancellationToken ct = default);
    Task AdicionarAsync(Alocacao alocacao, CancellationToken ct = default);
    Task AdicionarHistoricoAsync(HistoricoAlocacao historico, CancellationToken ct = default);
    Task<int> ContarConfirmadasAsync(Guid? periodoId, CancellationToken ct = default);
}

public interface INotificacaoRepository
{
    Task AdicionarAsync(Notificacao notificacao, CancellationToken ct = default);
    Task AdicionarRangeAsync(IEnumerable<Notificacao> notificacoes, CancellationToken ct = default);
    Task<IReadOnlyList<Notificacao>> ListarPorUsuarioAsync(Guid usuarioId, CancellationToken ct = default);
    Task<Notificacao?> ObterPorIdAsync(Guid id, CancellationToken ct = default);
}
