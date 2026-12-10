using System.Net.Http.Json;
using System.Text.Json;
using Microsoft.Extensions.Configuration;
using Microsoft.Extensions.Logging;
using OrientAI.Application.Chat;

namespace OrientAI.Infrastructure.Chat;

public sealed class AgentLabChatClient : IConversationalAssistant
{
    private static readonly JsonSerializerOptions Json = new() { PropertyNameCaseInsensitive = true };
    private readonly HttpClient _http;
    private readonly IConfiguration _configuration;
    private readonly ILogger<AgentLabChatClient> _logger;

    public AgentLabChatClient(HttpClient http, IConfiguration configuration, ILogger<AgentLabChatClient> logger)
    {
        _http = http;
        _configuration = configuration;
        _logger = logger;
    }

    public bool Enabled =>
        string.Equals(_configuration["Chat:Enabled"], "true", StringComparison.OrdinalIgnoreCase)
        && !string.IsNullOrWhiteSpace(_configuration["Chat:AgentLabBaseUrl"]);

    public async Task<ChatTurnResponse> TurnAsync(string bearerToken, ChatTurnRequest request, CancellationToken ct = default)
    {
        using var message = new HttpRequestMessage(HttpMethod.Post, "v1/chat/turn")
        {
            Content = JsonContent.Create(SidecarBody(request))
        };
        AttachBearer(message, bearerToken);

        using var response = await _http.SendAsync(message, ct);
        var body = await response.Content.ReadAsStringAsync(ct);
        if (!response.IsSuccessStatusCode)
        {
            _logger.LogWarning("Sidecar de chat {Status}: {Body}", (int)response.StatusCode, body[..Math.Min(body.Length, 400)]);
            throw new HttpRequestException($"Chat sidecar {(int)response.StatusCode}: {body}");
        }
        return JsonSerializer.Deserialize<ChatTurnResponse>(body, Json)
               ?? throw new InvalidOperationException("Sidecar devolveu JSON vazio.");
    }

    public async Task StreamTurnAsync(string bearerToken, ChatTurnRequest request, Stream output, CancellationToken ct = default)
    {
        using var message = new HttpRequestMessage(HttpMethod.Post, "v1/chat/turn/stream")
        {
            Content = JsonContent.Create(SidecarBody(request))
        };
        AttachBearer(message, bearerToken);

        using var response = await _http.SendAsync(message, HttpCompletionOption.ResponseHeadersRead, ct);
        if (!response.IsSuccessStatusCode)
        {
            var body = await response.Content.ReadAsStringAsync(ct);
            _logger.LogWarning("Sidecar stream {Status}: {Body}", (int)response.StatusCode, body[..Math.Min(body.Length, 400)]);
            throw new HttpRequestException($"Chat sidecar {(int)response.StatusCode}: {body}");
        }
        await response.Content.CopyToAsync(output, ct);
    }

    private static object SidecarBody(ChatTurnRequest request) => new
    {
        message = request.Message,
        sessionId = request.SessionId,
        mode = request.Mode,
        groupId = request.GroupId,
        groupTitle = request.GroupTitle
    };

    private static void AttachBearer(HttpRequestMessage message, string bearerToken)
    {
        if (string.IsNullOrWhiteSpace(bearerToken))
            return;
        message.Headers.TryAddWithoutValidation(
            "Authorization",
            bearerToken.StartsWith("Bearer ", StringComparison.OrdinalIgnoreCase) ? bearerToken : $"Bearer {bearerToken}");
    }
}

public sealed class DisabledChatAssistant : IConversationalAssistant
{
    public bool Enabled => false;

    public Task<ChatTurnResponse> TurnAsync(string bearerToken, ChatTurnRequest request, CancellationToken ct = default)
        => Task.FromException<ChatTurnResponse>(new InvalidOperationException(
            "Chat:Enabled=false. Anexe o sidecar agent_lab (Chat:AgentLabBaseUrl) para ativar /api/chat/mensagens."));

    public Task StreamTurnAsync(string bearerToken, ChatTurnRequest request, Stream output, CancellationToken ct = default)
        => Task.FromException(new InvalidOperationException(
            "Chat:Enabled=false. Anexe o sidecar agent_lab (Chat:AgentLabBaseUrl) para ativar /api/chat/mensagens/stream."));
}
