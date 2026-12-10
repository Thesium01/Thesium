using FluentValidation;
using MediatR;
using OrientAI.Application.Auth.Commands.Registrar;
using OrientAI.Application.Common;
using OrientAI.Application.Interfaces;
using OrientAI.Domain.Interfaces;

namespace OrientAI.Application.Auth.Commands.Login;

public record LoginCommand(string Email, string Senha) : IRequest<Result<AuthResponseDto>>;

public class LoginCommandValidator : AbstractValidator<LoginCommand>
{
    public LoginCommandValidator()
    {
        RuleFor(x => x.Email).NotEmpty().EmailAddress();
        RuleFor(x => x.Senha).NotEmpty();
    }
}

public class LoginCommandHandler : IRequestHandler<LoginCommand, Result<AuthResponseDto>>
{
    private readonly IUsuarioRepository _usuarios;
    private readonly IPasswordHasher _hasher;
    private readonly ITokenService _tokens;
    private readonly IUnitOfWork _uow;

    public LoginCommandHandler(
        IUsuarioRepository usuarios,
        IPasswordHasher hasher,
        ITokenService tokens,
        IUnitOfWork uow)
    {
        _usuarios = usuarios;
        _hasher = hasher;
        _tokens = tokens;
        _uow = uow;
    }

    public async Task<Result<AuthResponseDto>> Handle(LoginCommand request, CancellationToken cancellationToken)
    {
        var usuario = await _usuarios.ObterPorEmailAsync(request.Email, cancellationToken);
        if (usuario is null || !_hasher.Verificar(request.Senha, usuario.SenhaHash))
            return Result<AuthResponseDto>.Fail("Credenciais inválidas.");

        if (!usuario.Ativo)
            return Result<AuthResponseDto>.Fail("Usuário inativo.");

        if (usuario.Bloqueado)
            return Result<AuthResponseDto>.Fail("Usuário bloqueado. Contate a coordenação.");

        usuario.RegistrarAcesso();
        var token = _tokens.GerarToken(usuario.Id, usuario.Email, usuario.Nome, usuario.Perfil);
        await _uow.SaveChangesAsync(cancellationToken);
        return Result<AuthResponseDto>.Ok(new AuthResponseDto(
            usuario.Id, usuario.Nome, usuario.Email, usuario.Perfil.ToString(), token, usuario.DeveTrocarSenha));
    }
}
