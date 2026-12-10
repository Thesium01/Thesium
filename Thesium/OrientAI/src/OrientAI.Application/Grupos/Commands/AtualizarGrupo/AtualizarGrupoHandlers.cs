using FluentValidation;
using MediatR;
using OrientAI.Application.Common;
using OrientAI.Application.Grupos.Commands.CriarGrupo;
using OrientAI.Domain.Entities;
using OrientAI.Domain.Enums;
using OrientAI.Domain.Interfaces;

namespace OrientAI.Application.Grupos.Commands.AtualizarGrupo;

public record AtualizarGrupoCommand(
    Guid GrupoId,
    Guid UsuarioId,
    string Titulo,
    string Tema,
    string Resumo,
    string? PalavrasChave) : IRequest<Result<GrupoDto>>;

public class AtualizarGrupoCommandValidator : AbstractValidator<AtualizarGrupoCommand>
{
    public AtualizarGrupoCommandValidator()
    {
        RuleFor(x => x.Titulo).NotEmpty().MaximumLength(200);
        RuleFor(x => x.Tema).NotEmpty().MaximumLength(300);
        RuleFor(x => x.Resumo).NotEmpty().MaximumLength(4000);
    }
}

public class AtualizarGrupoCommandHandler : IRequestHandler<AtualizarGrupoCommand, Result<GrupoDto>>
{
    private readonly IGrupoTccRepository _grupos;
    private readonly IAlunoRepository _alunos;
    private readonly IUnitOfWork _uow;

    public AtualizarGrupoCommandHandler(IGrupoTccRepository grupos, IAlunoRepository alunos, IUnitOfWork uow)
    {
        _grupos = grupos;
        _alunos = alunos;
        _uow = uow;
    }

    public async Task<Result<GrupoDto>> Handle(AtualizarGrupoCommand request, CancellationToken ct)
    {
        var aluno = await _alunos.ObterPorUsuarioIdAsync(request.UsuarioId, ct);
        if (aluno is null)
            return Result<GrupoDto>.Fail("Somente alunos podem editar grupos.");

        var grupo = await _grupos.ObterPorIdAsync(request.GrupoId, ct);
        if (grupo is null)
            return Result<GrupoDto>.Fail("Grupo não encontrado.");

        var lider = grupo.Membros.FirstOrDefault(m => m.AlunoId == aluno.Id && m.EhLider);
        if (lider is null)
            return Result<GrupoDto>.Fail("Apenas o líder do grupo pode editá-lo.");

        try
        {
            grupo.AtualizarDados(request.Titulo, request.Tema, request.Resumo, request.PalavrasChave);
        }
        catch (InvalidOperationException ex)
        {
            return Result<GrupoDto>.Fail(ex.Message);
        }

        await _uow.SaveChangesAsync(ct);
        return Result<GrupoDto>.Ok(CriarGrupoCommandHandler.Map(grupo));
    }
}

public record AdicionarMembroGrupoCommand(Guid GrupoId, Guid UsuarioId, Guid AlunoId) : IRequest<Result>;
public record ListarMembrosGrupoQuery(Guid GrupoId) : IRequest<Result<IReadOnlyList<MembroDto>>>;
public record MembroDto(Guid AlunoId, string Nome, string Email, bool EhLider, string StatusConvite);

public class AdicionarMembroGrupoCommandHandler : IRequestHandler<AdicionarMembroGrupoCommand, Result>
{
    private readonly IGrupoTccRepository _grupos;
    private readonly IAlunoRepository _alunos;
    private readonly INotificacaoRepository _notificacoes;
    private readonly IUnitOfWork _uow;

    public AdicionarMembroGrupoCommandHandler(
        IGrupoTccRepository grupos,
        IAlunoRepository alunos,
        INotificacaoRepository notificacoes,
        IUnitOfWork uow)
    {
        _grupos = grupos;
        _alunos = alunos;
        _notificacoes = notificacoes;
        _uow = uow;
    }

    public async Task<Result> Handle(AdicionarMembroGrupoCommand request, CancellationToken ct)
    {
        var liderAluno = await _alunos.ObterPorUsuarioIdAsync(request.UsuarioId, ct);
        if (liderAluno is null)
            return Result.Fail("Somente alunos podem convidar membros.");

        var grupo = await _grupos.ObterPorIdAsync(request.GrupoId, ct);
        if (grupo is null)
            return Result.Fail("Grupo não encontrado.");

        if (!grupo.Membros.Any(m => m.AlunoId == liderAluno.Id && m.EhLider))
            return Result.Fail("Apenas o líder pode convidar membros.");

        var convidado = await _alunos.ObterPorIdAsync(request.AlunoId, ct);
        if (convidado is null)
            return Result.Fail("Aluno não encontrado.");

        if (grupo.Membros.Any(m => m.AlunoId == request.AlunoId))
            return Result.Fail("Aluno já faz parte do grupo.");

        var membro = MembroGrupo.Convidar(grupo.Id, request.AlunoId);
        await _grupos.AdicionarMembroAsync(membro, ct);

        await _notificacoes.AdicionarAsync(Notificacao.Criar(
            convidado.UsuarioId,
            "Convite para grupo",
            $"Você foi convidado para o grupo \"{grupo.Titulo}\".",
            TipoNotificacao.ConviteGrupo,
            "GrupoTcc",
            grupo.Id), ct);

        await _uow.SaveChangesAsync(ct);
        return Result.Ok();
    }
}

public class ListarMembrosGrupoQueryHandler : IRequestHandler<ListarMembrosGrupoQuery, Result<IReadOnlyList<MembroDto>>>
{
    private readonly IGrupoTccRepository _grupos;
    public ListarMembrosGrupoQueryHandler(IGrupoTccRepository grupos) => _grupos = grupos;

    public async Task<Result<IReadOnlyList<MembroDto>>> Handle(ListarMembrosGrupoQuery request, CancellationToken ct)
    {
        var membros = await _grupos.ListarMembrosAsync(request.GrupoId, ct);
        var dtos = membros.Select(m => new MembroDto(
            m.AlunoId,
            m.Aluno?.Usuario?.Nome ?? string.Empty,
            m.Aluno?.Usuario?.Email ?? string.Empty,
            m.EhLider,
            m.StatusConvite.ToString())).ToList();
        return Result<IReadOnlyList<MembroDto>>.Ok(dtos);
    }
}
