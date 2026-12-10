using MediatR;
using Microsoft.AspNetCore.Authorization;
using Microsoft.AspNetCore.Mvc;
using OrientAI.Application.Grupos.Commands.AtualizarGrupo;
using OrientAI.Application.Grupos.Commands.CriarGrupo;
using OrientAI.Application.Grupos.Queries.ListarGrupos;
using OrientAI.Application.Grupos.Queries.ObterGrupo;

namespace OrientAI.API.Controllers;

[Route("api/grupos")]
[Authorize]
public class GruposController : ApiControllerBase
{
    private readonly IMediator _mediator;
    public GruposController(IMediator mediator) => _mediator = mediator;

    public record CriarGrupoRequest(string Titulo, string Tema, string Resumo, string? PalavrasChave);
    public record AtualizarGrupoRequest(string Titulo, string Tema, string Resumo, string? PalavrasChave);
    public record AdicionarMembroRequest(Guid AlunoId);

    [HttpGet]
    public async Task<ActionResult<IReadOnlyList<GrupoDto>>> Listar(
        [FromQuery] bool? semOrientador,
        [FromQuery] Guid? periodoId,
        CancellationToken ct)
        => FromResult(await _mediator.Send(new ListarGruposQuery(semOrientador, periodoId), ct));

    [HttpGet("{id:guid}")]
    public async Task<ActionResult<GrupoDto>> Obter(Guid id, CancellationToken ct)
        => FromResult(await _mediator.Send(new ObterGrupoQuery(id), ct));

    [HttpPost]
    [Authorize(Policy = "Aluno")]
    public async Task<ActionResult<GrupoDto>> Criar([FromBody] CriarGrupoRequest request, CancellationToken ct)
        => FromResult(await _mediator.Send(new CriarGrupoCommand(
            UsuarioId, request.Titulo, request.Tema, request.Resumo, request.PalavrasChave), ct));

    [HttpPut("{id:guid}")]
    [Authorize(Policy = "Aluno")]
    public async Task<ActionResult<GrupoDto>> Atualizar(Guid id, [FromBody] AtualizarGrupoRequest request, CancellationToken ct)
        => FromResult(await _mediator.Send(new AtualizarGrupoCommand(
            id, UsuarioId, request.Titulo, request.Tema, request.Resumo, request.PalavrasChave), ct));

    [HttpGet("{id:guid}/membros")]
    public async Task<ActionResult<IReadOnlyList<MembroDto>>> ListarMembros(Guid id, CancellationToken ct)
        => FromResult(await _mediator.Send(new ListarMembrosGrupoQuery(id), ct));

    [HttpPost("{id:guid}/membros")]
    [Authorize(Policy = "Aluno")]
    public async Task<ActionResult> AdicionarMembro(Guid id, [FromBody] AdicionarMembroRequest request, CancellationToken ct)
        => FromResult(await _mediator.Send(new AdicionarMembroGrupoCommand(id, UsuarioId, request.AlunoId), ct));
}
