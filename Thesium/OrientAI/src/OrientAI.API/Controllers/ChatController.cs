using Microsoft.AspNetCore.Authorization;
using Microsoft.AspNetCore.Mvc;
using Microsoft.Extensions.Configuration;
using OrientAI.Application.Chat;

namespace OrientAI.API.Controllers;

[Route("api/chat")]
[Authorize]
public class ChatController : ApiControllerBase
{
    private readonly IConversationalAssistant _assistant;
    private readonly ILlmCatalog _catalog;
    private readonly IConfiguration _configuration;

    public ChatController(IConversationalAssistant assistant, ILlmCatalog catalog, IConfiguration configuration)
    {
        _assistant = assistant;
        _catalog = catalog;
        _configuration = configuration;
    }

    [HttpGet("status")]
    public async Task<ActionResult<ChatStatusDto>> Status(CancellationToken ct)
    {
        var catalog = await _catalog.ListAsync(ct);
        var simulated = !string.Equals(_configuration["Chat:SimulatedRender"], "false", StringComparison.OrdinalIgnoreCase);
        var model = catalog.Active is null
            ? null
            : new ChatModelInfo("ollama", catalog.Active, _assistant.Enabled ? "llm" : "sidecar-off");
        return Ok(new ChatStatusDto(
            _assistant.Enabled,
            simulated,
            _configuration["Chat:AgentLabBaseUrl"],
            model,
            catalog.Allowed));
    }

    [HttpPost("mensagens")]
    public async Task<ActionResult<ChatTurnResponse>> Mensagens([FromBody] ChatTurnRequest request, CancellationToken ct)
    {
        if (!_assistant.Enabled)
        {
            return StatusCode(StatusCodes.Status501NotImplemented, new
            {
                erro = "Chat ainda não anexado ao backend. Rode o sidecar (exemplo_chat.sh) ou defina Chat:Enabled e Chat:AgentLabBaseUrl.",
                contrato = "/v1/chat/turn"
            });
        }

        var header = Request.Headers.Authorization.ToString();
        try
        {
            return Ok(await _assistant.TurnAsync(header, request, ct));
        }
        catch (HttpRequestException ex)
        {
            return StatusCode(StatusCodes.Status502BadGateway, new { erro = ex.Message });
        }
    }

    [HttpPost("mensagens/stream")]
    public async Task MensagensStream([FromBody] ChatTurnRequest request, CancellationToken ct)
    {
        if (!_assistant.Enabled)
        {
            Response.StatusCode = StatusCodes.Status501NotImplemented;
            await Response.WriteAsJsonAsync(new
            {
                erro = "Chat ainda não anexado ao backend. Rode o sidecar ou defina Chat:Enabled e Chat:AgentLabBaseUrl.",
                contrato = "/v1/chat/turn/stream"
            }, ct);
            return;
        }

        var header = Request.Headers.Authorization.ToString();
        Response.ContentType = "text/event-stream";
        Response.Headers.CacheControl = "no-cache";
        try
        {
            await _assistant.StreamTurnAsync(header, request, Response.Body, ct);
        }
        catch (HttpRequestException ex)
        {
            if (!Response.HasStarted)
            {
                Response.StatusCode = StatusCodes.Status502BadGateway;
                await Response.WriteAsJsonAsync(new { erro = ex.Message }, ct);
            }
        }
    }
}

[Route("api/admin/llm")]
[Authorize(Policy = "Coordenador")]
public class LlmCatalogController : ApiControllerBase
{
    private readonly ILlmCatalog _catalog;
    public LlmCatalogController(ILlmCatalog catalog) => _catalog = catalog;

    [HttpGet]
    public async Task<ActionResult<LlmModelCatalogDto>> Listar(CancellationToken ct)
        => Ok(await _catalog.ListAsync(ct));

    [HttpPost]
    public async Task<ActionResult<LlmModelCatalogDto>> Ativar([FromBody] ActivateLlmRequest request, CancellationToken ct)
    {
        try
        {
            return Ok(await _catalog.ActivateAsync(request.Name, ct));
        }
        catch (InvalidOperationException ex)
        {
            return BadRequest(new { erro = ex.Message });
        }
        catch (HttpRequestException ex)
        {
            return StatusCode(StatusCodes.Status502BadGateway, new { erro = ex.Message });
        }
    }
}
