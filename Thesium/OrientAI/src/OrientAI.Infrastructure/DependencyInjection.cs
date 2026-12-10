using Microsoft.EntityFrameworkCore;
using Microsoft.Extensions.Configuration;
using Microsoft.Extensions.DependencyInjection;
using Microsoft.Extensions.Logging;
using OrientAI.Application.Chat;
using OrientAI.Application.Interfaces;
using OrientAI.Domain.Interfaces;
using OrientAI.Infrastructure.Auth;
using OrientAI.Infrastructure.Chat;
using OrientAI.Infrastructure.Embeddings;
using OrientAI.Infrastructure.Matching;
using OrientAI.Infrastructure.OpenAI;
using OrientAI.Infrastructure.Persistence;
using OrientAI.Infrastructure.Persistence.Repositories;
using OrientAI.Infrastructure.VectorStore;

namespace OrientAI.Infrastructure;

public static class DependencyInjection
{
    public static IServiceCollection AddInfrastructure(this IServiceCollection services, string connectionString)
    {
        services.AddDbContext<AppDbContext>(options =>
            options.UseSqlServer(connectionString));

        services.AddScoped<IUnitOfWork, UnitOfWork>();
        services.AddScoped<IUsuarioRepository, UsuarioRepository>();
        services.AddScoped<IAlunoRepository, AlunoRepository>();
        services.AddScoped<IProfessorRepository, ProfessorRepository>();
        services.AddScoped<IGrupoTccRepository, GrupoTccRepository>();
        services.AddScoped<ISugestaoMatchRepository, SugestaoMatchRepository>();
        services.AddScoped<IAreaPesquisaRepository, AreaPesquisaRepository>();
        services.AddScoped<IDecisaoOrientacaoRepository, DecisaoOrientacaoRepository>();
        services.AddScoped<IPeriodoRepository, PeriodoRepository>();
        services.AddScoped<ITecnologiaRepository, TecnologiaRepository>();
        services.AddScoped<IPropostaRepository, PropostaRepository>();
        services.AddScoped<IAlocacaoRepository, AlocacaoRepository>();
        services.AddScoped<INotificacaoRepository, NotificacaoRepository>();
        services.AddScoped<ICatalogoAdminRepository, CatalogoAdminRepository>();

        services.AddScoped<ITokenService, JwtTokenService>();
        services.AddScoped<IPasswordHasher, BcryptPasswordHasher>();
        services.AddHttpClient<OpenAiMatchingService>(client =>
        {
            client.Timeout = TimeSpan.FromMinutes(4);
        });
        services.AddHttpClient("orientai-embeddings", client =>
        {
            client.Timeout = TimeSpan.FromMinutes(3);
        });
        services.AddScoped<IEmbeddingClient>(sp =>
        {
            var http = sp.GetRequiredService<IHttpClientFactory>().CreateClient("orientai-embeddings");
            var config = sp.GetRequiredService<IConfiguration>();
            var loggers = sp.GetRequiredService<ILoggerFactory>();
            return EmbeddingClientFactory.Create(http, config, loggers);
        });
        services.AddHttpClient<ILlmCatalog, OllamaLlmCatalog>((sp, client) =>
        {
            var config = sp.GetRequiredService<IConfiguration>();
            var baseUrl = (config["Embeddings:BaseUrl"] ?? "http://127.0.0.1:11434").TrimEnd('/') + "/";
            client.BaseAddress = new Uri(baseUrl);
            client.Timeout = TimeSpan.FromMinutes(10);
        });
        services.AddHttpClient<AgentLabChatClient>((sp, client) =>
        {
            var config = sp.GetRequiredService<IConfiguration>();
            var url = (config["Chat:AgentLabBaseUrl"] ?? "").TrimEnd('/') + "/";
            if (Uri.TryCreate(url, UriKind.Absolute, out var uri))
                client.BaseAddress = uri;
            client.Timeout = TimeSpan.FromMinutes(2);
        });
        services.AddScoped<IConversationalAssistant>(sp =>
        {
            var config = sp.GetRequiredService<IConfiguration>();
            var enabled = string.Equals(config["Chat:Enabled"], "true", StringComparison.OrdinalIgnoreCase)
                          && !string.IsNullOrWhiteSpace(config["Chat:AgentLabBaseUrl"]);
            return enabled
                ? sp.GetRequiredService<AgentLabChatClient>()
                : sp.GetRequiredService<DisabledChatAssistant>();
        });
        services.AddSingleton<DisabledChatAssistant>();
        services.AddHttpClient<IVectorIndex, QdrantVectorIndex>(client =>
        {
            client.Timeout = TimeSpan.FromMinutes(1);
        });
        services.AddScoped<EmbeddingMatchingService>();
        services.AddScoped<IOpenAiMatchingService, CompositeMatchingService>();

        return services;
    }

    public static Task SeedAsync(this IServiceProvider services) =>
        DemoDataSeeder.SeedAsync(services);
}
