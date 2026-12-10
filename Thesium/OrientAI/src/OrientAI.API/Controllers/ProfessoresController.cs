using MediatR;
using Microsoft.AspNetCore.Authorization;
using Microsoft.AspNetCore.Mvc;
using OrientAI.Application.Professores.Commands.AtualizarPerfil;
using OrientAI.Application.Professores.Queries.ListarOrientacoes;
using OrientAI.Application.Professores.Queries.ListarProfessores;
using OrientAI.Application.Professores.Queries.ObterCapacidade;
using OrientAI.Application.Professores.Queries.ObterProfessor;

namespace OrientAI.API.Controllers;

[Route("api/professores")]
[Authorize]
public class ProfessoresController : ApiControllerBase
{
    private readonly IMediator _mediator;

    public ProfessoresController(IMediator mediator) => _mediator = mediator;

    public record AtualizarPerfilRequest(
        string? Biografia,
        string? PalavrasChave,
        int VagasDisponiveis,
        bool AceitaOrientacao,
        List<Guid> AreaIds,
        List<Guid>? TecnologiaIds);

    [HttpGet]
    public async Task<ActionResult<IReadOnlyList<ProfessorDto>>> Listar(
        [FromQuery] bool? comVagas,
        [FromQuery] string? area,
        [FromQuery] string? tecnologia,
        [FromQuery] string? busca,
        CancellationToken ct)
        => FromResult(await _mediator.Send(new ListarProfessoresQuery(comVagas, area, tecnologia, busca), ct));

    [HttpGet("me")]
    [Authorize(Policy = "Professor")]
    public async Task<ActionResult<ProfessorDto>> MeuPerfil(CancellationToken ct)
        => FromResult(await _mediator.Send(new ObterMeuPerfilProfessorQuery(UsuarioId), ct));

    [HttpGet("me/capacidade")]
    [Authorize(Policy = "Professor")]
    public async Task<ActionResult<ProfessorCapacidadeDto>> MinhaCapacidade(CancellationToken ct)
        => FromResult(await _mediator.Send(new ObterMinhaCapacidadeProfessorQuery(UsuarioId), ct));

    [HttpGet("me/orientacoes")]
    [Authorize(Policy = "Professor")]
    public async Task<ActionResult<IReadOnlyList<OrientacaoResumoDto>>> MinhasOrientacoes(CancellationToken ct)
        => FromResult(await _mediator.Send(new ListarMinhasOrientacoesProfessorQuery(UsuarioId), ct));

    [HttpGet("{id:guid}/capacidade")]
    public async Task<ActionResult<ProfessorCapacidadeDto>> Capacidade(Guid id, CancellationToken ct)
        => FromResult(await _mediator.Send(new ObterCapacidadeProfessorQuery(id), ct));

    [HttpGet("{id:guid}/orientacoes")]
    public async Task<ActionResult<IReadOnlyList<OrientacaoResumoDto>>> Orientacoes(Guid id, CancellationToken ct)
        => FromResult(await _mediator.Send(new ListarOrientacoesProfessorQuery(id), ct));

    [HttpGet("{id:guid}")]
    public async Task<ActionResult<ProfessorDto>> Obter(Guid id, CancellationToken ct)
        => FromResult(await _mediator.Send(new ObterProfessorQuery(id), ct));

    [HttpPut("me/perfil")]
    [Authorize(Policy = "Professor")]
    public async Task<ActionResult<ProfessorDto>> AtualizarPerfil(
        [FromBody] AtualizarPerfilRequest request,
        CancellationToken ct)
        => FromResult(await _mediator.Send(new AtualizarPerfilProfessorCommand(
            UsuarioId,
            request.Biografia,
            request.PalavrasChave,
            request.VagasDisponiveis,
            request.AceitaOrientacao,
            request.AreaIds ?? new List<Guid>(),
            request.TecnologiaIds ?? new List<Guid>()), ct));
}
