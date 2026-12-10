namespace OrientAI.Domain.Enums;

public enum StatusPeriodo
{
    Aberto = 1,
    Encerrado = 2
}

public enum StatusProposta
{
    Rascunho = 1,
    Enviada = 2,
    EmAnalise = 3,
    Arquivada = 4
}

public enum StatusAlocacao
{
    Pendente = 1,
    Confirmada = 2,
    Cancelada = 3
}

public enum StatusConviteGrupo
{
    Pendente = 1,
    Aceito = 2,
    Recusado = 3,
    Removido = 4
}

public enum TipoNotificacao
{
    ConviteGrupo = 1,
    PropostaEnviada = 2,
    MatchGerado = 3,
    AlocacaoConfirmada = 4,
    AlocacaoCancelada = 5,
    PeriodoAberto = 6,
    PeriodoEncerrado = 7,
    Sistema = 8
}
