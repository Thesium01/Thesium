using System.Text.Json;
using FluentValidation;
using MediatR;
using OrientAI.Application.Common;
using OrientAI.Application.Interfaces;
using OrientAI.Domain.Entities;
using OrientAI.Domain.Enums;
using OrientAI.Domain.Interfaces;

namespace OrientAI.Application.Matches.Commands.GerarSugestoes;

public record GerarSugestoesMatchCommand(Guid GrupoId, Guid CoordenadorUsuarioId, int TopN = 5)
    : IRequest<Result<IReadOnlyList<SugestaoMatchDto>>>;

public record SugestaoMatchDto(
    Guid Id,
    Guid GrupoTccId,
    Guid ProfessorId,
    string ProfessorNome,
    decimal Score,
    int Ranking,
    string JustificativaIa,
    string Status,
    string? NotasParciaisJson);

public class GerarSugestoesMatchCommandValidator : AbstractValidator<GerarSugestoesMatchCommand>
{
    public GerarSugestoesMatchCommandValidator()
    {
        RuleFor(x => x.GrupoId).NotEmpty();
        RuleFor(x => x.TopN).InclusiveBetween(1, 10);
    }
}

public class GerarSugestoesMatchCommandHandler
    : IRequestHandler<GerarSugestoesMatchCommand, Result<IReadOnlyList<SugestaoMatchDto>>>
{
    private readonly IGrupoTccRepository _grupos;
    private readonly IProfessorRepository _professores;
    private readonly ISugestaoMatchRepository _sugestoes;
    private readonly INotificacaoRepository _notificacoes;
    private readonly IUsuarioRepository _usuarios;
    private readonly IOpenAiMatchingService _openAi;
    private readonly IUnitOfWork _uow;

    public GerarSugestoesMatchCommandHandler(
        IGrupoTccRepository grupos,
        IProfessorRepository professores,
        ISugestaoMatchRepository sugestoes,
        INotificacaoRepository notificacoes,
        IUsuarioRepository usuarios,
        IOpenAiMatchingService openAi,
        IUnitOfWork uow)
    {
        _grupos = grupos;
        _professores = professores;
        _sugestoes = sugestoes;
        _notificacoes = notificacoes;
        _usuarios = usuarios;
        _openAi = openAi;
        _uow = uow;
    }

    public async Task<Result<IReadOnlyList<SugestaoMatchDto>>> Handle(
        GerarSugestoesMatchCommand request,
        CancellationToken cancellationToken)
    {
        var grupo = await _grupos.ObterPorIdAsync(request.GrupoId, cancellationToken);
        if (grupo is null)
            return Result<IReadOnlyList<SugestaoMatchDto>>.Fail("Grupo não encontrado.");

        if (grupo.Status == StatusGrupo.Orientado)
            return Result<IReadOnlyList<SugestaoMatchDto>>.Fail("Grupo já possui orientador.");

        var elegiveis = await _professores.ListarElegiveisAsync(cancellationToken);
        if (elegiveis.Count == 0)
            return Result<IReadOnlyList<SugestaoMatchDto>>.Fail("Não há professores elegíveis para match.");

        var cargas = await _grupos.ContarOrientacoesPorProfessoresAsync(
            elegiveis.Select(p => p.Id), cancellationToken);

        var proposta = grupo.Propostas
            .OrderByDescending(p => p.Versao)
            .FirstOrDefault();

        var techsGrupo = proposta?.Tecnologias
            .Select(t => t.Tecnologia?.Nome ?? string.Empty)
            .Where(n => n.Length > 0)
            .ToList() ?? new List<string>();

        var areasGrupo = proposta?.AreaPrincipal is not null
            ? new List<string> { proposta.AreaPrincipal.Nome }
            : SplitKeywords(grupo.PalavrasChave);

        var tema = new TemaGrupoInput(
            grupo.Id,
            grupo.Titulo,
            grupo.Tema,
            grupo.Resumo,
            grupo.PalavrasChave,
            techsGrupo,
            areasGrupo,
            proposta?.Objetivo);

        var perfis = elegiveis.Select(p => new PerfilProfessorInput(
            p.Id,
            p.Usuario.Nome,
            p.Biografia,
            p.PalavrasChave,
            p.Areas.Select(a => a.AreaPesquisa.Nome).ToList(),
            p.Tecnologias.Select(t => t.Tecnologia.Nome).ToList(),
            p.VagasDisponiveis,
            cargas.GetValueOrDefault(p.Id))).ToList();

        var scores = await _openAi.AvaliarCompatibilidadeAsync(tema, perfis, cancellationToken);
        var top = scores
            .OrderByDescending(s => s.Score)
            .Take(request.TopN)
            .ToList();

        if (top.Count == 0)
            return Result<IReadOnlyList<SugestaoMatchDto>>.Fail("A IA não retornou sugestões.");

        await _sugestoes.SubstituirPendentesDoGrupoAsync(grupo.Id, cancellationToken);

        var entidades = new List<SugestaoMatch>();
        for (var i = 0; i < top.Count; i++)
        {
            var item = top[i];
            var notasJson = JsonSerializer.Serialize(item.Notas, new JsonSerializerOptions
            {
                PropertyNamingPolicy = JsonNamingPolicy.CamelCase
            });
            entidades.Add(SugestaoMatch.Criar(
                grupo.Id,
                item.ProfessorId,
                item.Score,
                i + 1,
                item.Justificativa,
                request.CoordenadorUsuarioId,
                notasJson));
        }

        await _sugestoes.AdicionarRangeAsync(entidades, cancellationToken);
        grupo.MarcarEmAnalise();

        var coordenador = request.CoordenadorUsuarioId != Guid.Empty
            ? await _usuarios.ObterPorIdAsync(request.CoordenadorUsuarioId, cancellationToken)
            : null;
        if (coordenador is not null)
        {
            await _notificacoes.AdicionarAsync(Notificacao.Criar(
                coordenador.Id,
                "Match gerado",
                $"Foram geradas {entidades.Count} sugestões para o grupo \"{grupo.Titulo}\".",
                TipoNotificacao.MatchGerado,
                "GrupoTcc",
                grupo.Id), cancellationToken);
        }

        await _uow.SaveChangesAsync(cancellationToken);

        var professoresPorId = elegiveis.ToDictionary(p => p.Id);
        var dtos = entidades.Select(s => new SugestaoMatchDto(
            s.Id,
            s.GrupoTccId,
            s.ProfessorId,
            professoresPorId.TryGetValue(s.ProfessorId, out var p) ? p.Usuario.Nome : string.Empty,
            s.Score,
            s.Ranking,
            s.JustificativaIa,
            s.Status.ToString(),
            s.NotasParciaisJson)).ToList();

        return Result<IReadOnlyList<SugestaoMatchDto>>.Ok(dtos);
    }

    private static List<string> SplitKeywords(string? keywords) =>
        string.IsNullOrWhiteSpace(keywords)
            ? new List<string>()
            : keywords.Split([',', ';'], StringSplitOptions.RemoveEmptyEntries | StringSplitOptions.TrimEntries)
                .ToList();
}
