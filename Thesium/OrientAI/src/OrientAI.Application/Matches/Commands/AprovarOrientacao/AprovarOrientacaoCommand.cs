using FluentValidation;
using MediatR;
using OrientAI.Application.Common;
using OrientAI.Domain.Entities;
using OrientAI.Domain.Enums;
using OrientAI.Domain.Interfaces;

namespace OrientAI.Application.Matches.Commands.AprovarOrientacao;

public record AprovarOrientacaoCommand(
    Guid SugestaoId,
    Guid CoordenadorUsuarioId,
    string? Observacao) : IRequest<Result>;

public class AprovarOrientacaoCommandValidator : AbstractValidator<AprovarOrientacaoCommand>
{
    public AprovarOrientacaoCommandValidator()
    {
        RuleFor(x => x.SugestaoId).NotEmpty();
        RuleFor(x => x.Observacao).MaximumLength(1000);
    }
}

public class AprovarOrientacaoCommandHandler : IRequestHandler<AprovarOrientacaoCommand, Result>
{
    private readonly ISugestaoMatchRepository _sugestoes;
    private readonly IGrupoTccRepository _grupos;
    private readonly IProfessorRepository _professores;
    private readonly IDecisaoOrientacaoRepository _decisoes;
    private readonly IAlocacaoRepository _alocacoes;
    private readonly INotificacaoRepository _notificacoes;
    private readonly IUnitOfWork _uow;

    public AprovarOrientacaoCommandHandler(
        ISugestaoMatchRepository sugestoes,
        IGrupoTccRepository grupos,
        IProfessorRepository professores,
        IDecisaoOrientacaoRepository decisoes,
        IAlocacaoRepository alocacoes,
        INotificacaoRepository notificacoes,
        IUnitOfWork uow)
    {
        _sugestoes = sugestoes;
        _grupos = grupos;
        _professores = professores;
        _decisoes = decisoes;
        _alocacoes = alocacoes;
        _notificacoes = notificacoes;
        _uow = uow;
    }

    public async Task<Result> Handle(AprovarOrientacaoCommand request, CancellationToken cancellationToken)
    {
        var sugestao = await _sugestoes.ObterPorIdAsync(request.SugestaoId, cancellationToken);
        if (sugestao is null)
            return Result.Fail("Sugestão não encontrada.");

        if (sugestao.Status != StatusSugestaoMatch.Pendente)
            return Result.Fail("Sugestão não está pendente.");

        var grupo = await _grupos.ObterPorIdAsync(sugestao.GrupoTccId, cancellationToken);
        if (grupo is null)
            return Result.Fail("Grupo não encontrado.");

        if (grupo.OrientadorId.HasValue)
            return Result.Fail("Grupo já possui orientador.");

        var existente = await _alocacoes.ObterPorGrupoAsync(grupo.Id, cancellationToken);
        if (existente is not null)
            return Result.Fail("Já existe alocação para este grupo.");

        var professor = await _professores.ObterPorIdAsync(sugestao.ProfessorId, cancellationToken);
        if (professor is null || !professor.EstaElegivel())
            return Result.Fail("Professor não está elegível para orientação.");

        var ultrapassou = professor.VagasDisponiveis <= 1;

        sugestao.Aprovar();
        professor.ConsumirVaga();
        grupo.AtribuirOrientador(professor.Id);

        var outras = await _sugestoes.ListarPorGrupoAsync(grupo.Id, cancellationToken);
        foreach (var outra in outras.Where(s => s.Id != sugestao.Id && s.Status == StatusSugestaoMatch.Pendente))
            outra.Substituir();

        await _decisoes.AdicionarAsync(
            DecisaoOrientacao.Criar(sugestao.Id, request.CoordenadorUsuarioId, TipoDecisao.Aprovado, request.Observacao),
            cancellationToken);

        var alocacao = Alocacao.Criar(
            grupo.Id,
            professor.Id,
            request.CoordenadorUsuarioId,
            sugestao.Id,
            request.Observacao,
            ultrapassou);

        await _alocacoes.AdicionarAsync(alocacao, cancellationToken);
        await _uow.SaveChangesAsync(cancellationToken);

        await _alocacoes.AdicionarHistoricoAsync(
            HistoricoAlocacao.Criar(
                alocacao.Id,
                null,
                professor.Id,
                request.CoordenadorUsuarioId,
                string.IsNullOrWhiteSpace(request.Observacao)
                    ? "Alocação confirmada a partir de sugestão de match."
                    : request.Observacao,
                null,
                StatusAlocacao.Confirmada.ToString()),
            cancellationToken);

        var notificacoes = new List<Notificacao>
        {
            Notificacao.Criar(
                professor.UsuarioId,
                "Orientação confirmada",
                $"Você foi alocado como orientador do grupo \"{grupo.Titulo}\".",
                TipoNotificacao.AlocacaoConfirmada,
                "Alocacao",
                alocacao.Id)
        };

        foreach (var membro in grupo.Membros.Where(m => m.StatusConvite == StatusConviteGrupo.Aceito))
        {
            notificacoes.Add(Notificacao.Criar(
                membro.Aluno.UsuarioId,
                "Orientador definido",
                $"O grupo \"{grupo.Titulo}\" foi orientado por {professor.Usuario.Nome}.",
                TipoNotificacao.AlocacaoConfirmada,
                "GrupoTcc",
                grupo.Id));
        }

        await _notificacoes.AdicionarRangeAsync(notificacoes, cancellationToken);
        await _uow.SaveChangesAsync(cancellationToken);
        return Result.Ok();
    }
}
