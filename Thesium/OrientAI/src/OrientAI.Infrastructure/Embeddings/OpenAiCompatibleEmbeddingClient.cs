using System.Net.Http.Headers;
using System.Text;
using System.Text.Json;
using Microsoft.Extensions.Logging;
using OrientAI.Application.Interfaces;

namespace OrientAI.Infrastructure.Embeddings;

/// <summary>
/// Cliente de embeddings no formato da API da OpenAI (<c>POST /v1/embeddings</c>).
/// Serve Voyage e Jina: a diferença fica no campo extra (<c>input_type</c> ou <c>task</c>).
/// </summary>
public sealed class OpenAiCompatibleEmbeddingClient : IEmbeddingClient
{
    private const int ChunkSize = 64;

    private readonly HttpClient _http;
    private readonly ILogger _logger;
    private readonly string _endpoint;
    private readonly string _apiKey;
    private readonly string _provider;
    private readonly string? _extraField;
    private readonly string? _queryValue;
    private readonly string? _documentValue;

    public string ModelName { get; }

    public OpenAiCompatibleEmbeddingClient(
        HttpClient http,
        ILogger logger,
        string provider,
        string model,
        string endpoint,
        string apiKey,
        string? extraField,
        string? queryValue,
        string? documentValue)
    {
        _http = http;
        _logger = logger;
        _provider = provider;
        ModelName = model;
        _endpoint = endpoint;
        _apiKey = apiKey;
        _extraField = extraField;
        _queryValue = queryValue;
        _documentValue = documentValue;
    }

    public async Task<IReadOnlyList<float>> EmbedAsync(string text, CancellationToken ct = default)
    {
        var batch = await EmbedManyAsync([text], EmbeddingInputKind.Document, ct);
        return batch.Count > 0 ? batch[0] : [];
    }

    public Task<IReadOnlyList<IReadOnlyList<float>>> EmbedManyAsync(
        IReadOnlyList<string> texts,
        CancellationToken ct = default)
        => EmbedManyAsync(texts, EmbeddingInputKind.Document, ct);

    public async Task<IReadOnlyList<IReadOnlyList<float>>> EmbedManyAsync(
        IReadOnlyList<string> texts,
        EmbeddingInputKind kind,
        CancellationToken ct = default)
    {
        if (texts.Count == 0)
            return [];

        if (string.IsNullOrWhiteSpace(_apiKey))
        {
            var env = _provider == "voyage" ? "VOYAGE_API_KEY" : "JINA_API_KEY";
            throw new InvalidOperationException(
                $"Provedor {_provider} exige chave. Defina {env} ou Embeddings:{Capitalize(_provider)}:ApiKey.");
        }

        var all = new List<IReadOnlyList<float>>(texts.Count);
        for (var offset = 0; offset < texts.Count; offset += ChunkSize)
        {
            var count = Math.Min(ChunkSize, texts.Count - offset);
            var chunk = new string[count];
            for (var i = 0; i < count; i++)
                chunk[i] = texts[offset + i];
            all.AddRange(await EmbedChunkAsync(chunk, kind, ct));
        }

        _logger.LogInformation(
            "Embeddings {Provider} modelo {Model} papel {Kind}: {Count} vetores.",
            _provider, ModelName, kind, all.Count);
        return all;
    }

    private async Task<IReadOnlyList<IReadOnlyList<float>>> EmbedChunkAsync(
        string[] chunk,
        EmbeddingInputKind kind,
        CancellationToken ct)
    {
        var body = new Dictionary<string, object>
        {
            ["model"] = ModelName,
            ["input"] = chunk
        };
        var extra = kind == EmbeddingInputKind.Query ? _queryValue : _documentValue;
        if (!string.IsNullOrWhiteSpace(_extraField) && !string.IsNullOrWhiteSpace(extra))
            body[_extraField] = extra;

        using var request = new HttpRequestMessage(HttpMethod.Post, _endpoint);
        request.Headers.Authorization = new AuthenticationHeaderValue("Bearer", _apiKey);
        request.Content = new StringContent(
            JsonSerializer.Serialize(body),
            Encoding.UTF8,
            "application/json");

        using var response = await _http.SendAsync(request, ct);
        var payload = await response.Content.ReadAsStringAsync(ct);
        if (!response.IsSuccessStatusCode)
        {
            var detail = payload.Length > 400 ? payload[..400] : payload;
            throw new InvalidOperationException(
                $"Embeddings {_provider} respondeu {(int)response.StatusCode}: {detail}");
        }

        using var doc = JsonDocument.Parse(payload);
        return ReadData(doc.RootElement, chunk.Length);
    }

    private static IReadOnlyList<IReadOnlyList<float>> ReadData(JsonElement root, int expected)
    {
        if (!root.TryGetProperty("data", out var data) || data.ValueKind != JsonValueKind.Array)
            throw new InvalidOperationException("Resposta de embedding sem 'data'.");

        var rows = new List<(int Index, IReadOnlyList<float> Vector)>();
        var fallback = 0;
        foreach (var item in data.EnumerateArray())
        {
            var index = item.TryGetProperty("index", out var idx) && idx.TryGetInt32(out var parsed)
                ? parsed
                : fallback;
            if (!item.TryGetProperty("embedding", out var embedding))
                throw new InvalidOperationException("Item de embedding sem vetor.");
            rows.Add((index, ReadVector(embedding)));
            fallback++;
        }

        if (rows.Count != expected)
            throw new InvalidOperationException($"Embeddings: esperado {expected} vetores, veio {rows.Count}.");

        return rows.OrderBy(row => row.Index).Select(row => row.Vector).ToArray();
    }

    private static IReadOnlyList<float> ReadVector(JsonElement array)
    {
        var values = new List<float>(array.GetArrayLength());
        foreach (var item in array.EnumerateArray())
            values.Add(item.GetSingle());
        return values;
    }

    private static string Capitalize(string value) =>
        string.IsNullOrEmpty(value) ? value : char.ToUpperInvariant(value[0]) + value[1..];
}
