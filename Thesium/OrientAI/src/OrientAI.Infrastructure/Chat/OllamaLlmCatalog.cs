using System.Net.Http.Json;
using System.Text.Json;
using Microsoft.Extensions.Configuration;
using Microsoft.Extensions.Logging;
using OrientAI.Application.Chat;
using OrientAI.Domain.Entities;
using OrientAI.Domain.Interfaces;

namespace OrientAI.Infrastructure.Chat;

/// <summary>
/// Lista e puxa modelos no Ollama da VPC (mesma rede da API). Persiste ChatModel.
/// </summary>
public sealed class OllamaLlmCatalog : ILlmCatalog
{
    private readonly HttpClient _http;
    private readonly IConfiguration _configuration;
    private readonly ICatalogoAdminRepository _admin;
    private readonly IUnitOfWork _uow;
    private readonly ILogger<OllamaLlmCatalog> _logger;

    public OllamaLlmCatalog(
        HttpClient http,
        IConfiguration configuration,
        ICatalogoAdminRepository admin,
        IUnitOfWork uow,
        ILogger<OllamaLlmCatalog> logger)
    {
        _http = http;
        _configuration = configuration;
        _admin = admin;
        _uow = uow;
        _logger = logger;
    }

    public async Task<LlmModelCatalogDto> ListAsync(CancellationToken ct = default)
    {
        var installed = await ListInstalledAsync(ct);
        var allowed = Allowed();
        var active = await ActiveAsync(ct);
        var provider = LlmCatalogFile.Find(active)?.Provider ?? "ollama";
        return new LlmModelCatalogDto(active, installed, allowed, provider);
    }

    public async Task<LlmModelCatalogDto> ActivateAsync(string model, CancellationToken ct = default)
    {
        var name = (model ?? "").Trim();
        if (string.IsNullOrWhiteSpace(name))
            throw new InvalidOperationException("Modelo vazio.");

        var catalog = await ListAsync(ct);
        if (!catalog.Allowed.Contains(name, StringComparer.OrdinalIgnoreCase)
            && !catalog.Installed.Contains(name, StringComparer.OrdinalIgnoreCase))
            throw new InvalidOperationException(
                $"Modelo '{name}' fora da allowlist. Permitidos: {string.Join(", ", catalog.Allowed)}");

        var remote = string.Equals(LlmCatalogFile.Find(name)?.Provider, "deepseek", StringComparison.OrdinalIgnoreCase);
        if (!remote && !catalog.Installed.Contains(name, StringComparer.OrdinalIgnoreCase))
        {
            _logger.LogInformation("Pull Ollama do modelo de tool-calling {Model}", name);
            using var pull = await _http.PostAsJsonAsync("api/pull", new { name, stream = false }, ct);
            pull.EnsureSuccessStatusCode();
        }

        var json = JsonSerializer.Serialize(new { model = name });
        var config = await _admin.ObterConfigAsync("ChatModel", ct);
        if (config is null)
        {
            config = ConfiguracaoSistema.Criar("ChatModel", json, "Modelo conversacional (Ollama)");
            await _admin.AdicionarConfigAsync(config, ct);
        }
        else
            config.AtualizarValor(json);

        await _admin.AdicionarAuditoriaAsync(
            AuditoriaLog.Criar(null, "SalvarConfig", "ConfiguracaoSistema", "ChatModel", name, null), ct);
        await _uow.SaveChangesAsync(ct);
        return await ListAsync(ct);
    }

    private async Task<IReadOnlyList<string>> ListInstalledAsync(CancellationToken ct)
    {
        try
        {
            using var response = await _http.GetAsync("api/tags", ct);
            response.EnsureSuccessStatusCode();
            using var doc = JsonDocument.Parse(await response.Content.ReadAsStringAsync(ct));
            var names = new List<string>();
            if (doc.RootElement.TryGetProperty("models", out var models) && models.ValueKind == JsonValueKind.Array)
            {
                foreach (var item in models.EnumerateArray())
                {
                    if (item.TryGetProperty("name", out var name))
                        names.Add(name.GetString() ?? "");
                }
            }
            return names.Where(n => n.Length > 0).ToList();
        }
        catch (Exception ex)
        {
            _logger.LogWarning(ex, "Não foi possível listar modelos no Ollama");
            return [];
        }
    }

    private async Task<string?> ActiveAsync(CancellationToken ct)
    {
        var saved = await _admin.ObterConfigAsync("ChatModel", ct);
        if (saved?.ValorJson is { Length: > 0 } raw)
        {
            try
            {
                using var doc = JsonDocument.Parse(raw);
                if (doc.RootElement.TryGetProperty("model", out var model))
                    return model.GetString();
            }
            catch (JsonException)
            {
                return raw.Trim('"');
            }
        }
        return _configuration["OpenAI:Model"];
    }

    private IReadOnlyList<string> Allowed()
    {
        var values = _configuration.GetSection("Chat:AllowedModels")
            .GetChildren()
            .Select(c => c.Value)
            .Where(v => !string.IsNullOrWhiteSpace(v))
            .Select(v => v!)
            .ToList();
        if (values.Count > 0)
            return values;
        return LlmCatalogFile.ChatModelIds();
    }
}
