using OrientAI.Domain.Common;
using OrientAI.Domain.Enums;

namespace OrientAI.Domain.Entities;

/// <summary>Período letivo de TCC (conceito: Periodo).</summary>
public class Periodo : EntityBase
{
    public string Nome { get; private set; } = string.Empty;
    public DateOnly DataInicio { get; private set; }
    public DateOnly DataFimInscricao { get; private set; }
    public DateOnly? DataFim { get; private set; }
    public StatusPeriodo Status { get; private set; } = StatusPeriodo.Aberto;

    public ICollection<GrupoTcc> Grupos { get; private set; } = new List<GrupoTcc>();

    private Periodo() { }

    public static Periodo Criar(string nome, DateOnly dataInicio, DateOnly dataFimInscricao, DateOnly? dataFim = null)
    {
        if (dataFimInscricao < dataInicio)
            throw new ArgumentException("DataFimInscricao deve ser >= DataInicio.");

        return new Periodo
        {
            Nome = nome.Trim(),
            DataInicio = dataInicio,
            DataFimInscricao = dataFimInscricao,
            DataFim = dataFim,
            Status = StatusPeriodo.Aberto
        };
    }

    public void Encerrar()
    {
        Status = StatusPeriodo.Encerrado;
        DataFim ??= DateOnly.FromDateTime(DateTime.UtcNow);
        MarcarAtualizado();
    }

    public void Atualizar(string nome, DateOnly dataInicio, DateOnly dataFimInscricao, DateOnly? dataFim)
    {
        Nome = nome.Trim();
        DataInicio = dataInicio;
        DataFimInscricao = dataFimInscricao;
        DataFim = dataFim;
        MarcarAtualizado();
    }

    public void Reabrir()
    {
        Status = StatusPeriodo.Aberto;
        MarcarAtualizado();
    }
}
