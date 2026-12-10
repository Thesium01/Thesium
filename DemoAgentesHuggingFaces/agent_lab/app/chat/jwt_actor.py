"""Valida o JWT do OrientAI (.NET HS256) e monta o Actor. Sem PyJWT."""

from __future__ import annotations

import base64
import hashlib
import hmac
import json
import os
import time
import urllib.error
import urllib.request
from typing import Any

from ..models.common import Actor, Role


class JwtError(ValueError):
    pass


def _b64url_decode(raw: str) -> bytes:
    padding = "=" * (-len(raw) % 4)
    return base64.urlsafe_b64decode(raw + padding)


def verify_orientai_jwt(token: str) -> dict[str, Any]:
    key = os.getenv("ORIENTAI_JWT_KEY") or os.getenv("Jwt__Key") or ""
    if not key:
        raise JwtError("ORIENTAI_JWT_KEY ausente")
    parts = token.split(".")
    if len(parts) != 3:
        raise JwtError("JWT malformado")
    signing = f"{parts[0]}.{parts[1]}".encode("ascii")
    expected = hmac.new(key.encode("utf-8"), signing, hashlib.sha256).digest()
    given = _b64url_decode(parts[2])
    if not hmac.compare_digest(expected, given):
        raise JwtError("assinatura inválida")
    payload = json.loads(_b64url_decode(parts[1]))
    now = int(time.time())
    if int(payload.get("exp") or 0) < now:
        raise JwtError("token expirado")
    issuer = os.getenv("ORIENTAI_JWT_ISSUER", "OrientAI")
    audience = os.getenv("ORIENTAI_JWT_AUDIENCE", "OrientAI.Client")
    if payload.get("iss") and payload["iss"] != issuer:
        raise JwtError("issuer inválido")
    aud = payload.get("aud")
    if aud and aud != audience and audience not in (aud if isinstance(aud, list) else [aud]):
        raise JwtError("audience inválida")
    return payload


def actor_from_claims(payload: dict[str, Any]) -> Actor:
    role_raw = (
        payload.get("perfil")
        or payload.get("http://schemas.microsoft.com/ws/2008/06/identity/claims/role")
        or payload.get("role")
        or "Aluno"
    )
    user_id = str(
        payload.get("http://schemas.xmlsoap.org/ws/2005/05/identity/claims/nameidentifier")
        or payload.get("sub")
        or payload.get("usuarioId")
        or ""
    )
    name = str(
        payload.get("http://schemas.xmlsoap.org/ws/2005/05/identity/claims/name")
        or payload.get("unique_name")
        or payload.get("name")
        or ""
    )
    return Actor(user_id=user_id, role=Role.from_orientai(str(role_raw)), name=name or None)


def enrich_actor(actor: Actor, *, api_base: str, token: str, timeout: float = 12) -> Actor:
    """Completa aluno/professor/grupos via REST do OrientAI (pendência nº 12 do login)."""
    headers = {"Authorization": f"Bearer {token}", "Accept": "application/json"}
    extra: dict[str, Any] = {}
    if actor.role is Role.STUDENT:
        me = _get_json(f"{api_base}/alunos/me", headers, timeout)
        if isinstance(me, dict) and me.get("id"):
            extra["student_id"] = str(me["id"])
            extra["course_id"] = me.get("curso") or actor.course_id
            extra["name"] = me.get("nome") or actor.name
        extra["group_ids"] = _student_groups(api_base, headers, str(me.get("id") if me else ""), timeout)
    elif actor.role is Role.PROFESSOR:
        me = _get_json(f"{api_base}/professores/me", headers, timeout)
        if isinstance(me, dict) and me.get("id"):
            extra["professor_id"] = str(me["id"])
            extra["name"] = me.get("nome") or extra.get("name") or actor.name
    if extra:
        return actor.model_copy(update={k: v for k, v in extra.items() if v})
    return actor


def _student_groups(api_base: str, headers: dict[str, str], aluno_id: str, timeout: float) -> tuple[str, ...]:
    grupos = _get_json(f"{api_base}/grupos", headers, timeout) or []
    found: list[str] = []
    if not isinstance(grupos, list):
        return ()
    for group in grupos:
        gid = str(group.get("id") or "")
        if not gid:
            continue
        members = _get_json(f"{api_base}/grupos/{gid}/membros", headers, timeout) or []
        if not isinstance(members, list):
            continue
        for member in members:
            if str(member.get("alunoId") or "") == aluno_id or str(member.get("usuarioId") or "") == aluno_id:
                found.append(gid)
                break
    return tuple(found)


def _get_json(url: str, headers: dict[str, str], timeout: float) -> Any:
    req = urllib.request.Request(url, headers=headers, method="GET")
    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            raw = resp.read().decode("utf-8")
            return json.loads(raw) if raw.strip() else None
    except (urllib.error.URLError, urllib.error.HTTPError, json.JSONDecodeError, TimeoutError):
        return None
