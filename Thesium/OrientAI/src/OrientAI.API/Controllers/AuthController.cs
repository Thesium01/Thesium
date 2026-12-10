using MediatR;
using Microsoft.AspNetCore.Mvc;
using OrientAI.Application.Auth.Commands.Login;
using OrientAI.Application.Auth.Commands.Registrar;
using OrientAI.Domain.Enums;

namespace OrientAI.API.Controllers;

[Route("api/auth")]
public class AuthController : ApiControllerBase
{
    private readonly IMediator _mediator;

    public AuthController(IMediator mediator) => _mediator = mediator;

    public record LoginRequest(string Email, string Senha);
    public record RegistrarRequest(
        string Nome,
        string Email,
        string Senha,
        PerfilUsuario Perfil,
        string? Matricula,
        string? Curso);

    [HttpPost("login")]
    public async Task<ActionResult<AuthResponseDto>> Login([FromBody] LoginRequest request, CancellationToken ct)
        => FromResult(await _mediator.Send(new LoginCommand(request.Email, request.Senha), ct));

    [HttpPost("register")]
    public async Task<ActionResult<AuthResponseDto>> Register([FromBody] RegistrarRequest request, CancellationToken ct)
        => FromResult(await _mediator.Send(new RegistrarCommand(
            request.Nome, request.Email, request.Senha, request.Perfil, request.Matricula, request.Curso), ct));
}
