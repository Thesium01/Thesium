using MediatR;
using OrientAI.Application.Common;
using OrientAI.Application.Professores.Commands.AtualizarPerfil;
using OrientAI.Domain.Interfaces;

namespace OrientAI.Application.Professores.Queries.ObterProfessor;

public record ObterProfessorQuery(Guid Id) : IRequest<Result<ProfessorDto>>;
public record ObterMeuPerfilProfessorQuery(Guid UsuarioId) : IRequest<Result<ProfessorDto>>;

public class ObterProfessorQueryHandler : IRequestHandler<ObterProfessorQuery, Result<ProfessorDto>>
{
    private readonly IProfessorRepository _professores;
    public ObterProfessorQueryHandler(IProfessorRepository professores) => _professores = professores;

    public async Task<Result<ProfessorDto>> Handle(ObterProfessorQuery request, CancellationToken cancellationToken)
    {
        var p = await _professores.ObterPorIdAsync(request.Id, cancellationToken);
        return p is null
            ? Result<ProfessorDto>.Fail("Professor não encontrado.")
            : Result<ProfessorDto>.Ok(AtualizarPerfilProfessorCommandHandler.Map(p));
    }
}

public class ObterMeuPerfilProfessorQueryHandler : IRequestHandler<ObterMeuPerfilProfessorQuery, Result<ProfessorDto>>
{
    private readonly IProfessorRepository _professores;
    public ObterMeuPerfilProfessorQueryHandler(IProfessorRepository professores) => _professores = professores;

    public async Task<Result<ProfessorDto>> Handle(ObterMeuPerfilProfessorQuery request, CancellationToken cancellationToken)
    {
        var p = await _professores.ObterPorUsuarioIdAsync(request.UsuarioId, cancellationToken);
        return p is null
            ? Result<ProfessorDto>.Fail("Perfil de professor não encontrado.")
            : Result<ProfessorDto>.Ok(AtualizarPerfilProfessorCommandHandler.Map(p));
    }
}
