using MediatR;
using Microsoft.AspNetCore.Authorization;
using Microsoft.AspNetCore.Mvc;
using OrientAI.Application.Alunos;

namespace OrientAI.API.Controllers;

[Route("api/alunos")]
[Authorize]
public class AlunosController : ApiControllerBase
{
    private readonly IMediator _mediator;
    public AlunosController(IMediator mediator) => _mediator = mediator;

    public record AtualizarPerfilRequest(string? Matricula, string? Curso, string? Turma);

    [HttpGet]
    [Authorize(Policy = "Coordenador")]
    public async Task<ActionResult<IReadOnlyList<AlunoDto>>> Listar(CancellationToken ct)
        => FromResult(await _mediator.Send(new ListarAlunosQuery(), ct));

    [HttpGet("me")]
    [Authorize(Policy = "Aluno")]
    public async Task<ActionResult<AlunoDto>> MeuPerfil(CancellationToken ct)
        => FromResult(await _mediator.Send(new ObterMeuPerfilAlunoQuery(UsuarioId), ct));

    [HttpGet("{id:guid}")]
    public async Task<ActionResult<AlunoDto>> Obter(Guid id, CancellationToken ct)
        => FromResult(await _mediator.Send(new ObterAlunoQuery(id), ct));

    [HttpPut("me/perfil")]
    [Authorize(Policy = "Aluno")]
    public async Task<ActionResult<AlunoDto>> AtualizarPerfil([FromBody] AtualizarPerfilRequest request, CancellationToken ct)
        => FromResult(await _mediator.Send(new AtualizarPerfilAlunoCommand(
            UsuarioId, request.Matricula, request.Curso, request.Turma), ct));
}
