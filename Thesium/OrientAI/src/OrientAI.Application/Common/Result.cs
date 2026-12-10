namespace OrientAI.Application.Common;

public class Result
{
    public bool Sucesso { get; init; }
    public string? Erro { get; init; }
    public IReadOnlyList<string> Erros { get; init; } = Array.Empty<string>();

    public static Result Ok() => new() { Sucesso = true };
    public static Result Fail(string erro) => new() { Sucesso = false, Erro = erro, Erros = new[] { erro } };
    public static Result Fail(IEnumerable<string> erros)
    {
        var list = erros.ToList();
        return new() { Sucesso = false, Erro = list.FirstOrDefault(), Erros = list };
    }
}

public class Result<T> : Result
{
    public T? Dados { get; init; }

    public static Result<T> Ok(T dados) => new() { Sucesso = true, Dados = dados };
    public new static Result<T> Fail(string erro) => new() { Sucesso = false, Erro = erro, Erros = new[] { erro } };
    public new static Result<T> Fail(IEnumerable<string> erros)
    {
        var list = erros.ToList();
        return new() { Sucesso = false, Erro = list.FirstOrDefault(), Erros = list };
    }
}
