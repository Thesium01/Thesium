using System.Text.Json.Serialization;

namespace OrientAI.Application.Chat;

/// <summary>
/// Contrato HTTP do chat conversacional. Espelha agent_lab/app/chat/contract.py.
/// O sidecar Python já fala este JSON; o controller .NET só reencaminha quando Chat:Enabled.
/// </summary>
public record ChatTurnRequest(
    string Message,
    string? SessionId = null,
    string? Mode = null,
    string? GroupId = null,
    string? GroupTitle = null);

public record ChatUiAction(string Id, string Label, string Prompt, string Kind = "default");

public record ChatUiHint(
    string? RefreshGroupId,
    bool RefreshGroups = false,
    bool PendingConfirm = false,
    IReadOnlyList<ChatUiAction>? Actions = null);

public record ChatSuggestion(string Id, string Label, string Prompt);

public record ChatModelInfo(string Provider, string Name, string Mode, bool Conversational = true);

public record ChatTurnResponse(
    string SessionId,
    bool Blocked,
    string? BlockReason,
    string Scope,
    string Answer,
    string Intent,
    double Confidence,
    IReadOnlyList<string> UsedTools,
    IReadOnlyList<object>? Evidence,
    IReadOnlyList<string> Errors,
    IReadOnlyList<string> GuardrailResults,
    IReadOnlyList<ChatSuggestion> Suggestions,
    ChatModelInfo Model,
    object? Presentation,
    string TraceId,
    ChatUiHint? Ui = null,
    string Engine = "unspecified",
    bool Degraded = false,
    string? DegradedReason = null);

public record ChatStatusDto(
    bool Enabled,
    bool SimulatedRender,
    string? AgentLabBaseUrl,
    ChatModelInfo? Model,
    IReadOnlyList<string> AllowedModels);

public record LlmModelCatalogDto(
    string? Active,
    IReadOnlyList<string> Installed,
    IReadOnlyList<string> Allowed,
    string Provider);

public record ActivateLlmRequest(string Name, bool ApplyOnAws = true);

public interface IConversationalAssistant
{
    bool Enabled { get; }
    Task<ChatTurnResponse> TurnAsync(string bearerToken, ChatTurnRequest request, CancellationToken ct = default);
    Task StreamTurnAsync(string bearerToken, ChatTurnRequest request, Stream output, CancellationToken ct = default);
}

public interface ILlmCatalog
{
    Task<LlmModelCatalogDto> ListAsync(CancellationToken ct = default);
    Task<LlmModelCatalogDto> ActivateAsync(string model, CancellationToken ct = default);
}
