using OrientAI.Domain.Common;

namespace OrientAI.Domain.Entities;

public class Curso : EntityBase
{
    public string Nome { get; private set; } = string.Empty;
    public string? Codigo { get; private set; }
    public string? Descricao { get; private set; }
    public bool Ativo { get; private set; } = true;
    public ICollection<Turma> Turmas { get; private set; } = new List<Turma>();
    public ICollection<Aluno> Alunos { get; private set; } = new List<Aluno>();

    private Curso() { }

    public static Curso Criar(string nome, string? codigo = null, string? descricao = null)
        => new() { Nome = nome.Trim(), Codigo = codigo?.Trim(), Descricao = descricao?.Trim() };

    public void Atualizar(string nome, string? codigo, string? descricao)
    {
        Nome = nome.Trim();
        Codigo = codigo?.Trim();
        Descricao = descricao?.Trim();
        MarcarAtualizado();
    }

    public void Ativar() { Ativo = true; MarcarAtualizado(); }
    public void Desativar() { Ativo = false; MarcarAtualizado(); }
}

public class Turma : EntityBase
{
    public Guid CursoId { get; private set; }
    public string Nome { get; private set; } = string.Empty;
    public string? AnoSemestre { get; private set; }
    public bool Ativo { get; private set; } = true;
    public Curso Curso { get; private set; } = null!;
    public ICollection<Aluno> Alunos { get; private set; } = new List<Aluno>();

    private Turma() { }

    public static Turma Criar(Guid cursoId, string nome, string? anoSemestre = null)
        => new() { CursoId = cursoId, Nome = nome.Trim(), AnoSemestre = anoSemestre?.Trim() };

    public void Atualizar(string nome, string? anoSemestre)
    {
        Nome = nome.Trim();
        AnoSemestre = anoSemestre?.Trim();
        MarcarAtualizado();
    }

    public void Ativar() { Ativo = true; MarcarAtualizado(); }
    public void Desativar() { Ativo = false; MarcarAtualizado(); }
}

public class LinhaPesquisa : EntityBase
{
    public string Nome { get; private set; } = string.Empty;
    public string? Descricao { get; private set; }
    public Guid? AreaPesquisaId { get; private set; }
    public bool Ativo { get; private set; } = true;
    public AreaPesquisa? AreaPesquisa { get; private set; }

    private LinhaPesquisa() { }

    public static LinhaPesquisa Criar(string nome, string? descricao = null, Guid? areaPesquisaId = null)
        => new() { Nome = nome.Trim(), Descricao = descricao?.Trim(), AreaPesquisaId = areaPesquisaId };

    public void Atualizar(string nome, string? descricao, Guid? areaPesquisaId)
    {
        Nome = nome.Trim();
        Descricao = descricao?.Trim();
        AreaPesquisaId = areaPesquisaId;
        MarcarAtualizado();
    }

    public void Ativar() { Ativo = true; MarcarAtualizado(); }
    public void Desativar() { Ativo = false; MarcarAtualizado(); }
}

public class UsuarioToken : EntityBase
{
    public Guid UsuarioId { get; private set; }
    public string Token { get; private set; } = string.Empty;
    public string Tipo { get; private set; } = string.Empty; // ResetSenha | PrimeiroAcesso
    public DateTime ExpiraEm { get; private set; }
    public DateTime? UsadoEm { get; private set; }
    public Usuario Usuario { get; private set; } = null!;

    private UsuarioToken() { }

    public static UsuarioToken Criar(Guid usuarioId, string tipo, TimeSpan validade)
        => new()
        {
            UsuarioId = usuarioId,
            Tipo = tipo,
            Token = Guid.NewGuid().ToString("N") + Guid.NewGuid().ToString("N"),
            ExpiraEm = DateTime.UtcNow.Add(validade)
        };

    public bool EstaValido() => UsadoEm is null && ExpiraEm > DateTime.UtcNow;

    public void MarcarUsado()
    {
        UsadoEm = DateTime.UtcNow;
        MarcarAtualizado();
    }
}

public class AuditoriaLog : EntityBase
{
    public Guid? UsuarioId { get; private set; }
    public string Acao { get; private set; } = string.Empty;
    public string Entidade { get; private set; } = string.Empty;
    public string? EntidadeId { get; private set; }
    public string? Detalhes { get; private set; }
    public string? Ip { get; private set; }

    private AuditoriaLog() { }

    public static AuditoriaLog Criar(Guid? usuarioId, string acao, string entidade, string? entidadeId, string? detalhes, string? ip)
        => new()
        {
            UsuarioId = usuarioId,
            Acao = acao,
            Entidade = entidade,
            EntidadeId = entidadeId,
            Detalhes = detalhes,
            Ip = ip
        };
}

public class ConfiguracaoSistema : EntityBase
{
    public string Chave { get; private set; } = string.Empty;
    public string ValorJson { get; private set; } = "{}";
    public string? Descricao { get; private set; }

    private ConfiguracaoSistema() { }

    public static ConfiguracaoSistema Criar(string chave, string valorJson, string? descricao = null)
        => new() { Chave = chave.Trim(), ValorJson = valorJson, Descricao = descricao };

    public void AtualizarValor(string valorJson)
    {
        ValorJson = valorJson;
        MarcarAtualizado();
    }
}

public class DocumentoProposta : EntityBase
{
    public Guid PropostaId { get; private set; }
    public string NomeArquivo { get; private set; } = string.Empty;
    public string Caminho { get; private set; } = string.Empty;
    public string ContentType { get; private set; } = string.Empty;
    public long TamanhoBytes { get; private set; }
    public Guid EnviadoPorUsuarioId { get; private set; }
    public Proposta Proposta { get; private set; } = null!;

    private DocumentoProposta() { }

    public static DocumentoProposta Criar(Guid propostaId, string nome, string caminho, string contentType, long tamanho, Guid usuarioId)
        => new()
        {
            PropostaId = propostaId,
            NomeArquivo = nome,
            Caminho = caminho,
            ContentType = contentType,
            TamanhoBytes = tamanho,
            EnviadoPorUsuarioId = usuarioId
        };
}

public class ComentarioProposta : EntityBase
{
    public Guid PropostaId { get; private set; }
    public Guid AutorUsuarioId { get; private set; }
    public string Texto { get; private set; } = string.Empty;
    public Proposta Proposta { get; private set; } = null!;
    public Usuario Autor { get; private set; } = null!;

    private ComentarioProposta() { }

    public static ComentarioProposta Criar(Guid propostaId, Guid autorUsuarioId, string texto)
        => new() { PropostaId = propostaId, AutorUsuarioId = autorUsuarioId, Texto = texto.Trim() };
}

public class EmailOutbox : EntityBase
{
    public string Destinatario { get; private set; } = string.Empty;
    public string Assunto { get; private set; } = string.Empty;
    public string Corpo { get; private set; } = string.Empty;
    public string Status { get; private set; } = "Pendente";
    public string? Erro { get; private set; }
    public DateTime? EnviadoEm { get; private set; }

    private EmailOutbox() { }

    public static EmailOutbox Criar(string destinatario, string assunto, string corpo)
        => new() { Destinatario = destinatario, Assunto = assunto, Corpo = corpo };

    public void MarcarEnviado()
    {
        Status = "Enviado";
        EnviadoEm = DateTime.UtcNow;
        MarcarAtualizado();
    }

    public void MarcarFalha(string erro)
    {
        Status = "Falha";
        Erro = erro;
        MarcarAtualizado();
    }
}
