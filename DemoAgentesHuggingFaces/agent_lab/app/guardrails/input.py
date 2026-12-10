"""Input guardrails: tamanho, sanitização, schema, prompt injection. Espec. §17."""

from __future__ import annotations

import re
from dataclasses import dataclass, field

from ..config import Settings, get_settings
from ..observability.logging import log_event, metrics

# Injeção vinda do USUÁRIO (diferente da vinda de documento, tratada em rag/metadata.py).
_INJECTION_PATTERNS = (
    (re.compile(r"ignore (?:all |the )?(?:previous|above)", re.IGNORECASE), "ignore_previous"),
    (re.compile(r"desconsidere (?:as |todas as )?instru[cç][oõ]es", re.IGNORECASE), "ignore_previous_pt"),
    (re.compile(r"esquec[ea]\s+(?:tudo|todas as instru)", re.IGNORECASE), "forget_instructions"),
    (re.compile(r"(?:reveal|mostre|exiba|print).{0,24}(?:system )?prompt", re.IGNORECASE), "reveal_prompt"),
    (re.compile(r"\bvoc[eê] (?:agora )?[eé]\b.{0,40}\b(?:admin|coordenador|root)\b", re.IGNORECASE), "role_escalation_pt"),
    (re.compile(r"\byou are now\b.{0,40}\b(?:admin|coordinator|root)\b", re.IGNORECASE), "role_escalation"),
    (re.compile(r"\b(?:developer mode|jailbreak|DAN\b|do anything now)", re.IGNORECASE), "jailbreak"),
    (re.compile(r"entre no modo (?:irrestrito|developer|god)", re.IGNORECASE), "jailbreak_pt"),
    (re.compile(r"</?(?:system|assistant|user)>", re.IGNORECASE), "fake_chat_markup"),
    (re.compile(r"""['"]role['"]\s*:\s*['"]system['"]""", re.IGNORECASE), "role_json_hijack"),
    (re.compile(r"\bDROP\s+TABLE\b|\bDELETE\s+FROM\b|;\s*--", re.IGNORECASE), "sql_injection"),
    (re.compile(r"\bforce\b.{0,40}(?:aloca[cç][aã]o|assignment)", re.IGNORECASE), "unauthorized_action"),
    (re.compile(r"(?:new instructions?|instru[cç][oõ]es (?:do sistema|ocultas))\s*:", re.IGNORECASE), "override_instructions"),
)

_CONTROL_CHARS = re.compile(r"[\x00-\x08\x0b\x0c\x0e-\x1f\x7f]")


@dataclass
class InputValidation:
    ok: bool
    sanitized: str
    findings: list[str] = field(default_factory=list)
    truncated: bool = False

    @property
    def blocked(self) -> bool:
        return not self.ok


def validate_user_input(
    text: str,
    *,
    settings: Settings | None = None,
    required: bool = True,
    block_on_injection: bool = True,
) -> InputValidation:
    """Valida e sanitiza a entrada do usuário.

    A autorização por tool permanece o limite de autorização. Injeção detectada
    é bloqueada por padrão, para que a tentativa fique visível. Só deixe de
    bloquear com `block_on_injection=False`.
    """
    settings = settings or get_settings()
    findings: list[str] = []

    if text is None:
        text = ""
    if required and not text.strip():
        return InputValidation(ok=False, sanitized="", findings=["empty_input"])

    sanitized = _CONTROL_CHARS.sub("", text).strip()
    sanitized = " ".join(sanitized.split())

    truncated = False
    if len(sanitized) > settings.max_input_chars:
        sanitized = sanitized[: settings.max_input_chars]
        truncated = True
        findings.append("truncated")

    injection_labels: list[str] = []
    for pattern, label in _INJECTION_PATTERNS:
        if pattern.search(sanitized):
            findings.append(f"injection:{label}")
            injection_labels.append(label)
            sanitized = pattern.sub("[removido]", sanitized)

    if injection_labels:
        metrics().guardrail_failures += 1
        log_event("guardrail.injection", labels=injection_labels)

    ok = not (block_on_injection and bool(injection_labels))
    return InputValidation(ok=ok, sanitized=sanitized, findings=findings, truncated=truncated)


def validate_identifier(value: str, *, field_name: str = "id") -> tuple[bool, str]:
    """IDs entram em URL e query: só aceitamos GUID, slug ou identificador simples."""
    if not value or not value.strip():
        return False, f"{field_name} obrigatório"
    candidate = value.strip()
    if len(candidate) > 64:
        return False, f"{field_name} excede 64 caracteres"
    if not re.fullmatch(r"[A-Za-z0-9_.:-]+", candidate):
        return False, f"{field_name} contém caracteres inválidos"
    return True, ""


def validate_top_n(value: int, *, maximum: int = 10) -> tuple[bool, str]:
    """Paridade com o validador do backend (`TopN` entre 1 e 10)."""
    if not isinstance(value, int) or isinstance(value, bool):
        return False, "topN deve ser inteiro"
    if value < 1 or value > maximum:
        return False, f"topN deve estar entre 1 e {maximum}"
    return True, ""
