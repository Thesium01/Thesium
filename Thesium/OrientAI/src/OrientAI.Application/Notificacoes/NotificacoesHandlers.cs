using MediatR;
using OrientAI.Application.Common;
using OrientAI.Domain.Interfaces;

namespace OrientAI.Application.Notificacoes;

public record NotificacaoDto(
    Guid Id,
    string Titulo,
    string Mensagem,
    string Tipo,
    bool Lida,
    string? ReferenciaTipo,
    Guid? ReferenciaId,
    DateTime CriadoEm);

public record ListarNotificacoesQuery(Guid UsuarioId) : IRequest<Result<IReadOnlyList<NotificacaoDto>>>;
public record MarcarNotificacaoLidaCommand(Guid UsuarioId, Guid NotificacaoId) : IRequest<Result>;

public class ListarNotificacoesQueryHandler
    : IRequestHandler<ListarNotificacoesQuery, Result<IReadOnlyList<NotificacaoDto>>>
{
    private readonly INotificacaoRepository _notificacoes;
    public ListarNotificacoesQueryHandler(INotificacaoRepository notificacoes) => _notificacoes = notificacoes;

    public async Task<Result<IReadOnlyList<NotificacaoDto>>> Handle(ListarNotificacoesQuery request, CancellationToken ct)
    {
        var lista = await _notificacoes.ListarPorUsuarioAsync(request.UsuarioId, ct);
        var dtos = lista.Select(n => new NotificacaoDto(
            n.Id, n.Titulo, n.Mensagem, n.Tipo.ToString(), n.Lida,
            n.ReferenciaTipo, n.ReferenciaId, n.CriadoEm)).ToList();
        return Result<IReadOnlyList<NotificacaoDto>>.Ok(dtos);
    }
}

public class MarcarNotificacaoLidaCommandHandler : IRequestHandler<MarcarNotificacaoLidaCommand, Result>
{
    private readonly INotificacaoRepository _notificacoes;
    private readonly IUnitOfWork _uow;

    public MarcarNotificacaoLidaCommandHandler(INotificacaoRepository notificacoes, IUnitOfWork uow)
    {
        _notificacoes = notificacoes;
        _uow = uow;
    }

    public async Task<Result> Handle(MarcarNotificacaoLidaCommand request, CancellationToken ct)
    {
        var n = await _notificacoes.ObterPorIdAsync(request.NotificacaoId, ct);
        if (n is null || n.UsuarioId != request.UsuarioId)
            return Result.Fail("Notificação não encontrada.");

        n.MarcarLida();
        await _uow.SaveChangesAsync(ct);
        return Result.Ok();
    }
}
