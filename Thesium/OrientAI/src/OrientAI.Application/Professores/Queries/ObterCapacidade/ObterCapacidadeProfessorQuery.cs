using MediatR;
using OrientAI.Application.Common;
using OrientAI.Domain.Interfaces;

namespace OrientAI.Application.Professores.Queries.ObterCapacidade;

public record ObterCapacidadeProfessorQuery(Guid ProfessorId)
    : IRequest<Result<ProfessorCapacidadeDto>>;

public record ObterMinhaCapacidadeProfessorQuery(Guid UsuarioId)
    : IRequest<Result<ProfessorCapacidadeDto>>;

public record ProfessorCapacidadeDto(
    Guid ProfessorId,
    int CapacidadeTotal,
    int OrientacoesAtivas,
    int VagasDisponiveis,
    bool AceitaOrientacao,
    bool Ativo);

public class ObterCapacidadeProfessorQueryHandler
    : IRequestHandler<ObterCapacidadeProfessorQuery, Result<ProfessorCapacidadeDto>>
{
    private readonly IProfessorRepository _professores;
    private readonly IGrupoTccRepository _grupos;

    public ObterCapacidadeProfessorQueryHandler(
        IProfessorRepository professores,
        IGrupoTccRepository grupos)
    {
        _professores = professores;
        _grupos = grupos;
    }

    public async Task<Result<ProfessorCapacidadeDto>> Handle(
        ObterCapacidadeProfessorQuery request,
        CancellationToken cancellationToken)
    {
        var professor = await _professores.ObterPorIdAsync(request.ProfessorId, cancellationToken);
        if (professor is null)
            return Result<ProfessorCapacidadeDto>.Fail("Professor não encontrado.");

        var cargas = await _grupos.ContarOrientacoesPorProfessoresAsync(
            new[] { professor.Id }, cancellationToken);
        var ativas = cargas.GetValueOrDefault(professor.Id);
        var ativo = professor.Usuario?.Ativo ?? true;

        return Result<ProfessorCapacidadeDto>.Ok(new ProfessorCapacidadeDto(
            professor.Id,
            professor.VagasDisponiveis + ativas,
            ativas,
            professor.VagasDisponiveis,
            professor.AceitaOrientacao,
            ativo));
    }
}

public class ObterMinhaCapacidadeProfessorQueryHandler
    : IRequestHandler<ObterMinhaCapacidadeProfessorQuery, Result<ProfessorCapacidadeDto>>
{
    private readonly IProfessorRepository _professores;
    private readonly IMediator _mediator;

    public ObterMinhaCapacidadeProfessorQueryHandler(IProfessorRepository professores, IMediator mediator)
    {
        _professores = professores;
        _mediator = mediator;
    }

    public async Task<Result<ProfessorCapacidadeDto>> Handle(
        ObterMinhaCapacidadeProfessorQuery request,
        CancellationToken cancellationToken)
    {
        var professor = await _professores.ObterPorUsuarioIdAsync(request.UsuarioId, cancellationToken);
        if (professor is null)
            return Result<ProfessorCapacidadeDto>.Fail("Perfil de professor não encontrado.");
        return await _mediator.Send(new ObterCapacidadeProfessorQuery(professor.Id), cancellationToken);
    }
}
