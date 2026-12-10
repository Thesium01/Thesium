using FluentValidation;
using MediatR;
using OrientAI.Application.Common;
using OrientAI.Application.Interfaces;
using OrientAI.Domain.Entities;
using OrientAI.Domain.Enums;
using OrientAI.Domain.Interfaces;

namespace OrientAI.Application.Auth.Commands.Registrar;

public record RegistrarCommand(
    string Nome,
    string Email,
    string Senha,
    PerfilUsuario Perfil,
    string? Matricula = null,
    string? Curso = null) : IRequest<Result<AuthResponseDto>>;

public record AuthResponseDto(
    Guid UsuarioId,
    string Nome,
    string Email,
    string Perfil,
    string Token,
    bool DeveTrocarSenha = false);

public class RegistrarCommandValidator : AbstractValidator<RegistrarCommand>
{
    public RegistrarCommandValidator()
    {
        RuleFor(x => x.Nome).NotEmpty().MaximumLength(150);
        RuleFor(x => x.Email).NotEmpty().EmailAddress();
        RuleFor(x => x.Senha).NotEmpty().MinimumLength(6);
        RuleFor(x => x.Perfil).IsInEnum()
            .Must(p => p is PerfilUsuario.Aluno or PerfilUsuario.Professor or PerfilUsuario.Coordenador)
            .WithMessage("Perfil inválido para registro.");
    }
}

public class RegistrarCommandHandler : IRequestHandler<RegistrarCommand, Result<AuthResponseDto>>
{
    private readonly IUsuarioRepository _usuarios;
    private readonly IAlunoRepository _alunos;
    private readonly IProfessorRepository _professores;
    private readonly IPasswordHasher _hasher;
    private readonly ITokenService _tokens;
    private readonly IUnitOfWork _uow;

    public RegistrarCommandHandler(
        IUsuarioRepository usuarios,
        IAlunoRepository alunos,
        IProfessorRepository professores,
        IPasswordHasher hasher,
        ITokenService tokens,
        IUnitOfWork uow)
    {
        _usuarios = usuarios;
        _alunos = alunos;
        _professores = professores;
        _hasher = hasher;
        _tokens = tokens;
        _uow = uow;
    }

    public async Task<Result<AuthResponseDto>> Handle(RegistrarCommand request, CancellationToken cancellationToken)
    {
        if (await _usuarios.EmailExisteAsync(request.Email, cancellationToken))
            return Result<AuthResponseDto>.Fail("E-mail já cadastrado.");

        var usuario = Usuario.Criar(request.Nome, request.Email, _hasher.Hash(request.Senha), request.Perfil);
        await _usuarios.AdicionarAsync(usuario, cancellationToken);

        if (request.Perfil == PerfilUsuario.Aluno)
            await _alunos.AdicionarAsync(Aluno.Criar(usuario.Id, request.Matricula, request.Curso), cancellationToken);

        if (request.Perfil == PerfilUsuario.Professor)
            await _professores.AdicionarAsync(Professor.Criar(usuario.Id), cancellationToken);

        await _uow.SaveChangesAsync(cancellationToken);

        var token = _tokens.GerarToken(usuario.Id, usuario.Email, usuario.Nome, usuario.Perfil);
        return Result<AuthResponseDto>.Ok(new AuthResponseDto(
            usuario.Id, usuario.Nome, usuario.Email, usuario.Perfil.ToString(), token, false));
    }
}
