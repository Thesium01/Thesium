using Microsoft.Extensions.Configuration;
using OrientAI.Infrastructure.Embeddings;

var professors = 8;
string? output = null;
for (var i = 0; i < args.Length; i++)
{
    if (args[i] is "--professores" or "-p" && i + 1 < args.Length && int.TryParse(args[i + 1], out var count))
    {
        professors = count;
        i++;
    }
    else if (args[i] is "--out" or "-o" && i + 1 < args.Length)
    {
        output = args[++i];
    }
    else if (args[i] is "--help" or "-h")
    {
        Console.WriteLine("""
            Mede tokens, tempo e custo de lista de ollama, voyage e jina na carga de um match.

            Uso: analisar-embeddings.sh [--professores 8] [--out arquivo.md]

            Chaves, se for medir Voyage ou Jina: VOYAGE_API_KEY e JINA_API_KEY.
            Ollama usa Embeddings:BaseUrl de appsettings.json (padrão http://127.0.0.1:11434).
            """);
        return;
    }
}

var settings = FindAppSettings();
var configuration = new ConfigurationBuilder()
    .AddJsonFile(settings, optional: false)
    .AddEnvironmentVariables()
    .Build();

var report = await EmbeddingCostProbe.RunAsync(configuration, professors);
var markdown = report.ToMarkdown();
Console.WriteLine(markdown);

if (!string.IsNullOrWhiteSpace(output))
{
    var path = Path.GetFullPath(output);
    var directory = Path.GetDirectoryName(path);
    if (!string.IsNullOrEmpty(directory))
        Directory.CreateDirectory(directory);
    await File.WriteAllTextAsync(path, markdown);
    Console.WriteLine($"Gravado em {path}");
}

static string FindAppSettings()
{
    var dir = new DirectoryInfo(AppContext.BaseDirectory);
    while (dir is not null)
    {
        var candidate = Path.Combine(dir.FullName, "src", "OrientAI.API", "appsettings.json");
        if (File.Exists(candidate))
            return candidate;
        candidate = Path.Combine(dir.FullName, "OrientAI.API", "appsettings.json");
        if (File.Exists(candidate))
            return candidate;
        dir = dir.Parent;
    }

    throw new InvalidOperationException("appsettings.json da API não encontrado a partir do executável.");
}
