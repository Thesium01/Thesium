using OrientAI.Domain.Common;

namespace OrientAI.Domain.Entities;

public class Aluno : EntityBase
{
    public Guid UsuarioId { get; private set; }
    public string? Matricula { get; private set; }
    public string? Curso { get; private set; }
    public string? Turma { get; private set; }
    public Guid? CursoId { get; private set; }
    public Guid? TurmaId { get; private set; }

    public Usuario Usuario { get; private set; } = null!;
    public Curso? CursoRef { get; private set; }
    public Turma? TurmaRef { get; private set; }
    public ICollection<MembroGrupo> Membresias { get; private set; } = new List<MembroGrupo>();

    private Aluno() { }

    public static Aluno Criar(Guid usuarioId, string? matricula = null, string? curso = null, string? turma = null)
    {
        return new Aluno
        {
            UsuarioId = usuarioId,
            Matricula = matricula,
            Curso = curso,
            Turma = turma
        };
    }

    public void AtualizarPerfil(string? matricula, string? curso, string? turma, Guid? cursoId = null, Guid? turmaId = null)
    {
        Matricula = string.IsNullOrWhiteSpace(matricula) ? null : matricula.Trim();
        Curso = string.IsNullOrWhiteSpace(curso) ? null : curso.Trim();
        Turma = string.IsNullOrWhiteSpace(turma) ? null : turma.Trim();
        CursoId = cursoId;
        TurmaId = turmaId;
        MarcarAtualizado();
    }
}
