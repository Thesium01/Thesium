namespace OrientAI.Application.Interfaces;

/// <summary>
/// Papel do texto no retrieval. Voyage e Jina usam isso; o Ollama ignora.
/// </summary>
public enum EmbeddingInputKind
{
    Document,
    Query
}

public interface IEmbeddingClient
{
    string ModelName { get; }

    Task<IReadOnlyList<float>> EmbedAsync(string text, CancellationToken ct = default);

    Task<IReadOnlyList<IReadOnlyList<float>>> EmbedManyAsync(
        IReadOnlyList<string> texts,
        CancellationToken ct = default);

    /// <summary>
    /// Ollama cai no método sem papel. Voyage manda <c>input_type</c>; Jina manda <c>task</c>.
    /// </summary>
    Task<IReadOnlyList<IReadOnlyList<float>>> EmbedManyAsync(
        IReadOnlyList<string> texts,
        EmbeddingInputKind kind,
        CancellationToken ct = default)
        => EmbedManyAsync(texts, ct);
}
