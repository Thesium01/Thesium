using OrientAI.Domain.Entities;

namespace OrientAI.Domain.Interfaces;

public interface ICatalogoAdminRepository
{
    Task<IReadOnlyList<Curso>> ListarCursosAsync(CancellationToken ct = default);
    Task<Curso?> ObterCursoAsync(Guid id, CancellationToken ct = default);
    Task AdicionarCursoAsync(Curso curso, CancellationToken ct = default);

    Task<IReadOnlyList<Turma>> ListarTurmasAsync(Guid? cursoId, CancellationToken ct = default);
    Task<Turma?> ObterTurmaAsync(Guid id, CancellationToken ct = default);
    Task AdicionarTurmaAsync(Turma turma, CancellationToken ct = default);

    Task<IReadOnlyList<LinhaPesquisa>> ListarLinhasAsync(CancellationToken ct = default);
    Task<LinhaPesquisa?> ObterLinhaAsync(Guid id, CancellationToken ct = default);
    Task AdicionarLinhaAsync(LinhaPesquisa linha, CancellationToken ct = default);

    Task AdicionarPeriodoAsync(Periodo periodo, CancellationToken ct = default);
    Task AdicionarAreaAsync(AreaPesquisa area, CancellationToken ct = default);
    Task AdicionarTecnologiaAsync(Tecnologia tech, CancellationToken ct = default);

    Task<ConfiguracaoSistema?> ObterConfigAsync(string chave, CancellationToken ct = default);
    Task AdicionarConfigAsync(ConfiguracaoSistema cfg, CancellationToken ct = default);
    Task AdicionarAuditoriaAsync(AuditoriaLog log, CancellationToken ct = default);
    Task<(IReadOnlyList<AuditoriaLog> Items, int Total)> ListarAuditoriaAsync(int skip, int take, CancellationToken ct = default);
    Task AdicionarTokenAsync(UsuarioToken token, CancellationToken ct = default);
    Task<UsuarioToken?> ObterTokenAsync(string token, CancellationToken ct = default);
    Task AdicionarEmailAsync(EmailOutbox email, CancellationToken ct = default);
    Task<(IReadOnlyList<EmailOutbox> Items, int Total)> ListarEmailsAsync(int skip, int take, CancellationToken ct = default);

    Task AdicionarDocumentoAsync(DocumentoProposta doc, CancellationToken ct = default);
    Task<IReadOnlyList<DocumentoProposta>> ListarDocumentosAsync(Guid propostaId, CancellationToken ct = default);
    Task AdicionarComentarioAsync(ComentarioProposta c, CancellationToken ct = default);
    Task<IReadOnlyList<ComentarioProposta>> ListarComentariosAsync(Guid propostaId, CancellationToken ct = default);
}
