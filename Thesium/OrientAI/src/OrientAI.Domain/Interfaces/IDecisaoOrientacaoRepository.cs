using OrientAI.Domain.Entities;

namespace OrientAI.Domain.Interfaces;

public interface IDecisaoOrientacaoRepository
{
    Task AdicionarAsync(DecisaoOrientacao decisao, CancellationToken ct = default);
}
