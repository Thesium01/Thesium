using MediatR;
using Microsoft.AspNetCore.Authorization;
using Microsoft.AspNetCore.Mvc;
using OrientAI.Application.Notificacoes;

namespace OrientAI.API.Controllers;

[Route("api/notificacoes")]
[Authorize]
public class NotificacoesController : ApiControllerBase
{
    private readonly IMediator _mediator;
    public NotificacoesController(IMediator mediator) => _mediator = mediator;

    [HttpGet]
    public async Task<ActionResult<IReadOnlyList<NotificacaoDto>>> Listar(CancellationToken ct)
        => FromResult(await _mediator.Send(new ListarNotificacoesQuery(UsuarioId), ct));

    [HttpPost("{id:guid}/lida")]
    public async Task<ActionResult> MarcarLida(Guid id, CancellationToken ct)
        => FromResult(await _mediator.Send(new MarcarNotificacaoLidaCommand(UsuarioId, id), ct));
}
