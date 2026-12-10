using Microsoft.Extensions.Configuration;
using Microsoft.Extensions.Logging;
using OrientAI.Application.Interfaces;

namespace OrientAI.Infrastructure.Embeddings;

public static class EmbeddingClientFactory
{
    public static string NormalizeProvider(string? provider)
    {
        var kind = (provider ?? "ollama").Trim().ToLowerInvariant();
        return kind is "voyage" or "jina" or "ollama" ? kind : "ollama";
    }

    public static IEmbeddingClient Create(HttpClient http, IConfiguration configuration, ILoggerFactory loggerFactory)
    {
        var provider = NormalizeProvider(configuration["Embeddings:Provider"]);
        return provider switch
        {
            "voyage" => CreateRemote(
                http,
                loggerFactory,
                provider: "voyage",
                model: configuration["Embeddings:Voyage:Model"] ?? "voyage-4-lite",
                baseUrl: configuration["Embeddings:Voyage:BaseUrl"] ?? "https://api.voyageai.com/v1",
                apiKey: FirstNonEmpty(
                    configuration["Embeddings:Voyage:ApiKey"],
                    Environment.GetEnvironmentVariable("VOYAGE_API_KEY")),
                extraField: "input_type",
                queryValue: configuration["Embeddings:Voyage:QueryInputType"] ?? "query",
                documentValue: configuration["Embeddings:Voyage:DocumentInputType"] ?? "document"),
            "jina" => CreateRemote(
                http,
                loggerFactory,
                provider: "jina",
                model: configuration["Embeddings:Jina:Model"] ?? "jina-embeddings-v5-text-small",
                baseUrl: configuration["Embeddings:Jina:BaseUrl"] ?? "https://api.jina.ai/v1",
                apiKey: FirstNonEmpty(
                    configuration["Embeddings:Jina:ApiKey"],
                    Environment.GetEnvironmentVariable("JINA_API_KEY")),
                extraField: "task",
                queryValue: configuration["Embeddings:Jina:QueryTask"] ?? "retrieval.query",
                documentValue: configuration["Embeddings:Jina:DocumentTask"] ?? "retrieval.passage"),
            _ => new OllamaEmbeddingClient(
                http,
                configuration,
                loggerFactory.CreateLogger<OllamaEmbeddingClient>())
        };
    }

    public static string CollectionName(IConfiguration configuration)
    {
        var collection = configuration["VectorDb:Collection"] ?? "matching_professors";
        var provider = NormalizeProvider(configuration["Embeddings:Provider"]);
        if (provider == "ollama")
            return collection;

        var model = provider switch
        {
            "voyage" => configuration["Embeddings:Voyage:Model"] ?? "voyage-4-lite",
            "jina" => configuration["Embeddings:Jina:Model"] ?? "jina-embeddings-v5-text-small",
            _ => configuration["Embeddings:Model"] ?? provider
        };
        var slug = Sanitize($"{provider}-{model}");
        return collection.Contains(slug, StringComparison.OrdinalIgnoreCase)
            ? collection
            : $"{collection}__{slug}";
    }

    private static OpenAiCompatibleEmbeddingClient CreateRemote(
        HttpClient http,
        ILoggerFactory loggerFactory,
        string provider,
        string model,
        string baseUrl,
        string apiKey,
        string extraField,
        string queryValue,
        string documentValue)
    {
        var endpoint = baseUrl.TrimEnd('/') + "/embeddings";
        return new OpenAiCompatibleEmbeddingClient(
            http,
            loggerFactory.CreateLogger<OpenAiCompatibleEmbeddingClient>(),
            provider,
            model,
            endpoint,
            apiKey.Trim(),
            extraField,
            queryValue,
            documentValue);
    }

    private static string FirstNonEmpty(params string?[] values)
    {
        foreach (var value in values)
        {
            if (!string.IsNullOrWhiteSpace(value))
                return value.Trim();
        }
        return "";
    }

    private static string Sanitize(string value)
    {
        var chars = value.Trim().ToLowerInvariant().Select(ch =>
            char.IsLetterOrDigit(ch) || ch is '-' or '_' ? ch : '-').ToArray();
        return new string(chars).Trim('-');
    }
}
