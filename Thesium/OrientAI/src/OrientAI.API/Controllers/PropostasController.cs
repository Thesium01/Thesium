using MediatR;
using Microsoft.AspNetCore.Authorization;
using Microsoft.AspNetCore.Mvc;
using OrientAI.Application.Propostas;

namespace OrientAI.API.Controllers;

[Route("api/propostas")]
[Authorize]
public class PropostasController : ApiControllerBase
{
    private readonly IMediator _mediator;
    public PropostasController(IMediator mediator) => _mediator = mediator;

    public record PropostaRequest(
        Guid? GrupoId,
        string Titulo,
        string Problema,
        string Objetivo,
        string Resumo,
        Guid AreaPrincipalId,
        Guid? PreferenciaProfessorId,
        List<Guid>? TecnologiaIds);

    [HttpGet("grupo/{grupoId:guid}")]
    public async Task<ActionResult<IReadOnlyList<PropostaDto>>> ListarPorGrupo(Guid grupoId, CancellationToken ct)
        => FromResult(await _mediator.Send(new ListarPropostasPorGrupoQuery(grupoId), ct));

    [HttpGet("{id:guid}")]
    public async Task<ActionResult<PropostaDto>> Obter(Guid id, CancellationToken ct)
        => FromResult(await _mediator.Send(new ObterPropostaQuery(id), ct));

    [HttpPost]
    [Authorize(Policy = "Aluno")]
    public async Task<ActionResult<PropostaDto>> Criar([FromBody] PropostaRequest request, CancellationToken ct)
    {
        if (request.GrupoId is null || request.GrupoId == Guid.Empty)
            return BadRequest(new { erro = "grupoId é obrigatório." });

        return FromResult(await _mediator.Send(new CriarPropostaCommand(
            UsuarioId,
            request.GrupoId.Value,
            request.Titulo,
            request.Problema,
            request.Objetivo,
            request.Resumo,
            request.AreaPrincipalId,
            request.PreferenciaProfessorId,
            request.TecnologiaIds ?? new List<Guid>()), ct));
    }

    [HttpPut("{id:guid}")]
    [Authorize(Policy = "Aluno")]
    public async Task<ActionResult<PropostaDto>> Atualizar(Guid id, [FromBody] PropostaRequest request, CancellationToken ct)
        => FromResult(await _mediator.Send(new AtualizarPropostaCommand(
            UsuarioId,
            id,
            request.Titulo,
            request.Problema,
            request.Objetivo,
            request.Resumo,
            request.AreaPrincipalId,
            request.PreferenciaProfessorId,
            request.TecnologiaIds ?? new List<Guid>()), ct));

    [HttpPost("{id:guid}/enviar")]
    [Authorize(Policy = "Aluno")]
    public async Task<ActionResult<PropostaDto>> Enviar(Guid id, CancellationToken ct)
        => FromResult(await _mediator.Send(new EnviarPropostaCommand(UsuarioId, id), ct));
}
