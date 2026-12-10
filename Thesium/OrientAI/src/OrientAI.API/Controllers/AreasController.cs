using MediatR;
using Microsoft.AspNetCore.Authorization;
using Microsoft.AspNetCore.Mvc;
using OrientAI.Application.Areas.Queries;

namespace OrientAI.API.Controllers;

[Route("api/areas-pesquisa")]
[Authorize]
public class AreasController : ApiControllerBase
{
    private readonly IMediator _mediator;

    public AreasController(IMediator mediator) => _mediator = mediator;

    [HttpGet]
    public async Task<ActionResult<IReadOnlyList<AreaPesquisaDto>>> Listar(CancellationToken ct)
        => FromResult(await _mediator.Send(new ListarAreasQuery(), ct));
}
