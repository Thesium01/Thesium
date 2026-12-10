using MediatR;
using Microsoft.AspNetCore.Authorization;
using Microsoft.AspNetCore.Mvc;
using OrientAI.Application.Dashboard.Queries;

namespace OrientAI.API.Controllers;

[Route("api/dashboard")]
[Authorize]
public class DashboardController : ApiControllerBase
{
    private readonly IMediator _mediator;
    public DashboardController(IMediator mediator) => _mediator = mediator;

    [HttpGet("coordenador")]
    [Authorize(Policy = "Coordenador")]
    public async Task<ActionResult<DashboardCoordenadorDto>> Coordenador(
        [FromQuery] Guid? periodoId,
        CancellationToken ct)
        => FromResult(await _mediator.Send(new ObterDashboardCoordenadorQuery(periodoId), ct));
}
