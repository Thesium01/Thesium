using MediatR;
using Microsoft.AspNetCore.Authorization;
using Microsoft.AspNetCore.Mvc;
using OrientAI.Application.Common;
using OrientAI.Application.Erp;
using OrientAI.Domain.Enums;

namespace OrientAI.API.Controllers;

[Route("api/usuarios")]
[Authorize(Policy = "Coordenador")]
public class UsuariosController : ApiControllerBase
{
    private readonly IMediator _m;
    public UsuariosController(IMediator m) => _m = m;

    public record UsuarioRequest(string Nome, string Email, string? SenhaTemporaria, PerfilUsuario Perfil);
    public record AcaoRequest(string Acao);

    [HttpGet]
    public async Task<ActionResult<PagedResult<UsuarioAdminDto>>> Listar([FromQuery] int page = 1, [FromQuery] int pageSize = 25, [FromQuery] string? search = null, CancellationToken ct = default)
        => FromResult(await _m.Send(new ListarUsuariosQuery(page, pageSize, search), ct));

    [HttpPost]
    public async Task<ActionResult<UsuarioAdminDto>> Criar([FromBody] UsuarioRequest r, CancellationToken ct)
        => FromResult(await _m.Send(new CriarUsuarioCommand(r.Nome, r.Email, r.SenhaTemporaria ?? "Temp@123456", r.Perfil), ct));

    [HttpPut("{id:guid}")]
    public async Task<ActionResult<UsuarioAdminDto>> Atualizar(Guid id, [FromBody] UsuarioRequest r, CancellationToken ct)
        => FromResult(await _m.Send(new AtualizarUsuarioCommand(id, r.Nome, r.Perfil), ct));

    [HttpPost("{id:guid}/acao")]
    public async Task<ActionResult> Acao(Guid id, [FromBody] AcaoRequest r, CancellationToken ct)
        => FromResult(await _m.Send(new AlternarUsuarioCommand(id, r.Acao), ct));
}

[Route("api/auth")]
public class AuthExtraController : ApiControllerBase
{
    private readonly IMediator _m;
    public AuthExtraController(IMediator m) => _m = m;

    public record SenhaRequest(string SenhaAtual, string NovaSenha);
    public record EmailRequest(string Email);
    public record TokenSenhaRequest(string Token, string NovaSenha);

    [Authorize]
    [HttpPost("alterar-senha")]
    public async Task<ActionResult> AlterarSenha([FromBody] SenhaRequest r, CancellationToken ct)
        => FromResult(await _m.Send(new AlterarSenhaCommand(UsuarioId, r.SenhaAtual, r.NovaSenha), ct));

    [AllowAnonymous]
    [HttpPost("recuperar-senha")]
    public async Task<ActionResult> Recuperar([FromBody] EmailRequest r, CancellationToken ct)
        => FromResult(await _m.Send(new SolicitarResetSenhaCommand(r.Email), ct));

    [AllowAnonymous]
    [HttpPost("redefinir-senha")]
    public async Task<ActionResult> Redefinir([FromBody] TokenSenhaRequest r, CancellationToken ct)
        => FromResult(await _m.Send(new RedefinirSenhaCommand(r.Token, r.NovaSenha), ct));
}

[Route("api/cursos")]
[Authorize]
public class CursosController : ApiControllerBase
{
    private readonly IMediator _m;
    public CursosController(IMediator m) => _m = m;
    public record CursoRequest(string Nome, string? Codigo, string? Descricao);

    [HttpGet]
    public async Task<ActionResult<IReadOnlyList<CursoDto>>> Listar(CancellationToken ct)
        => FromResult(await _m.Send(new ListarCursosQuery(), ct));

    [HttpPost]
    [Authorize(Policy = "Coordenador")]
    public async Task<ActionResult<CursoDto>> Criar([FromBody] CursoRequest r, CancellationToken ct)
        => FromResult(await _m.Send(new SalvarCursoCommand(null, r.Nome, r.Codigo, r.Descricao), ct));

    [HttpPut("{id:guid}")]
    [Authorize(Policy = "Coordenador")]
    public async Task<ActionResult<CursoDto>> Atualizar(Guid id, [FromBody] CursoRequest r, CancellationToken ct)
        => FromResult(await _m.Send(new SalvarCursoCommand(id, r.Nome, r.Codigo, r.Descricao), ct));

    [HttpPost("{id:guid}/ativar")]
    [Authorize(Policy = "Coordenador")]
    public async Task<ActionResult> Ativar(Guid id, CancellationToken ct)
        => FromResult(await _m.Send(new AlternarCursoCommand(id, true), ct));

    [HttpPost("{id:guid}/desativar")]
    [Authorize(Policy = "Coordenador")]
    public async Task<ActionResult> Desativar(Guid id, CancellationToken ct)
        => FromResult(await _m.Send(new AlternarCursoCommand(id, false), ct));
}

[Route("api/turmas")]
[Authorize]
public class TurmasController : ApiControllerBase
{
    private readonly IMediator _m;
    public TurmasController(IMediator m) => _m = m;
    public record TurmaRequest(Guid CursoId, string Nome, string? AnoSemestre);

    [HttpGet]
    public async Task<ActionResult<IReadOnlyList<TurmaDto>>> Listar([FromQuery] Guid? cursoId, CancellationToken ct)
        => FromResult(await _m.Send(new ListarTurmasQuery(cursoId), ct));

    [HttpPost]
    [Authorize(Policy = "Coordenador")]
    public async Task<ActionResult<TurmaDto>> Criar([FromBody] TurmaRequest r, CancellationToken ct)
        => FromResult(await _m.Send(new SalvarTurmaCommand(null, r.CursoId, r.Nome, r.AnoSemestre), ct));

    [HttpPut("{id:guid}")]
    [Authorize(Policy = "Coordenador")]
    public async Task<ActionResult<TurmaDto>> Atualizar(Guid id, [FromBody] TurmaRequest r, CancellationToken ct)
        => FromResult(await _m.Send(new SalvarTurmaCommand(id, r.CursoId, r.Nome, r.AnoSemestre), ct));

    [HttpPost("{id:guid}/ativar")]
    [Authorize(Policy = "Coordenador")]
    public async Task<ActionResult> Ativar(Guid id, CancellationToken ct)
        => FromResult(await _m.Send(new AlternarTurmaCommand(id, true), ct));

    [HttpPost("{id:guid}/desativar")]
    [Authorize(Policy = "Coordenador")]
    public async Task<ActionResult> Desativar(Guid id, CancellationToken ct)
        => FromResult(await _m.Send(new AlternarTurmaCommand(id, false), ct));
}

[Route("api/linhas-pesquisa")]
[Authorize]
public class LinhasPesquisaController : ApiControllerBase
{
    private readonly IMediator _m;
    public LinhasPesquisaController(IMediator m) => _m = m;
    public record LinhaRequest(string Nome, string? Descricao, Guid? AreaPesquisaId);

    [HttpGet]
    public async Task<ActionResult<IReadOnlyList<LinhaDto>>> Listar(CancellationToken ct)
        => FromResult(await _m.Send(new ListarLinhasQuery(), ct));

    [HttpPost]
    [Authorize(Policy = "Coordenador")]
    public async Task<ActionResult<LinhaDto>> Criar([FromBody] LinhaRequest r, CancellationToken ct)
        => FromResult(await _m.Send(new SalvarLinhaCommand(null, r.Nome, r.Descricao, r.AreaPesquisaId), ct));

    [HttpPut("{id:guid}")]
    [Authorize(Policy = "Coordenador")]
    public async Task<ActionResult<LinhaDto>> Atualizar(Guid id, [FromBody] LinhaRequest r, CancellationToken ct)
        => FromResult(await _m.Send(new SalvarLinhaCommand(id, r.Nome, r.Descricao, r.AreaPesquisaId), ct));

    [HttpPost("{id:guid}/ativar")]
    [Authorize(Policy = "Coordenador")]
    public async Task<ActionResult> Ativar(Guid id, CancellationToken ct)
        => FromResult(await _m.Send(new AlternarLinhaCommand(id, true), ct));

    [HttpPost("{id:guid}/desativar")]
    [Authorize(Policy = "Coordenador")]
    public async Task<ActionResult> Desativar(Guid id, CancellationToken ct)
        => FromResult(await _m.Send(new AlternarLinhaCommand(id, false), ct));
}

[Route("api/periodos")]
[Authorize]
public class PeriodosAdminController : ApiControllerBase
{
    private readonly IMediator _m;
    public PeriodosAdminController(IMediator m) => _m = m;
    public record PeriodoRequest(string Nome, DateOnly DataInicio, DateOnly DataFimInscricao, DateOnly? DataFim);

    [HttpPost]
    [Authorize(Policy = "Coordenador")]
    public async Task<ActionResult<PeriodoAdminDto>> Criar([FromBody] PeriodoRequest r, CancellationToken ct)
        => FromResult(await _m.Send(new SalvarPeriodoCommand(null, r.Nome, r.DataInicio, r.DataFimInscricao, r.DataFim), ct));

    [HttpPut("{id:guid}")]
    [Authorize(Policy = "Coordenador")]
    public async Task<ActionResult<PeriodoAdminDto>> Atualizar(Guid id, [FromBody] PeriodoRequest r, CancellationToken ct)
        => FromResult(await _m.Send(new SalvarPeriodoCommand(id, r.Nome, r.DataInicio, r.DataFimInscricao, r.DataFim), ct));

    [HttpPost("{id:guid}/encerrar")]
    [Authorize(Policy = "Coordenador")]
    public async Task<ActionResult> Encerrar(Guid id, CancellationToken ct)
        => FromResult(await _m.Send(new EncerrarPeriodoCommand(id), ct));
}

[Route("api/admin")]
[Authorize(Policy = "Coordenador")]
public class AdminOpsController : ApiControllerBase
{
    private readonly IMediator _m;
    public AdminOpsController(IMediator m) => _m = m;

    public record AreaRequest(string Nome, string? Descricao);
    public record TechRequest(string Nome, string? Categoria);
    public record ConfigRequest(string Chave, string ValorJson, string? Descricao);

    [HttpPost("areas")]
    public async Task<ActionResult<AreaAdminDto>> CriarArea([FromBody] AreaRequest r, CancellationToken ct)
        => FromResult(await _m.Send(new SalvarAreaCommand(null, r.Nome, r.Descricao), ct));

    [HttpPut("areas/{id:guid}")]
    public async Task<ActionResult<AreaAdminDto>> AtualizarArea(Guid id, [FromBody] AreaRequest r, CancellationToken ct)
        => FromResult(await _m.Send(new SalvarAreaCommand(id, r.Nome, r.Descricao), ct));

    [HttpPost("areas/{id:guid}/ativar")]
    public async Task<ActionResult> AtivarArea(Guid id, CancellationToken ct)
        => FromResult(await _m.Send(new AlternarAreaCommand(id, true), ct));

    [HttpPost("areas/{id:guid}/desativar")]
    public async Task<ActionResult> DesativarArea(Guid id, CancellationToken ct)
        => FromResult(await _m.Send(new AlternarAreaCommand(id, false), ct));

    [HttpPost("tecnologias")]
    public async Task<ActionResult<TechAdminDto>> CriarTech([FromBody] TechRequest r, CancellationToken ct)
        => FromResult(await _m.Send(new SalvarTechCommand(null, r.Nome, r.Categoria), ct));

    [HttpPut("tecnologias/{id:guid}")]
    public async Task<ActionResult<TechAdminDto>> AtualizarTech(Guid id, [FromBody] TechRequest r, CancellationToken ct)
        => FromResult(await _m.Send(new SalvarTechCommand(id, r.Nome, r.Categoria), ct));

    [HttpPost("tecnologias/{id:guid}/ativar")]
    public async Task<ActionResult> AtivarTech(Guid id, CancellationToken ct)
        => FromResult(await _m.Send(new AlternarTechCommand(id, true), ct));

    [HttpPost("tecnologias/{id:guid}/desativar")]
    public async Task<ActionResult> DesativarTech(Guid id, CancellationToken ct)
        => FromResult(await _m.Send(new AlternarTechCommand(id, false), ct));

    [HttpGet("config/{chave}")]
    public async Task<ActionResult<ConfigDto>> ObterConfig(string chave, CancellationToken ct)
        => FromResult(await _m.Send(new ObterConfigQuery(chave), ct));

    [HttpPut("config")]
    public async Task<ActionResult<ConfigDto>> SalvarConfig([FromBody] ConfigRequest r, CancellationToken ct)
        => FromResult(await _m.Send(new SalvarConfigCommand(r.Chave, r.ValorJson, r.Descricao), ct));

    [HttpGet("auditoria")]
    public async Task<ActionResult<PagedResult<AuditoriaDto>>> Auditoria([FromQuery] int page = 1, [FromQuery] int pageSize = 25, CancellationToken ct = default)
        => FromResult(await _m.Send(new ListarAuditoriaQuery(page, pageSize), ct));

    [HttpGet("emails")]
    public async Task<ActionResult<PagedResult<EmailDto>>> Emails([FromQuery] int page = 1, [FromQuery] int pageSize = 25, CancellationToken ct = default)
        => FromResult(await _m.Send(new ListarEmailsQuery(page, pageSize), ct));

    public record ImportCsvRequest(string Csv);

    [HttpPost("alunos/importar-csv")]
    public async Task<ActionResult<string>> ImportarAlunos([FromBody] ImportCsvRequest r, CancellationToken ct)
        => FromResult(await _m.Send(new ImportarAlunosCsvCommand(UsuarioId, r.Csv), ct));
}

[Route("api/dashboard")]
[Authorize]
public class DashboardPerfilController : ApiControllerBase
{
    private readonly IMediator _m;
    public DashboardPerfilController(IMediator m) => _m = m;

    [HttpGet("me")]
    public async Task<ActionResult<DashboardPerfilDto>> Me(CancellationToken ct)
    {
        var perfil = User.FindFirst("perfil")?.Value
                     ?? User.FindFirst(System.Security.Claims.ClaimTypes.Role)?.Value
                     ?? "Aluno";
        return FromResult(await _m.Send(new ObterDashboardPerfilQuery(UsuarioId, perfil), ct));
    }
}

[Route("api/propostas")]
[Authorize]
public class PropostasExtrasController : ApiControllerBase
{
    private readonly IMediator _m;
    public PropostasExtrasController(IMediator m) => _m = m;
    public record ComentarioRequest(string Texto);

    [HttpGet("{id:guid}/comentarios")]
    public async Task<ActionResult<IReadOnlyList<ComentarioDto>>> Comentarios(Guid id, CancellationToken ct)
        => FromResult(await _m.Send(new ListarComentariosQuery(id), ct));

    [HttpPost("{id:guid}/comentarios")]
    public async Task<ActionResult<ComentarioDto>> Comentar(Guid id, [FromBody] ComentarioRequest r, CancellationToken ct)
        => FromResult(await _m.Send(new AdicionarComentarioCommand(id, UsuarioId, r.Texto), ct));

    [HttpGet("{id:guid}/documentos")]
    public async Task<ActionResult<IReadOnlyList<DocumentoDto>>> Documentos(Guid id, CancellationToken ct)
        => FromResult(await _m.Send(new ListarDocumentosQuery(id), ct));
}

[Route("api/grupos")]
[Authorize]
public class GruposConvitesController : ApiControllerBase
{
    private readonly IMediator _m;
    public GruposConvitesController(IMediator m) => _m = m;

    [HttpPost("{id:guid}/convites/aceitar")]
    [Authorize(Policy = "Aluno")]
    public async Task<ActionResult> Aceitar(Guid id, CancellationToken ct)
        => FromResult(await _m.Send(new AceitarConviteCommand(id, UsuarioId), ct));

    [HttpPost("{id:guid}/convites/recusar")]
    [Authorize(Policy = "Aluno")]
    public async Task<ActionResult> Recusar(Guid id, CancellationToken ct)
        => FromResult(await _m.Send(new RecusarConviteCommand(id, UsuarioId), ct));
}
