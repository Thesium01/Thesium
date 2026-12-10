using System.Net.Http.Headers;
using System.Net.Http.Json;
using System.Text;
using System.Text.Json;
using Microsoft.Extensions.Configuration;
using Microsoft.Extensions.Logging;
using OrientAI.Application.Interfaces;

namespace OrientAI.Infrastructure.Embeddings;

public sealed class OllamaEmbeddingClient : IEmbeddingClient
{
    private readonly HttpClient _http;
    private readonly ILogger<OllamaEmbeddingClient> _logger;
    private readonly string _baseUrl;
    private readonly string _apiKey;

    public string ModelName { get; }

    public OllamaEmbeddingClient(
        HttpClient http,
        IConfiguration configuration,
        ILogger<OllamaEmbeddingClient> logger)
    {
        _http = http;
        _logger = logger;
        ModelName = configuration["Embeddings:Model"]
                    ?? configuration["OpenAI:Model"]
                    ?? "nomic-embed-text";
        var configured = (configuration["Embeddings:BaseUrl"]
                          ?? configuration["OpenAI:BaseUrl"]
                          ?? "http://ollama:11434").TrimEnd('/');
        _baseUrl = configured.EndsWith("/v1", StringComparison.OrdinalIgnoreCase)
            ? configured[..^3]
            : configured;
        _apiKey = configuration["Embeddings:ApiKey"]
                  ?? configuration["OpenAI:ApiKey"]
                  ?? "ollama-local";
    }

    public async Task<IReadOnlyList<float>> EmbedAsync(string text, CancellationToken ct = default)
    {
        var batch = await EmbedManyAsync([text], ct);
        return batch.Count > 0 ? batch[0] : [];
    }

    public async Task<IReadOnlyList<IReadOnlyList<float>>> EmbedManyAsync(
        IReadOnlyList<string> texts,
        CancellationToken ct = default)
    {
        if (texts.Count == 0)
            return [];

        try
        {
            return await EmbedBatchAsync(texts, ct);
        }
        catch (Exception ex)
        {
            _logger.LogWarning(ex, "POST /api/embed falhou; tentando /api/embeddings um a um.");
        }

        var result = new List<IReadOnlyList<float>>(texts.Count);
        foreach (var text in texts)
            result.Add(await EmbedLegacyAsync(text, ct));
        return result;
    }

    private async Task<IReadOnlyList<IReadOnlyList<float>>> EmbedBatchAsync(
        IReadOnlyList<string> texts,
        CancellationToken ct)
    {
        using var response = await _http.PostAsJsonAsync(
            $"{_baseUrl}/api/embed",
            new { model = ModelName, input = texts },
            ct);
        response.EnsureSuccessStatusCode();

        using var doc = JsonDocument.Parse(await response.Content.ReadAsStringAsync(ct));
        if (!doc.RootElement.TryGetProperty("embeddings", out var embeddings))
            throw new InvalidOperationException("Resposta de embed sem 'embeddings'.");

        var list = new List<IReadOnlyList<float>>(embeddings.GetArrayLength());
        foreach (var row in embeddings.EnumerateArray())
            list.Add(ReadVector(row));
        return list;
    }

    private async Task<IReadOnlyList<float>> EmbedLegacyAsync(string text, CancellationToken ct)
    {
        using var response = await _http.PostAsJsonAsync(
            $"{_baseUrl}/api/embeddings",
            new { model = ModelName, prompt = text },
            ct);
        if (!response.IsSuccessStatusCode)
            return await EmbedOpenAiCompatAsync(text, ct);

        using var doc = JsonDocument.Parse(await response.Content.ReadAsStringAsync(ct));
        if (doc.RootElement.TryGetProperty("embedding", out var embedding))
            return ReadVector(embedding);
        return [];
    }

    private async Task<IReadOnlyList<float>> EmbedOpenAiCompatAsync(string text, CancellationToken ct)
    {
        using var request = new HttpRequestMessage(HttpMethod.Post, $"{_baseUrl}/v1/embeddings");
        request.Headers.Authorization = new AuthenticationHeaderValue("Bearer", _apiKey);
        request.Content = new StringContent(
            JsonSerializer.Serialize(new { model = ModelName, input = text }),
            Encoding.UTF8,
            "application/json");

        using var response = await _http.SendAsync(request, ct);
        response.EnsureSuccessStatusCode();

        using var doc = JsonDocument.Parse(await response.Content.ReadAsStringAsync(ct));
        var data = doc.RootElement.GetProperty("data");
        return data.GetArrayLength() == 0 ? [] : ReadVector(data[0].GetProperty("embedding"));
    }

    private static IReadOnlyList<float> ReadVector(JsonElement array)
    {
        var values = new List<float>(array.GetArrayLength());
        foreach (var item in array.EnumerateArray())
            values.Add(item.GetSingle());
        return values;
    }
}
