using MediatR;
using OrientAI.Application.Common;
using OrientAI.Domain.Enums;
using OrientAI.Domain.Interfaces;

namespace OrientAI.Application.Dashboard.Queries;

public record KpiItem(string Chave, string Rotulo, decimal Valor);
public record SerieItem(string Rotulo, int Valor);
public record PendenciaItem(string Tipo, string Titulo, string Descricao, Guid? GrupoId, Guid? ReferenciaId);

public record DashboardCoordenadorDto(
    IReadOnlyList<KpiItem> Kpis,
    IReadOnlyList<SerieItem> DistribuicaoStatus,
    IReadOnlyList<SerieItem> FaixasCompatibilidade,
    IReadOnlyList<PendenciaItem> Pendencias,
    Guid? PeriodoId,
    string? PeriodoNome);

public record ObterDashboardCoordenadorQuery(Guid? PeriodoId) : IRequest<Result<DashboardCoordenadorDto>>;

public class ObterDashboardCoordenadorQueryHandler
    : IRequestHandler<ObterDashboardCoordenadorQuery, Result<DashboardCoordenadorDto>>
{
    private readonly IGrupoTccRepository _grupos;
    private readonly IProfessorRepository _professores;
    private readonly ISugestaoMatchRepository _sugestoes;
    private readonly IAlocacaoRepository _alocacoes;
    private readonly IPeriodoRepository _periodos;

    public ObterDashboardCoordenadorQueryHandler(
        IGrupoTccRepository grupos,
        IProfessorRepository professores,
        ISugestaoMatchRepository sugestoes,
        IAlocacaoRepository alocacoes,
        IPeriodoRepository periodos)
    {
        _grupos = grupos;
        _professores = professores;
        _sugestoes = sugestoes;
        _alocacoes = alocacoes;
        _periodos = periodos;
    }

    public async Task<Result<DashboardCoordenadorDto>> Handle(
        ObterDashboardCoordenadorQuery request,
        CancellationToken ct)
    {
        var periodo = request.PeriodoId.HasValue
            ? await _periodos.ObterPorIdAsync(request.PeriodoId.Value, ct)
            : await _periodos.ObterAbertoAsync(ct);

        var grupos = await _grupos.ListarAsync(ct);
        if (periodo is not null)
            grupos = grupos.Where(g => g.PeriodoId == periodo.Id).ToList();

        var professores = await _professores.ListarTodosAsync(ct);
        var pendentes = await _sugestoes.ListarPendentesAsync(ct);
        var pendentesDosGrupos = pendentes
            .Where(s => grupos.Any(g => g.Id == s.GrupoTccId))
            .ToList();

        var semOrientador = grupos.Count(g => !g.OrientadorId.HasValue);
        var comVagas = professores.Count(p => p.AceitaOrientacao && p.VagasDisponiveis > 0);
        var mediaScore = pendentesDosGrupos.Count == 0
            ? 0
            : Math.Round(pendentesDosGrupos.Average(s => s.Score), 1);
        var alocacoes = await _alocacoes.ContarConfirmadasAsync(periodo?.Id, ct);

        var kpis = new List<KpiItem>
        {
            new("semOrientador", "Grupos sem orientador", semOrientador),
            new("professoresComVagas", "Professores com vagas", comVagas),
            new("mediaScore", "Média de compatibilidade", mediaScore),
            new("alocacoes", "Alocações no período", alocacoes)
        };

        var distribuicao = Enum.GetValues<StatusGrupo>()
            .Select(st => new SerieItem(st.ToString(), grupos.Count(g => g.Status == st)))
            .Where(s => s.Valor > 0)
            .ToList();

        if (distribuicao.Count == 0)
            distribuicao.Add(new SerieItem("Nenhum", 0));

        var faixas = new List<SerieItem>
        {
            new("0–50", pendentesDosGrupos.Count(s => s.Score <= 50)),
            new("51–75", pendentesDosGrupos.Count(s => s.Score is > 50 and <= 75)),
            new("76–100", pendentesDosGrupos.Count(s => s.Score > 75))
        };

        var pendencias = new List<PendenciaItem>();
        foreach (var g in grupos.Where(g => g.Status == StatusGrupo.EmAnalise).Take(5))
        {
            pendencias.Add(new PendenciaItem(
                "EmAnalise",
                g.Titulo,
                "Grupo em análise de match — aguarda decisão do coordenador.",
                g.Id,
                g.Id));
        }

        foreach (var g in grupos
                     .Where(g => g.Status == StatusGrupo.AguardandoOrientador && !pendentes.Any(s => s.GrupoTccId == g.Id))
                     .Take(5 - Math.Min(5, pendencias.Count)))
        {
            pendencias.Add(new PendenciaItem(
                "SemMatch",
                g.Titulo,
                "Grupo aguardando geração de sugestões de match.",
                g.Id,
                g.Id));
        }

        var semVaga = professores.Where(p => p.AceitaOrientacao && p.VagasDisponiveis == 0).Take(3);
        foreach (var p in semVaga)
        {
            if (pendencias.Count >= 8) break;
            pendencias.Add(new PendenciaItem(
                "SemVaga",
                p.Usuario?.Nome ?? "Professor",
                "Aceita orientação, mas está sem vagas disponíveis.",
                null,
                p.Id));
        }

        return Result<DashboardCoordenadorDto>.Ok(new DashboardCoordenadorDto(
            kpis,
            distribuicao,
            faixas,
            pendencias,
            periodo?.Id,
            periodo?.Nome));
    }
}
