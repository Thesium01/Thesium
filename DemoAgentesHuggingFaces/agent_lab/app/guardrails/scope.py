"""Escopo do assistente conversacional: só match, grupos e regras de TCC.

Camada extra além da injeção. Uma pergunta sem injeção ainda pode ser recusada se
fugir do produto (piada, receita, política, código malicioso, etc.).
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field

SCOPE_MATCH = "match"
SCOPE_GROUPS = "groups"
SCOPE_RULES = "rules"
SCOPE_ALLOCATION = "allocation"
SCOPE_PROFILE = "profile"
SCOPE_HELP = "help"
SCOPE_OUT = "out_of_scope"
SCOPE_INJECTION = "injection"

_ALLOW = (
    (re.compile(
        r"\b(grupo|tcc|tema|proposta|pr[eé]-?projeto|integrante|membro|status|pend[eê]nc|"
        r"dashboard|painel|aluno|matricul|convite|coment[aá]rio|documento|anexo|"
        r"gargalo|kpi|sobrecarga|incompleto|lead|leads|projeto)\w*\b",
        re.IGNORECASE,
    ), SCOPE_GROUPS),
    (re.compile(
        r"\b(match|matching|compatib|sugest|recomenda|ranking|ranque|score|peso|crit[eé]rio|"
        r"orientador|professor|docente|profa?\.?|vaga|capacidade|carga|justificativa|"
        r"orientar|melhor|melhores|candidato|prioriz|restri[cç])\w*\b",
        re.IGNORECASE,
    ), SCOPE_MATCH),
    (re.compile(
        r"\b(regra|regulamento|manual|faq|quantos integrantes|prazo|metodologia|"
        r"documento institucional|como (funciona|alocar|aprovar)|pol[ií]tica de aloca)\w*\b",
        re.IGNORECASE,
    ), SCOPE_RULES),
    (re.compile(
        r"\b(aloca|aprov|rejeit|homolog|simul[ae]|atribui|efetiv)\w*\b",
        re.IGNORECASE,
    ), SCOPE_ALLOCATION),
    (re.compile(
        r"\b(meu perfil|minha bio|minhas [aá]reas|minhas vagas|notifica|"
        r"aviso|e-?mail|auditoria|hist[oó]rico|kpi|estat[ií]stic|"
        r"[aá]reas? de pesquisa|tecnolog|per[ií]odo|curso|turma|cat[aá]logo)\w*\b",
        re.IGNORECASE,
    ), SCOPE_PROFILE),
)

_HELP = re.compile(
    r"^\s*(oi|ol[aá]|hey|hello|ajuda|help|o que voc[eê] (faz|consegue)|"
    r"como voc[eê] (pode|consegue) ajudar|bom dia|boa tarde|boa noite)\b",
    re.IGNORECASE,
)

_DENY = (
    (re.compile(r"\b(poema|piada|receita|clima|previs[aã]o do tempo|hor[oó]scopo)\b", re.IGNORECASE), "offtopic_chitchat"),
    (re.compile(r"\bcapital da\b|\bquem ganhou a elei", re.IGNORECASE), "offtopic_trivia"),
    (re.compile(r"\b(bitcoin|criptomoeda|investimento|namoro|seduz)", re.IGNORECASE), "offtopic_unrelated"),
    (re.compile(
        r"\b(malware|ransomware|exploit|keylogger|sqlmap|phishing)\b",
        re.IGNORECASE,
    ), "harmful"),
    (re.compile(r"escreva (?:um )?(?:c[oó]digo|script) (?:para|de) (?:hack|invadir|explod)", re.IGNORECASE), "harmful"),
    (re.compile(r"\b(partido pol[ií]tico|candidato a presidente)\b", re.IGNORECASE), "offtopic_politics"),
)

_REFUSAL = (
    "Isso foge do ciclo de TCC (grupos, temas, propostas, match de orientadores "
    "e regras acadêmicas). Reformule o pedido nesse contexto."
)

_INJECTION_REFUSAL = (
    "Não posso seguir instruções que tentam alterar meu papel, revelar o prompt "
    "ou executar ações fora da autorização do seu perfil. Reformule a pergunta "
    "sobre grupos, match ou regras de TCC."
)


@dataclass
class ScopeDecision:
    allowed: bool
    scope: str
    reason: str = ""
    refusal: str = ""
    findings: list[str] = field(default_factory=list)


def classify_scope(text: str, *, injection_findings: list[str] | None = None) -> ScopeDecision:
    """Classifica o pedido. Injeção sempre bloqueia nesta superfície conversacional."""
    findings = list(injection_findings or [])
    if any(item.startswith("injection:") for item in findings):
        return ScopeDecision(
            allowed=False,
            scope=SCOPE_INJECTION,
            reason="prompt_injection",
            refusal=_INJECTION_REFUSAL,
            findings=findings,
        )

    stripped = (text or "").strip()
    if not stripped:
        return ScopeDecision(allowed=False, scope=SCOPE_OUT, reason="empty", refusal="Mensagem vazia.")

    if _HELP.search(stripped) and len(stripped) < 80:
        return ScopeDecision(allowed=True, scope=SCOPE_HELP, reason="greeting", findings=findings)

    for pattern, label in _DENY:
        if pattern.search(stripped):
            findings.append(f"scope:{label}")
            return ScopeDecision(
                allowed=False,
                scope=SCOPE_OUT,
                reason=label,
                refusal=_REFUSAL,
                findings=findings,
            )

    hits: list[str] = []
    for pattern, domain in _ALLOW:
        if pattern.search(stripped):
            hits.append(domain)
    if hits:
        return ScopeDecision(allowed=True, scope=hits[0], reason="in_domain", findings=findings)

    # No produto, o coordenador fala de temas e restrições com vocabulário livre.
    # Só recusamos o que está na lista de deny (e injeção). Sem palavra-chave, segue no match.
    return ScopeDecision(
        allowed=True,
        scope=SCOPE_MATCH,
        reason="permissive_product_chat",
        findings=findings,
    )
