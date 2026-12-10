using FluentValidation;
using MediatR;
using OrientAI.Application.Common;
using OrientAI.Domain.Entities;
using OrientAI.Domain.Interfaces;

namespace OrientAI.Application.Professores.Commands.AtualizarPerfil;

public record AtualizarPerfilProfessorCommand(
    Guid UsuarioId,
    string? Biografia,
    string? PalavrasChave,
    int VagasDisponiveis,
    bool AceitaOrientacao,
    IReadOnlyList<Guid> AreaIds,
    IReadOnlyList<Guid> TecnologiaIds) : IRequest<Result<ProfessorDto>>;

public record ProfessorDto(
    Guid Id,
    Guid UsuarioId,
    string Nome,
    string? Biografia,
    string? PalavrasChave,
    int VagasDisponiveis,
    bool AceitaOrientacao,
    IReadOnlyList<string> Areas,
    IReadOnlyList<string> Tecnologias);

public class AtualizarPerfilProfessorCommandValidator : AbstractValidator<AtualizarPerfilProfessorCommand>
{
    public AtualizarPerfilProfessorCommandValidator()
    {
        RuleFor(x => x.VagasDisponiveis).GreaterThanOrEqualTo(0);
        RuleFor(x => x.Biografia).MaximumLength(2000);
        RuleFor(x => x.PalavrasChave).MaximumLength(500);
    }
}

public class AtualizarPerfilProfessorCommandHandler
    : IRequestHandler<AtualizarPerfilProfessorCommand, Result<ProfessorDto>>
{
    private readonly IProfessorRepository _professores;
    private readonly IAreaPesquisaRepository _areas;
    private readonly ITecnologiaRepository _tecnologias;
    private readonly IUnitOfWork _uow;

    public AtualizarPerfilProfessorCommandHandler(
        IProfessorRepository professores,
        IAreaPesquisaRepository areas,
        ITecnologiaRepository tecnologias,
        IUnitOfWork uow)
    {
        _professores = professores;
        _areas = areas;
        _tecnologias = tecnologias;
        _uow = uow;
    }

    public async Task<Result<ProfessorDto>> Handle(
        AtualizarPerfilProfessorCommand request,
        CancellationToken cancellationToken)
    {
        var professor = await _professores.ObterPorUsuarioIdAsync(request.UsuarioId, cancellationToken);
        if (professor is null)
            return Result<ProfessorDto>.Fail("Perfil de professor não encontrado.");

        var areas = await _areas.ObterPorIdsAsync(request.AreaIds, cancellationToken);
        if (areas.Count != request.AreaIds.Distinct().Count())
            return Result<ProfessorDto>.Fail("Uma ou mais áreas de pesquisa são inválidas.");

        var techs = await _tecnologias.ObterPorIdsAsync(request.TecnologiaIds, cancellationToken);
        if (techs.Count != request.TecnologiaIds.Distinct().Count())
            return Result<ProfessorDto>.Fail("Uma ou mais tecnologias são inválidas.");

        professor.AtualizarPerfil(
            request.Biografia,
            request.PalavrasChave,
            request.VagasDisponiveis,
            request.AceitaOrientacao);

        professor.Areas.Clear();
        foreach (var area in areas)
            professor.Areas.Add(ProfessorArea.Criar(professor.Id, area.Id));

        professor.Tecnologias.Clear();
        foreach (var tech in techs)
            professor.Tecnologias.Add(ProfessorTecnologia.Criar(professor.Id, tech.Id));

        await _uow.SaveChangesAsync(cancellationToken);

        return Result<ProfessorDto>.Ok(Map(professor));
    }

    internal static ProfessorDto Map(Professor p) => new(
        p.Id,
        p.UsuarioId,
        p.Usuario?.Nome ?? string.Empty,
        p.Biografia,
        p.PalavrasChave,
        p.VagasDisponiveis,
        p.AceitaOrientacao,
        p.Areas.Select(a => a.AreaPesquisa?.Nome ?? string.Empty).Where(n => n.Length > 0).ToList(),
        p.Tecnologias.Select(t => t.Tecnologia?.Nome ?? string.Empty).Where(n => n.Length > 0).ToList());
}
