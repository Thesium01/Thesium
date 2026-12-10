using MediatR;
using Microsoft.AspNetCore.Authorization;
using Microsoft.AspNetCore.Mvc;
using OrientAI.Application.Tecnologias.Queries;

namespace OrientAI.API.Controllers;

[Route("api/tecnologias")]
[Authorize]
public class TecnologiasController : ApiControllerBase
{
    private readonly IMediator _mediator;
    public TecnologiasController(IMediator mediator) => _mediator = mediator;

    [HttpGet]
    public async Task<ActionResult<IReadOnlyList<TecnologiaDto>>> Listar(CancellationToken ct)
        => FromResult(await _mediator.Send(new ListarTecnologiasQuery(), ct));
}
