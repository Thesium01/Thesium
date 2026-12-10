using System.Security.Claims;
using Microsoft.AspNetCore.Mvc;

namespace OrientAI.API.Controllers;

[ApiController]
public abstract class ApiControllerBase : ControllerBase
{
    protected Guid UsuarioId
    {
        get
        {
            var value = User.FindFirstValue(ClaimTypes.NameIdentifier)
                        ?? User.FindFirstValue("sub");
            return Guid.TryParse(value, out var id) ? id : Guid.Empty;
        }
    }

    protected ActionResult FromResult(Application.Common.Result result) =>
        result.Sucesso ? Ok() : BadRequest(new { erro = result.Erro, erros = result.Erros });

    protected ActionResult<T> FromResult<T>(Application.Common.Result<T> result) =>
        result.Sucesso ? Ok(result.Dados) : BadRequest(new { erro = result.Erro, erros = result.Erros });
}
