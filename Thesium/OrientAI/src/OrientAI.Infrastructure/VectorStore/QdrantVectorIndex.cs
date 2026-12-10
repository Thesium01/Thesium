using System.Net;
using System.Net.Http.Json;
using System.Text.Json;
using Microsoft.Extensions.Configuration;
using Microsoft.Extensions.Logging;
using OrientAI.Application.Interfaces;
using OrientAI.Infrastructure.Embeddings;

namespace OrientAI.Infrastructure.VectorStore;

public sealed class QdrantVectorIndex : IVectorIndex
{
    private static readonly string[] NamedVectors = ["theme", "technical", "experience"];

    private readonly HttpClient _http;
    private readonly ILogger<QdrantVectorIndex> _logger;
    private readonly string _baseUrl;
    private readonly string _collection;

    public QdrantVectorIndex(
        HttpClient http,
        IConfiguration configuration,
        ILogger<QdrantVectorIndex> logger)
    {
        _http = http;
        _logger = logger;
        _baseUrl = (configuration["VectorDb:Url"] ?? "http://qdrant:6333").TrimEnd('/');
        _collection = EmbeddingClientFactory.CollectionName(configuration);
    }

    public async Task EnsureCollectionAsync(int dimensions, CancellationToken ct = default)
    {
        using var get = await _http.GetAsync($"{_baseUrl}/collections/{_collection}", ct);
        if (get.StatusCode == HttpStatusCode.OK)
        {
            var body = await get.Content.ReadAsStringAsync(ct);
            if (CollectionMatches(body, dimensions))
                return;

            _logger.LogWarning(
                "Coleção {Collection} existe com dimensões incompatíveis. Recriando ({Dimensions}).",
                _collection, dimensions);
            using var delete = await _http.DeleteAsync($"{_baseUrl}/collections/{_collection}", ct);
            delete.EnsureSuccessStatusCode();
        }

        var vectors = NamedVectors.ToDictionary(
            name => name,
            _ => new { size = dimensions, distance = "Cosine" });

        using var create = await _http.PutAsJsonAsync(
            $"{_baseUrl}/collections/{_collection}",
            new { vectors },
            ct);
        create.EnsureSuccessStatusCode();
        _logger.LogInformation("Coleção Qdrant {Collection} pronta ({Dimensions}d).", _collection, dimensions);
    }

    public async Task UpsertProfessorsAsync(
        IReadOnlyList<ProfessorVectorPoint> points,
        CancellationToken ct = default)
    {
        if (points.Count == 0)
            return;

        var payload = new
        {
            points = points.Select(p => new
            {
                id = p.ProfessorId,
                vector = new
                {
                    theme = p.Theme,
                    technical = p.Technical,
                    experience = p.Experience
                },
                payload = new
                {
                    professor_id = p.ProfessorId.ToString(),
                    nome = p.Nome
                }
            }).ToList()
        };

        using var response = await _http.PutAsJsonAsync(
            $"{_baseUrl}/collections/{_collection}/points?wait=true",
            payload,
            ct);
        response.EnsureSuccessStatusCode();
    }

    public async Task<IReadOnlyList<VectorSearchHit>> SearchAsync(
        string vectorName,
        IReadOnlyList<float> query,
        int limit,
        CancellationToken ct = default)
    {
        if (query.Count == 0 || limit <= 0)
            return [];

        var body = new
        {
            vector = new { name = vectorName, vector = query },
            limit,
            with_payload = true,
            with_vector = false
        };

        using var response = await _http.PostAsJsonAsync(
            $"{_baseUrl}/collections/{_collection}/points/search",
            body,
            ct);
        response.EnsureSuccessStatusCode();

        using var doc = JsonDocument.Parse(await response.Content.ReadAsStringAsync(ct));
        if (!doc.RootElement.TryGetProperty("result", out var result) || result.ValueKind != JsonValueKind.Array)
            return [];

        var hits = new List<VectorSearchHit>();
        foreach (var item in result.EnumerateArray())
        {
            var id = ReadProfessorId(item);
            if (id is null)
                continue;
            var score = item.TryGetProperty("score", out var scoreEl) ? scoreEl.GetSingle() : 0f;
            hits.Add(new VectorSearchHit(id.Value, score));
        }

        return hits;
    }

    private static bool CollectionMatches(string json, int dimensions)
    {
        try
        {
            using var doc = JsonDocument.Parse(json);
            var vectors = doc.RootElement
                .GetProperty("result")
                .GetProperty("config")
                .GetProperty("params")
                .GetProperty("vectors");

            foreach (var name in NamedVectors)
            {
                if (!vectors.TryGetProperty(name, out var spec))
                    return false;
                if (!spec.TryGetProperty("size", out var size) || size.GetInt32() != dimensions)
                    return false;
            }

            return true;
        }
        catch (Exception)
        {
            return false;
        }
    }

    private static Guid? ReadProfessorId(JsonElement item)
    {
        if (item.TryGetProperty("payload", out var payload)
            && payload.ValueKind == JsonValueKind.Object
            && payload.TryGetProperty("professor_id", out var fromPayload)
            && Guid.TryParse(fromPayload.GetString(), out var payloadId))
            return payloadId;

        if (!item.TryGetProperty("id", out var idEl))
            return null;

        return idEl.ValueKind switch
        {
            JsonValueKind.String when Guid.TryParse(idEl.GetString(), out var parsed) => parsed,
            JsonValueKind.String => null,
            _ => null
        };
    }
}
