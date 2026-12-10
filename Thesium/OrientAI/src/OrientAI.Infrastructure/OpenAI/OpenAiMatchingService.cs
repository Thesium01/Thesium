using System.Net.Http.Headers;
using System.Net.Http.Json;
using System.Text;
using System.Text.Json;
using System.Text.Json.Serialization;
using Microsoft.Extensions.Configuration;
using Microsoft.Extensions.Logging;
using OrientAI.Application.Interfaces;
using OrientAI.Application.Matches;

namespace OrientAI.Infrastructure.OpenAI;

public class OpenAiMatchingService : IOpenAiMatchingService
{
    private readonly HttpClient _http;
    private readonly IConfiguration _configuration;
    private readonly ILogger<OpenAiMatchingService> _logger;

    public OpenAiMatchingService(
        HttpClient http,
        IConfiguration configuration,
        ILogger<OpenAiMatchingService> logger)
    {
        _http = http;
        _configuration = configuration;
        _logger = logger;
    }

    public async Task<IReadOnlyList<MatchScoreResult>> AvaliarCompatibilidadeAsync(
        TemaGrupoInput tema,
        IReadOnlyList<PerfilProfessorInput> professores,
        CancellationToken ct = default)
    {
        var apiKey = _configuration["OpenAI:ApiKey"];
        if (string.IsNullOrWhiteSpace(apiKey) || apiKey == "CHANGE_ME")
            return Degradar(tema, professores, "missing_api_key");

        try
        {
            var model = _configuration["OpenAI:Model"] ?? "gpt-4o-mini";
            var baseUrl = (_configuration["OpenAI:BaseUrl"] ?? "https://api.openai.com/v1").TrimEnd('/');
            var jsonModeRaw = _configuration["OpenAI:JsonMode"];
            var jsonMode = jsonModeRaw is null
                || jsonModeRaw.Equals("true", StringComparison.OrdinalIgnoreCase)
                || jsonModeRaw == "1";
            var prompt = MontarPrompt(tema, professores);
            var endpoint = $"{baseUrl}/chat/completions";

            var body = new Dictionary<string, object?>
            {
                ["model"] = model,
                ["temperature"] = 0.2,
                ["messages"] = new object[]
                {
                    new
                    {
                        role = "system",
                        content = "Você é o Thesium, a inteligência interna do OrientAI. Avalie a compatibilidade entre o tema de TCC e cada professor. Não aloque ninguém. Responda apenas JSON válido."
                    },
                    new { role = "user", content = prompt }
                }
            };
            if (jsonMode)
                body["response_format"] = new { type = "json_object" };
            if (baseUrl.Contains("deepseek.com", StringComparison.OrdinalIgnoreCase)
                || model.StartsWith("deepseek", StringComparison.OrdinalIgnoreCase))
                body["thinking"] = new Dictionary<string, string> { ["type"] = "disabled" };

            _logger.LogInformation("Matching LLM via {Endpoint} modelo {Model}", endpoint, model);

            using var request = new HttpRequestMessage(HttpMethod.Post, endpoint);
            request.Headers.Authorization = new AuthenticationHeaderValue("Bearer", apiKey);
            request.Content = new StringContent(JsonSerializer.Serialize(body), Encoding.UTF8, "application/json");

            using var response = await _http.SendAsync(request, ct);
            response.EnsureSuccessStatusCode();

            var payload = await response.Content.ReadFromJsonAsync<OpenAiChatResponse>(cancellationToken: ct);
            var content = ExtrairJson(payload?.Choices?.FirstOrDefault()?.Message?.Content);
            if (string.IsNullOrWhiteSpace(content))
                return Degradar(tema, professores, "empty_llm_content");

            var parsed = JsonSerializer.Deserialize<OpenAiMatchPayload>(content, new JsonSerializerOptions
            {
                PropertyNameCaseInsensitive = true
            });

            if (parsed?.Sugestoes is null || parsed.Sugestoes.Count == 0)
                return Degradar(tema, professores, "empty_suggestions");

            var porId = professores.ToDictionary(p => p.ProfessorId);
            return parsed.Sugestoes
                .Where(s => porId.ContainsKey(s.ProfessorId))
                .Select(s =>
                {
                    var prof = porId[s.ProfessorId];
                    var notas = MatchScoreCalculator.Montar(
                        s.Tematica,
                        s.Tecnologias,
                        s.Experiencia,
                        tema.Areas,
                        prof);
                    var score = MatchScoreCalculator.CalcularFinal(notas);
                    var just = string.IsNullOrWhiteSpace(s.Justificativa)
                        ? "Compatibilidade sugerida pela IA."
                        : s.Justificativa;
                    return new MatchScoreResult(s.ProfessorId, score, just, notas, "llm", false, null);
                })
                .OrderByDescending(x => x.Score)
                .ToList();
        }
        catch (Exception ex) when (ex is not MatchingDegradedException)
        {
            _logger.LogError(ex, "Falha ao consultar o LLM.");
            return Degradar(tema, professores, "llm_exception");
        }
    }

    private IReadOnlyList<MatchScoreResult> Degradar(
        TemaGrupoInput tema,
        IReadOnlyList<PerfilProfessorInput> professores,
        string reason)
    {
        if (!MatchingProvenance.AllowSilentFallback(
                _configuration["Matching:AllowSilentFallback"],
                _configuration["ASPNETCORE_ENVIRONMENT"] ?? Environment.GetEnvironmentVariable("ASPNETCORE_ENVIRONMENT")))
            throw new MatchingDegradedException($"Matching LLM indisponível ({reason}) e o fallback silencioso está desligado.");
        _logger.LogWarning("Matching LLM degradado para heurística. Motivo: {Reason}", reason);
        return MatchingProvenance.Marcar(HeuristicMatching.Avaliar(tema, professores), "heuristic", true, reason);
    }

    private static string ExtrairJson(string? content)
    {
        if (string.IsNullOrWhiteSpace(content))
            return string.Empty;

        var trimmed = content.Trim();
        if (trimmed.StartsWith("```", StringComparison.Ordinal))
        {
            var firstNl = trimmed.IndexOf('\n');
            if (firstNl >= 0)
                trimmed = trimmed[(firstNl + 1)..];
            var fence = trimmed.LastIndexOf("```", StringComparison.Ordinal);
            if (fence >= 0)
                trimmed = trimmed[..fence];
            trimmed = trimmed.Trim();
        }

        var start = trimmed.IndexOf('{');
        var end = trimmed.LastIndexOf('}');
        return start >= 0 && end > start ? trimmed[start..(end + 1)] : trimmed;
    }

    private static string MontarPrompt(TemaGrupoInput tema, IReadOnlyList<PerfilProfessorInput> professores)
    {
        var sb = new StringBuilder();
        sb.AppendLine("Avalie a compatibilidade entre o tema do grupo de TCC e cada professor.");
        sb.AppendLine("Para cada professor, atribua notas de 0 a 100 para:");
        sb.AppendLine("- tematica: alinhamento do tema/resumo/objetivos com a atuação do professor");
        sb.AppendLine("- tecnologias: aderência das tecnologias do projeto às do professor");
        sb.AppendLine("- experiencia: experiência relevante (bio, keywords, trajetória)");
        sb.AppendLine("Retorne JSON exatamente no formato:");
        sb.AppendLine("{\"sugestoes\":[{\"professorId\":\"guid\",\"tematica\":0,\"tecnologias\":0,\"experiencia\":0,\"justificativa\":\"texto\"}]}");
        sb.AppendLine();
        sb.AppendLine($"Grupo: {tema.Titulo}");
        sb.AppendLine($"Tema: {tema.Tema}");
        sb.AppendLine($"Resumo: {tema.Resumo}");
        sb.AppendLine($"Objetivos: {tema.Objetivos}");
        sb.AppendLine($"Palavras-chave: {tema.PalavrasChave}");
        sb.AppendLine($"Tecnologias do grupo: {string.Join(", ", tema.Tecnologias)}");
        sb.AppendLine($"Áreas do grupo: {string.Join(", ", tema.Areas)}");
        sb.AppendLine();
        sb.AppendLine("Professores:");
        foreach (var p in professores)
        {
            sb.AppendLine($"- Id: {p.ProfessorId}");
            sb.AppendLine($"  Nome: {p.Nome}");
            sb.AppendLine($"  Biografia: {p.Biografia}");
            sb.AppendLine($"  Palavras-chave: {p.PalavrasChave}");
            sb.AppendLine($"  Áreas: {string.Join(", ", p.Areas)}");
            sb.AppendLine($"  Tecnologias: {string.Join(", ", p.Tecnologias)}");
            sb.AppendLine($"  Vagas: {p.VagasDisponiveis}; Carga atual: {p.CargaOrientacoes}");
        }

        return sb.ToString();
    }

    private sealed class OpenAiChatResponse
    {
        public List<Choice>? Choices { get; set; }
    }

    private sealed class Choice
    {
        public Message? Message { get; set; }
    }

    private sealed class Message
    {
        public string? Content { get; set; }
    }

    private sealed class OpenAiMatchPayload
    {
        [JsonPropertyName("sugestoes")]
        public List<OpenAiSugestao>? Sugestoes { get; set; }
    }

    private sealed class OpenAiSugestao
    {
        public Guid ProfessorId { get; set; }
        public decimal Tematica { get; set; }
        public decimal Tecnologias { get; set; }
        public decimal Experiencia { get; set; }
        public string Justificativa { get; set; } = string.Empty;
    }
}
