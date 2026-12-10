using System.Text.Json;

namespace OrientAI.Infrastructure.Chat;

public sealed record LlmCatalogEntry(string Id, string Provider, string Tier, string Notes);

/// <summary>
/// Lê <c>catalog/llm-models.json</c>, a mesma allowlist do sidecar Python.
/// </summary>
public static class LlmCatalogFile
{
    public static IReadOnlyList<LlmCatalogEntry> Load()
    {
        var path = ResolvePath()
            ?? throw new InvalidOperationException("catalog/llm-models.json ausente. Defina LLM_CATALOG_PATH.");
        using var doc = JsonDocument.Parse(File.ReadAllText(path));
        var list = new List<LlmCatalogEntry>();
        foreach (var row in doc.RootElement.GetProperty("models").EnumerateArray())
        {
            list.Add(new LlmCatalogEntry(
                row.GetProperty("id").GetString() ?? "",
                row.GetProperty("provider").GetString() ?? "",
                row.GetProperty("tier").GetString() ?? "",
                row.TryGetProperty("notes", out var notes) ? notes.GetString() ?? "" : ""));
        }
        return list;
    }

    public static IReadOnlyList<string> ChatModelIds() =>
        Load()
            .Where(m => m.Tier is "interpretation" or "tool-calling")
            .Select(m => m.Id)
            .ToList();

    public static LlmCatalogEntry? Find(string? id)
    {
        if (string.IsNullOrWhiteSpace(id))
            return null;
        return Load().FirstOrDefault(m => string.Equals(m.Id, id, StringComparison.OrdinalIgnoreCase));
    }

    public static string? ResolvePath()
    {
        var env = Environment.GetEnvironmentVariable("LLM_CATALOG_PATH");
        if (!string.IsNullOrWhiteSpace(env) && File.Exists(env))
            return env;

        foreach (var start in new[] { AppContext.BaseDirectory, Directory.GetCurrentDirectory() })
        {
            var dir = new DirectoryInfo(start);
            for (var i = 0; i < 8 && dir is not null; i++, dir = dir.Parent)
            {
                var catalog = Path.Combine(dir.FullName, "catalog", "llm-models.json");
                if (File.Exists(catalog))
                    return catalog;
            }
        }

        var copied = Path.Combine(AppContext.BaseDirectory, "llm-models.json");
        return File.Exists(copied) ? copied : null;
    }
}
