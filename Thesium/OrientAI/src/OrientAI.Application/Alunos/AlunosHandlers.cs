using FluentValidation;
using MediatR;
using OrientAI.Application.Common;
using OrientAI.Domain.Interfaces;

namespace OrientAI.Application.Alunos;

public record AlunoDto(Guid Id, Guid UsuarioId, string Nome, string Email, string? Matricula, string? Curso, string? Turma);

public record ListarAlunosQuery : IRequest<Result<IReadOnlyList<AlunoDto>>>;
public record ObterAlunoQuery(Guid Id) : IRequest<Result<AlunoDto>>;
public record ObterMeuPerfilAlunoQuery(Guid UsuarioId) : IRequest<Result<AlunoDto>>;
public record AtualizarPerfilAlunoCommand(Guid UsuarioId, string? Matricula, string? Curso, string? Turma)
    : IRequest<Result<AlunoDto>>;

public class AtualizarPerfilAlunoCommandValidator : AbstractValidator<AtualizarPerfilAlunoCommand>
{
    public AtualizarPerfilAlunoCommandValidator()
    {
        RuleFor(x => x.Matricula).MaximumLength(50);
        RuleFor(x => x.Curso).MaximumLength(100);
        RuleFor(x => x.Turma).MaximumLength(50);
    }
}

public class ListarAlunosQueryHandler : IRequestHandler<ListarAlunosQuery, Result<IReadOnlyList<AlunoDto>>>
{
    private readonly IAlunoRepository _alunos;
    public ListarAlunosQueryHandler(IAlunoRepository alunos) => _alunos = alunos;

    public async Task<Result<IReadOnlyList<AlunoDto>>> Handle(ListarAlunosQuery request, CancellationToken ct)
    {
        var lista = await _alunos.ListarAsync(ct);
        return Result<IReadOnlyList<AlunoDto>>.Ok(lista.Select(Map).ToList());
    }

    internal static AlunoDto Map(Domain.Entities.Aluno a) => new(
        a.Id, a.UsuarioId, a.Usuario?.Nome ?? string.Empty, a.Usuario?.Email ?? string.Empty,
        a.Matricula, a.Curso, a.Turma);
}

public class ObterAlunoQueryHandler : IRequestHandler<ObterAlunoQuery, Result<AlunoDto>>
{
    private readonly IAlunoRepository _alunos;
    public ObterAlunoQueryHandler(IAlunoRepository alunos) => _alunos = alunos;

    public async Task<Result<AlunoDto>> Handle(ObterAlunoQuery request, CancellationToken ct)
    {
        var a = await _alunos.ObterPorIdAsync(request.Id, ct);
        return a is null
            ? Result<AlunoDto>.Fail("Aluno não encontrado.")
            : Result<AlunoDto>.Ok(ListarAlunosQueryHandler.Map(a));
    }
}

public class ObterMeuPerfilAlunoQueryHandler : IRequestHandler<ObterMeuPerfilAlunoQuery, Result<AlunoDto>>
{
    private readonly IAlunoRepository _alunos;
    public ObterMeuPerfilAlunoQueryHandler(IAlunoRepository alunos) => _alunos = alunos;

    public async Task<Result<AlunoDto>> Handle(ObterMeuPerfilAlunoQuery request, CancellationToken ct)
    {
        var a = await _alunos.ObterPorUsuarioIdAsync(request.UsuarioId, ct);
        return a is null
            ? Result<AlunoDto>.Fail("Perfil de aluno não encontrado.")
            : Result<AlunoDto>.Ok(ListarAlunosQueryHandler.Map(a));
    }
}

public class AtualizarPerfilAlunoCommandHandler : IRequestHandler<AtualizarPerfilAlunoCommand, Result<AlunoDto>>
{
    private readonly IAlunoRepository _alunos;
    private readonly IUnitOfWork _uow;

    public AtualizarPerfilAlunoCommandHandler(IAlunoRepository alunos, IUnitOfWork uow)
    {
        _alunos = alunos;
        _uow = uow;
    }

    public async Task<Result<AlunoDto>> Handle(AtualizarPerfilAlunoCommand request, CancellationToken ct)
    {
        var a = await _alunos.ObterPorUsuarioIdAsync(request.UsuarioId, ct);
        if (a is null)
            return Result<AlunoDto>.Fail("Perfil de aluno não encontrado.");

        a.AtualizarPerfil(request.Matricula, request.Curso, request.Turma);
        await _uow.SaveChangesAsync(ct);
        return Result<AlunoDto>.Ok(ListarAlunosQueryHandler.Map(a));
    }
}
