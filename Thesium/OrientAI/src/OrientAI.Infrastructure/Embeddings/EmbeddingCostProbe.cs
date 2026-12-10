using System.Diagnostics;
using System.Net.Http.Headers;
using System.Net.Http.Json;
using System.Text;
using System.Text.Json;
using Microsoft.Extensions.Configuration;

namespace OrientAI.Infrastructure.Embeddings;

/// <summary>
/// Mede, nos três provedores, a mesma carga de um match: tokens, tempo e custo de lista.
/// </summary>
public static class EmbeddingCostProbe
{
    private const int ChunkSize = 64;

    public static async Task<EmbeddingCostReport> RunAsync(
        IConfiguration configuration,
        int professors = 8,
        CancellationToken ct = default)
    {
        professors = Math.Clamp(professors, 1, 40);
        var (queries, documents) = Sample.Build(professors);
        using var http = new HttpClient { Timeout = TimeSpan.FromMinutes(3) };

        var rows = new List<EmbeddingCostRow>
        {
            await MeasureOllamaAsync(http, configuration, queries, documents, ct),
            await MeasureRemoteAsync(http, configuration, "voyage", queries, documents, ct),
            await MeasureRemoteAsync(http, configuration, "jina", queries, documents, ct)
        };

        return new EmbeddingCostReport(queries.Count, documents.Count, professors, rows);
    }

    private static async Task<EmbeddingCostRow> MeasureOllamaAsync(
        HttpClient http,
        IConfiguration configuration,
        IReadOnlyList<string> queries,
        IReadOnlyList<string> documents,
        CancellationToken ct)
    {
        var model = configuration["Embeddings:Model"] ?? "nomic-embed-text";
        var configured = (configuration["Embeddings:BaseUrl"] ?? "http://127.0.0.1:11434").TrimEnd('/');
        var baseUrl = configured.EndsWith("/v1", StringComparison.OrdinalIgnoreCase)
            ? configured[..^3]
            : configured;
        var price = PricePerMillion(configuration, "ollama", model);

        try
        {
            var query = await PostOllamaAsync(http, baseUrl, model, queries, ct);
            var document = await PostOllamaAsync(http, baseUrl, model, documents, ct);
            return Finish("ollama", model, queries.Count + documents.Count, query, document, price, null);
        }
        catch (Exception ex) when (ex is HttpRequestException or TaskCanceledException or InvalidOperationException)
        {
            return Failed("ollama", model, queries, documents, price, ex.Message);
        }
    }

    private static async Task<EmbeddingCostRow> MeasureRemoteAsync(
        HttpClient http,
        IConfiguration configuration,
        string provider,
        IReadOnlyList<string> queries,
        IReadOnlyList<string> documents,
        CancellationToken ct)
    {
        var section = provider == "voyage" ? "Voyage" : "Jina";
        var model = configuration[$"Embeddings:{section}:Model"]
                    ?? (provider == "voyage" ? "voyage-4-lite" : "jina-embeddings-v5-text-small");
        var baseUrl = configuration[$"Embeddings:{section}:BaseUrl"]
                      ?? (provider == "voyage" ? "https://api.voyageai.com/v1" : "https://api.jina.ai/v1");
        var apiKey = FirstNonEmpty(
            configuration[$"Embeddings:{section}:ApiKey"],
            Environment.GetEnvironmentVariable(provider == "voyage" ? "VOYAGE_API_KEY" : "JINA_API_KEY"));
        var price = PricePerMillion(configuration, provider, model);
        var extraField = provider == "voyage" ? "input_type" : "task";
        var queryValue = provider == "voyage"
            ? configuration["Embeddings:Voyage:QueryInputType"] ?? "query"
            : configuration["Embeddings:Jina:QueryTask"] ?? "retrieval.query";
        var documentValue = provider == "voyage"
            ? configuration["Embeddings:Voyage:DocumentInputType"] ?? "document"
            : configuration["Embeddings:Jina:DocumentTask"] ?? "retrieval.passage";

        if (string.IsNullOrWhiteSpace(apiKey))
        {
            return Failed(provider, model, queries, documents, price,
                $"chave ausente ({(provider == "voyage" ? "VOYAGE_API_KEY" : "JINA_API_KEY")})");
        }

        try
        {
            var endpoint = baseUrl.TrimEnd('/') + "/embeddings";
            var query = await PostRemoteAsync(http, endpoint, apiKey, model, extraField, queryValue, queries, ct);
            var document = await PostRemoteAsync(http, endpoint, apiKey, model, extraField, documentValue, documents, ct);
            return Finish(provider, model, queries.Count + documents.Count, query, document, price, null);
        }
        catch (Exception ex) when (ex is HttpRequestException or TaskCanceledException or InvalidOperationException)
        {
            return Failed(provider, model, queries, documents, price, ex.Message);
        }
    }

    private static EmbeddingCostRow Finish(
        string provider,
        string model,
        int texts,
        ProbeCall query,
        ProbeCall document,
        decimal usdPerMillion,
        string? error)
    {
        var tokens = query.Tokens + document.Tokens;
        var estimated = query.TokensEstimated || document.TokensEstimated;
        var elapsed = query.Elapsed + document.Elapsed;
        return new EmbeddingCostRow(
            provider,
            model,
            texts,
            tokens,
            estimated ? "estimado" : "resposta",
            elapsed,
            query.Dimensions,
            usdPerMillion,
            tokens / 1_000_000m * usdPerMillion,
            error);
    }

    private static EmbeddingCostRow Failed(
        string provider,
        string model,
        IReadOnlyList<string> queries,
        IReadOnlyList<string> documents,
        decimal usdPerMillion,
        string error)
    {
        var tokens = EstimateTokens(queries) + EstimateTokens(documents);
        return new EmbeddingCostRow(
            provider,
            model,
            queries.Count + documents.Count,
            tokens,
            "estimado",
            TimeSpan.Zero,
            0,
            usdPerMillion,
            tokens / 1_000_000m * usdPerMillion,
            error);
    }

    private static async Task<ProbeCall> PostOllamaAsync(
        HttpClient http,
        string baseUrl,
        string model,
        IReadOnlyList<string> texts,
        CancellationToken ct)
    {
        var watch = Stopwatch.StartNew();
        using var response = await http.PostAsJsonAsync(
            $"{baseUrl}/api/embed",
            new { model, input = texts },
            ct);
        var payload = await response.Content.ReadAsStringAsync(ct);
        watch.Stop();
        if (!response.IsSuccessStatusCode)
            throw new InvalidOperationException(Trim(payload, response.StatusCode));

        using var doc = JsonDocument.Parse(payload);
        var root = doc.RootElement;
        var dimensions = 0;
        if (root.TryGetProperty("embeddings", out var embeddings) && embeddings.GetArrayLength() > 0)
            dimensions = embeddings[0].GetArrayLength();
        var tokens = ReadUsageTokens(root);
        return new ProbeCall(watch.Elapsed, tokens ?? EstimateTokens(texts), tokens is null, dimensions);
    }

    private static async Task<ProbeCall> PostRemoteAsync(
        HttpClient http,
        string endpoint,
        string apiKey,
        string model,
        string extraField,
        string extraValue,
        IReadOnlyList<string> texts,
        CancellationToken ct)
    {
        var elapsed = TimeSpan.Zero;
        var tokens = 0;
        var estimated = false;
        var dimensions = 0;

        for (var offset = 0; offset < texts.Count; offset += ChunkSize)
        {
            var count = Math.Min(ChunkSize, texts.Count - offset);
            var chunk = new string[count];
            for (var i = 0; i < count; i++)
                chunk[i] = texts[offset + i];

            var body = new Dictionary<string, object>
            {
                ["model"] = model,
                ["input"] = chunk,
                [extraField] = extraValue
            };

            using var request = new HttpRequestMessage(HttpMethod.Post, endpoint);
            request.Headers.Authorization = new AuthenticationHeaderValue("Bearer", apiKey);
            request.Content = new StringContent(JsonSerializer.Serialize(body), Encoding.UTF8, "application/json");

            var watch = Stopwatch.StartNew();
            using var response = await http.SendAsync(request, ct);
            var payload = await response.Content.ReadAsStringAsync(ct);
            watch.Stop();
            elapsed += watch.Elapsed;

            if (!response.IsSuccessStatusCode)
                throw new InvalidOperationException(Trim(payload, response.StatusCode));

            using var doc = JsonDocument.Parse(payload);
            var root = doc.RootElement;
            var reported = ReadUsageTokens(root);
            if (reported is null)
            {
                estimated = true;
                tokens += EstimateTokens(chunk);
            }
            else
            {
                tokens += reported.Value;
            }

            if (dimensions == 0
                && root.TryGetProperty("data", out var data)
                && data.GetArrayLength() > 0
                && data[0].TryGetProperty("embedding", out var vector))
                dimensions = vector.GetArrayLength();
        }

        return new ProbeCall(elapsed, tokens, estimated, dimensions);
    }

    private static int? ReadUsageTokens(JsonElement root)
    {
        if (root.TryGetProperty("usage", out var usage))
        {
            if (TryInt(usage, "total_tokens", out var total))
                return total;
            if (TryInt(usage, "prompt_tokens", out var prompt))
                return prompt;
        }

        if (TryInt(root, "prompt_eval_count", out var eval))
            return eval;
        return null;
    }

    private static bool TryInt(JsonElement element, string name, out int value)
    {
        value = 0;
        return element.TryGetProperty(name, out var property) && property.TryGetInt32(out value);
    }

    internal static int EstimateTokens(IReadOnlyList<string> texts)
    {
        var chars = 0;
        foreach (var text in texts)
            chars += text.Length;
        return Math.Max(1, (int)Math.Ceiling(chars / 4d));
    }

    private static decimal PricePerMillion(IConfiguration configuration, string provider, string model)
    {
        var configured = configuration[$"Embeddings:PricingUsdPerMillion:{provider}"];
        if (decimal.TryParse(configured, System.Globalization.NumberStyles.Number,
                System.Globalization.CultureInfo.InvariantCulture, out var price))
            return price;

        return model.ToLowerInvariant() switch
        {
            "voyage-4-lite" => 0.02m,
            "voyage-4" => 0.06m,
            "voyage-4-large" => 0.12m,
            "jina-embeddings-v5-text-small" => 0.05m,
            _ => 0m
        };
    }

    private static string Trim(string payload, System.Net.HttpStatusCode status)
    {
        var detail = payload.Length > 240 ? payload[..240] : payload;
        return $"{(int)status} {detail}";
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

    private readonly record struct ProbeCall(TimeSpan Elapsed, int Tokens, bool TokensEstimated, int Dimensions);

    private static class Sample
    {
        public static (IReadOnlyList<string> Queries, IReadOnlyList<string> Documents) Build(int professors)
        {
            const string title = "Previsão de evasão em cursos superiores com dados acadêmicos";
            const string theme = "modelo preditivo de evasão usando histórico de notas, frequência e indicadores socioeconômicos";
            const string summary = "O grupo quer um pipeline de dados e um modelo de classificação para estimar o risco de evasão no primeiro ano. O estudo compara regressão logística e árvores, com cuidado de privacidade sobre a base da secretaria.";
            const string keywords = "evasão, aprendizado de máquina, classificação, educação, privacidade";
            const string objectives = "definir a base, treinar o modelo, explicar as variáveis mais importantes e validar com a coordenação";
            const string areas = "ciência de dados, inteligência artificial";
            const string technologies = "Python, scikit-learn, PostgreSQL";

            var queries = new List<string>
            {
                string.Join(' ', title, theme, summary, keywords, objectives, areas),
                technologies,
                string.Join(' ', theme, summary, objectives, keywords)
            };

            var profiles = new (string Nome, string Areas, string Techs, string Bio, string Keywords)[]
            {
                ("Ana Lima", "ciência de dados, estatística", "Python, SQL", "Pesquisa modelos preditivos em educação e séries temporais de desempenho.", "evasão, classificação"),
                ("Bruno Costa", "engenharia de software", "Java, APIs", "Atua em arquitetura de sistemas e qualidade de código em projetos acadêmicos.", "backend, microsserviços"),
                ("Carla Nunes", "inteligência artificial", "PyTorch, Python", "Orientou redes neurais aplicadas a texto e classificação de documentos.", "aprendizado de máquina"),
                ("Diego Alves", "banco de dados", "PostgreSQL, ETL", "Trabalha com modelagem relacional e pipelines de dados institucionais.", "dados, sql"),
                ("Elena Rocha", "segurança da informação", "criptografia, LGPD", "Estuda privacidade em bases escolares e controle de acesso.", "lgpd, privacidade"),
                ("Fabio Mendes", "gestão de TI", "indicadores, Power BI", "Acompanha indicadores acadêmicos e painéis para a coordenação.", "kpi, dashboard"),
                ("Gina Pires", "experiência do usuário", "Figma, React", "Pesquisa interfaces para sistemas usados por alunos e secretaria.", "usabilidade, frontend"),
                ("Heitor Dias", "infraestrutura", "Docker, Linux", "Implanta serviços em nuvem e observa custo de processamento.", "nuvem, docker")
            };

            var documents = new List<string>(professors * 3);
            for (var i = 0; i < professors; i++)
            {
                var profile = profiles[i % profiles.Length];
                documents.Add(string.Join(' ', profile.Nome, profile.Areas, profile.Keywords, profile.Bio));
                documents.Add(profile.Techs);
                documents.Add(string.Join(' ', profile.Bio, profile.Keywords, profile.Areas, profile.Techs));
            }

            return (queries, documents);
        }
    }
}

public sealed record EmbeddingCostRow(
    string Provider,
    string Model,
    int Texts,
    int Tokens,
    string TokenSource,
    TimeSpan Elapsed,
    int Dimensions,
    decimal UsdPerMillion,
    decimal EstimatedUsd,
    string? Error);

public sealed record EmbeddingCostReport(
    int QueryTexts,
    int DocumentTexts,
    int Professors,
    IReadOnlyList<EmbeddingCostRow> Rows)
{
    public string ToMarkdown()
    {
        var builder = new StringBuilder();
        builder.AppendLine("# Medição de embeddings");
        builder.AppendLine();
        builder.AppendLine(
            $"Amostra igual a um match: 1 grupo ({QueryTexts} textos) e {Professors} professores ({DocumentTexts} textos).");
        builder.AppendLine("O tempo é a soma da chamada dos textos do grupo com a chamada dos textos dos professores.");
        builder.AppendLine("O custo usa a tarifa de lista em USD por 1 milhão de tokens. Não inclui crédito grátis nem imposto.");
        builder.AppendLine("Ollama fica em 0: não há preço por token; o processamento é na máquina onde o serviço já roda.");
        builder.AppendLine("Tokens marcados como `estimado` usam caracteres/4 porque a resposta não trouxe a contagem, ou a chamada falhou.");
        builder.AppendLine();
        builder.AppendLine("| Provedor | Modelo | Textos | Tokens | Origem | Tempo | Dimensão | USD / 1M | Custo desta amostra | 100 matches |");
        builder.AppendLine("| --- | --- | ---: | ---: | --- | ---: | ---: | ---: | ---: | ---: |");
        foreach (var row in Rows)
        {
            var time = row.Elapsed == TimeSpan.Zero ? "—" : $"{row.Elapsed.TotalMilliseconds:0} ms";
            var note = string.IsNullOrWhiteSpace(row.Error) ? "" : $" ({row.Error})";
            builder.AppendLine(
                $"| {row.Provider} | {row.Model}{note} | {row.Texts} | {row.Tokens} | {row.TokenSource} | {time} | {row.Dimensions} | {row.UsdPerMillion.ToString("0.####", System.Globalization.CultureInfo.InvariantCulture)} | {Money(row.EstimatedUsd)} | {Money(row.EstimatedUsd * 100)} |");
        }

        builder.AppendLine();
        builder.AppendLine("Tarifas padrão quando `Embeddings:PricingUsdPerMillion` não está definido: `voyage-4-lite` 0,02; `voyage-4` 0,06; `voyage-4-large` 0,12; `jina-embeddings-v5-text-small` 0,05. A tarifa da Jina vem de catálogo público de outubro de 2026; confira o painel antes de tratar o número como fatura.");
        return builder.ToString();
    }

    private static string Money(decimal value) =>
        value.ToString("0.000000", System.Globalization.CultureInfo.InvariantCulture);
}
