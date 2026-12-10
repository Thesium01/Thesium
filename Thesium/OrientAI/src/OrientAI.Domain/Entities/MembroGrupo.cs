using OrientAI.Domain.Enums;

namespace OrientAI.Domain.Entities;

/// <summary>Membro do grupo (conceito: GrupoAluno). Tabela: MembrosGrupo.</summary>
public class MembroGrupo
{
    public Guid GrupoTccId { get; private set; }
    public Guid AlunoId { get; private set; }
    public bool EhLider { get; private set; }
    public StatusConviteGrupo StatusConvite { get; private set; } = StatusConviteGrupo.Aceito;
    public DateTime EntradaEm { get; private set; } = DateTime.UtcNow;
    public DateTime? DataResposta { get; private set; }

    public GrupoTcc GrupoTcc { get; private set; } = null!;
    public Aluno Aluno { get; private set; } = null!;

    private MembroGrupo() { }

    public static MembroGrupo Criar(Guid grupoTccId, Guid alunoId, bool ehLider)
    {
        return new MembroGrupo
        {
            GrupoTccId = grupoTccId,
            AlunoId = alunoId,
            EhLider = ehLider,
            StatusConvite = StatusConviteGrupo.Aceito,
            DataResposta = DateTime.UtcNow
        };
    }

    public static MembroGrupo Convidar(Guid grupoTccId, Guid alunoId)
    {
        return new MembroGrupo
        {
            GrupoTccId = grupoTccId,
            AlunoId = alunoId,
            EhLider = false,
            StatusConvite = StatusConviteGrupo.Pendente
        };
    }

    public void Aceitar()
    {
        StatusConvite = StatusConviteGrupo.Aceito;
        DataResposta = DateTime.UtcNow;
    }

    public void Recusar()
    {
        StatusConvite = StatusConviteGrupo.Recusado;
        DataResposta = DateTime.UtcNow;
    }
}
