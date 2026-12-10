using FluentValidation;
using MediatR;
using OrientAI.Application.Common;
using OrientAI.Domain.Entities;
using OrientAI.Domain.Interfaces;

namespace OrientAI.Application.Grupos.Commands.CriarGrupo;

public record CriarGrupoCommand(
    Guid UsuarioId,
    string Titulo,
    string Tema,
    string Resumo,
    string? PalavrasChave) : IRequest<Result<GrupoDto>>;

public record GrupoDto(
    Guid Id,
    string Titulo,
    string Tema,
    string Resumo,
    string? PalavrasChave,
    string Status,
    Guid? OrientadorId,
    Guid? PeriodoId);

public class CriarGrupoCommandValidator : AbstractValidator<CriarGrupoCommand>
{
    public CriarGrupoCommandValidator()
    {
        RuleFor(x => x.Titulo).NotEmpty().MaximumLength(200);
        RuleFor(x => x.Tema).NotEmpty().MaximumLength(300);
        RuleFor(x => x.Resumo).NotEmpty().MaximumLength(4000);
    }
}

public class CriarGrupoCommandHandler : IRequestHandler<CriarGrupoCommand, Result<GrupoDto>>
{
    private readonly IAlunoRepository _alunos;
    private readonly IGrupoTccRepository _grupos;
    private readonly IPeriodoRepository _periodos;
    private readonly IUnitOfWork _uow;

    public CriarGrupoCommandHandler(
        IAlunoRepository alunos,
        IGrupoTccRepository grupos,
        IPeriodoRepository periodos,
        IUnitOfWork uow)
    {
        _alunos = alunos;
        _grupos = grupos;
        _periodos = periodos;
        _uow = uow;
    }

    public async Task<Result<GrupoDto>> Handle(CriarGrupoCommand request, CancellationToken cancellationToken)
    {
        var aluno = await _alunos.ObterPorUsuarioIdAsync(request.UsuarioId, cancellationToken);
        if (aluno is null)
            return Result<GrupoDto>.Fail("Somente alunos podem criar grupos de TCC.");

        var periodoAberto = await _periodos.ObterAbertoAsync(cancellationToken);

        var grupo = GrupoTcc.Criar(
            request.Titulo,
            request.Tema,
            request.Resumo,
            request.PalavrasChave,
            aluno.Id,
            periodoAberto?.Id);

        await _grupos.AdicionarAsync(grupo, cancellationToken);
        await _uow.SaveChangesAsync(cancellationToken);

        return Result<GrupoDto>.Ok(Map(grupo));
    }

    internal static GrupoDto Map(GrupoTcc g) => new(
        g.Id, g.Titulo, g.Tema, g.Resumo, g.PalavrasChave, g.Status.ToString(), g.OrientadorId, g.PeriodoId);
}
