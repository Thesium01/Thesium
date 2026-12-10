using FluentValidation;
using MediatR;
using OrientAI.Application.Common;
using OrientAI.Domain.Entities;
using OrientAI.Domain.Enums;
using OrientAI.Domain.Interfaces;

namespace OrientAI.Application.Matches.Commands.RejeitarOrientacao;

public record RejeitarOrientacaoCommand(
    Guid SugestaoId,
    Guid CoordenadorUsuarioId,
    string? Observacao) : IRequest<Result>;

public class RejeitarOrientacaoCommandValidator : AbstractValidator<RejeitarOrientacaoCommand>
{
    public RejeitarOrientacaoCommandValidator()
    {
        RuleFor(x => x.SugestaoId).NotEmpty();
        RuleFor(x => x.Observacao).MaximumLength(1000);
    }
}

public class RejeitarOrientacaoCommandHandler : IRequestHandler<RejeitarOrientacaoCommand, Result>
{
    private readonly ISugestaoMatchRepository _sugestoes;
    private readonly IDecisaoOrientacaoRepository _decisoes;
    private readonly IUnitOfWork _uow;

    public RejeitarOrientacaoCommandHandler(
        ISugestaoMatchRepository sugestoes,
        IDecisaoOrientacaoRepository decisoes,
        IUnitOfWork uow)
    {
        _sugestoes = sugestoes;
        _decisoes = decisoes;
        _uow = uow;
    }

    public async Task<Result> Handle(RejeitarOrientacaoCommand request, CancellationToken cancellationToken)
    {
        var sugestao = await _sugestoes.ObterPorIdAsync(request.SugestaoId, cancellationToken);
        if (sugestao is null)
            return Result.Fail("Sugestão não encontrada.");

        if (sugestao.Status != StatusSugestaoMatch.Pendente)
            return Result.Fail("Sugestão não está pendente.");

        sugestao.Rejeitar();

        await _decisoes.AdicionarAsync(
            DecisaoOrientacao.Criar(sugestao.Id, request.CoordenadorUsuarioId, TipoDecisao.Rejeitado, request.Observacao),
            cancellationToken);

        await _uow.SaveChangesAsync(cancellationToken);
        return Result.Ok();
    }
}
