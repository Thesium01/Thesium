using MediatR;
using Microsoft.AspNetCore.Authorization;
using Microsoft.AspNetCore.Mvc;
using OrientAI.Application.Periodos.Queries;

namespace OrientAI.API.Controllers;

[Route("api/periodos")]
[Authorize]
public class PeriodosController : ApiControllerBase
{
    private readonly IMediator _mediator;
    public PeriodosController(IMediator mediator) => _mediator = mediator;

    [HttpGet]
    public async Task<ActionResult<IReadOnlyList<PeriodoDto>>> Listar(CancellationToken ct)
        => FromResult(await _mediator.Send(new ListarPeriodosQuery(), ct));
}
