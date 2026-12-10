"""Tools de uma chamada para o modelo da coordenação: aluno→tema, ranking em lote e prévia.

Não gravam alocação, exceto `confirm_staged_batch`, e só depois de confirmação explícita.
"""

from __future__ import annotations

import re
from typing import Any

from pydantic import BaseModel, Field

from ..chat.session import PendingConfirm, PendingPair, RankPick
from ..chat.turn_state import current_session
from ..models.common import Actor, Role
from .registry import EmptyInput, ToolContext, ToolSpec

COORD_ROLES = frozenset({Role.COORDINATOR, Role.ADMIN, Role.SYSTEM})


class PreviewInput(BaseModel):
    modo: str = Field(
        default="ranking",
        description="ranking = primeiro professor de cada grupo; simulacao = plano global. Não grava.",
    )


class ReviseInput(BaseModel):
    tema: str = Field(description="Trecho do tema ou do título, por exemplo LGPD.")
    posicao: int = Field(default=2, ge=1, le=5, description="Posição no ranking desse tema. 2 = segundo.")


def build_tools(ctx: ToolContext) -> list[ToolSpec]:
    ds = ctx.datasource

    def _registry():
        from . import matching

        registry = matching._REGISTRY_REF.get("registry")
        if registry is None:
            raise RuntimeError("Registry não vinculado")
        return registry

    def _backend_picks(group_id: str) -> list[RankPick]:
        try:
            raw = ds.get_backend_suggestions(group_id) or []
        except Exception:  # noqa: BLE001
            return []
        picks: list[RankPick] = []
        for index, item in enumerate(raw, start=1):
            name = str(item.get("professorNome") or item.get("professor") or "")
            professor_id = str(item.get("professorId") or item.get("professor_id") or "")
            suggestion_id = str(item.get("id") or item.get("sugestaoId") or "") or None
            if not name and not professor_id:
                continue
            score = item.get("score")
            picks.append(
                RankPick(
                    rank=int(item.get("ranking") or item.get("rank") or index),
                    professor_id=professor_id or name,
                    professor_name=name or professor_id,
                    score=float(score) if isinstance(score, (int, float)) else None,
                    suggestion_id=suggestion_id,
                )
            )
        picks.sort(key=lambda pick: (-(pick.score or 0), pick.rank))
        for index, pick in enumerate(picks, start=1):
            pick.rank = index
        return picks

    def _rank(actor: Actor, group_id: str) -> list[RankPick]:
        from ..skills.professor_recommendation import (
            ProfessorRecommendationSkill,
            RecommendationInput,
        )

        skill = ProfessorRecommendationSkill(ctx, _registry())
        outcome = skill.run(
            actor, RecommendationInput(group_id=group_id, top_n=3, explain=False)
        )
        if not outcome.ok or outcome.output is None:
            return _backend_picks(group_id)
        picks: list[RankPick] = []
        for index, rec in enumerate(outcome.output.result.recommendations[:3], start=1):
            picks.append(
                RankPick(
                    rank=int(rec.rank or index),
                    professor_id=rec.professor_id,
                    professor_name=rec.professor_name or rec.professor_id,
                    score=float(rec.score) if rec.score is not None else None,
                )
            )
        return picks or _backend_picks(group_id)

    def _names() -> tuple[dict[str, Any], dict[str, Any]]:
        groups = {group.group_id: group for group in ds.list_groups()}
        professors = {professor.professor_id: professor for professor in ds.list_professors()}
        return groups, professors

    def refresh_group_rankings(actor: Actor, payload: EmptyInput) -> dict:
        """Calcula o ranking gravado dos grupos sem orientador e devolve o primeiro de cada tema."""
        themes = []
        for group in ds.list_unassigned_groups():
            picks = _backend_picks(group.group_id)
            if not picks and hasattr(ds, "generate_backend_suggestions"):
                try:
                    ds.generate_backend_suggestions(group.group_id, 5)
                except Exception:  # noqa: BLE001
                    picks = _rank(actor, group.group_id)
                else:
                    picks = _backend_picks(group.group_id) or _rank(actor, group.group_id)
            elif not picks:
                picks = _rank(actor, group.group_id)
            top = picks[0] if picks else None
            themes.append(
                {
                    "titulo": group.title,
                    "tema": group.theme,
                    "primeiro": None
                    if top is None
                    else {"professor": top.professor_name, "valor": top.score},
                    "opcoes": [
                        {"posicao": pick.rank, "professor": pick.professor_name, "valor": pick.score}
                        for pick in picks[:4]
                    ],
                }
            )
        return {"gravado": False, "temas": themes}

    def rank_unmatched_groups(actor: Actor, payload: EmptyInput) -> dict:
        rows = []
        for group in ds.list_unassigned_groups():
            row = {
                "group_id": group.group_id,
                "title": group.title,
                "theme": group.theme,
                "is_complete": group.is_complete,
                "leads": [],
            }
            if group.is_complete:
                row["leads"] = [
                    {
                        "rank": pick.rank,
                        "professor_name": pick.professor_name,
                        "score": pick.score,
                    }
                    for pick in _rank(actor, group.group_id)
                ]
            rows.append(row)
        return {"persisted": False, "groups": rows}

    def preview_assignment_batch(actor: Actor, payload: PreviewInput) -> dict:
        groups, professors = _names()
        waiting = [group for group in ds.list_groups() if not group.has_advisor]
        pairs: list[PendingPair] = []
        skipped: list[dict[str, str]] = []
        mode = (payload.modo or "ranking").lower()
        if mode.startswith("simul"):
            response = _registry().invoke(actor, "simulate_matching")
            data = response.data if getattr(response, "ok", False) else {}
            assigned_ids = set()
            for item in (data or {}).get("assignments") or []:
                group = groups.get(item["group_id"])
                professor = professors.get(item["professor_id"])
                if group is None:
                    continue
                assigned_ids.add(group.group_id)
                alternatives = _rank(actor, group.group_id)
                name = professor.name if professor is not None else item["professor_id"]
                pairs.append(
                    PendingPair(
                        group_id=group.group_id,
                        group_title=group.title,
                        theme=group.theme or group.title,
                        professor_id=item["professor_id"],
                        professor_name=name,
                        suggestion_id=next(
                            (
                                alt.suggestion_id
                                for alt in alternatives
                                if alt.professor_id == item["professor_id"]
                            ),
                            None,
                        ),
                        alternatives=alternatives,
                    )
                )
            for group in waiting:
                if group.group_id not in assigned_ids:
                    skipped.append({"title": group.title, "theme": group.theme or ""})
        else:
            for group in waiting:
                alternatives = _rank(actor, group.group_id)
                if not alternatives:
                    skipped.append({"title": group.title, "theme": group.theme or ""})
                    continue
                top = alternatives[0]
                pairs.append(
                    PendingPair(
                        group_id=group.group_id,
                        group_title=group.title,
                        theme=group.theme or group.title,
                        professor_id=top.professor_id,
                        professor_name=top.professor_name,
                        suggestion_id=top.suggestion_id,
                        alternatives=alternatives,
                    )
                )
        session = current_session.get()
        if session is not None and pairs:
            session.pending = PendingConfirm(intent="BATCH_ASSIGN", pairs=pairs)
        return {
            "persisted": False,
            "awaiting_confirmation": bool(pairs),
            "pairs": [
                {
                    "theme": pair.theme,
                    "title": pair.group_title,
                    "professor_name": pair.professor_name,
                }
                for pair in pairs
            ],
            "skipped": skipped,
        }

    def revise_staged_pair(actor: Actor, payload: ReviseInput) -> dict:
        session = current_session.get()
        pending = getattr(session, "pending", None) if session is not None else None
        pairs = list(getattr(pending, "pairs", None) or [])
        if not pairs:
            return {"ok": False, "message": "Não há seleção pendente para trocar."}
        folded_hint = re.sub(r"[^a-z0-9]+", " ", (payload.tema or "").lower()).strip()
        tokens = [token for token in folded_hint.split() if len(token) >= 4]
        chosen = None
        best = 0
        for pair in pairs:
            blob = re.sub(r"[^a-z0-9]+", " ", f"{pair.theme} {pair.group_title}".lower())
            if folded_hint and folded_hint in blob:
                chosen = pair
                break
            score = sum(1 for token in tokens if token in blob)
            if score > best:
                best = score
                chosen = pair
        if best == 0 and chosen is not None and folded_hint not in re.sub(
            r"[^a-z0-9]+", " ", f"{chosen.theme} {chosen.group_title}".lower()
        ):
            chosen = None
        if chosen is None:
            return {"ok": False, "message": "Não achei esse tema na seleção.", "pairs": _public_pairs(pairs)}
        alternatives = list(chosen.alternatives) or _rank(actor, chosen.group_id)
        chosen.alternatives = alternatives
        if payload.posicao > len(alternatives):
            return {
                "ok": False,
                "message": f"O ranking desse tema só tem {len(alternatives)} professor(es).",
                "pairs": _public_pairs(pairs),
            }
        pick = alternatives[payload.posicao - 1]
        chosen.professor_id = pick.professor_id
        chosen.professor_name = pick.professor_name
        chosen.suggestion_id = pick.suggestion_id
        return {"ok": True, "persisted": False, "changed_theme": chosen.theme, "pairs": _public_pairs(pairs)}

    def cancel_staged_batch(actor: Actor, payload: EmptyInput) -> dict:
        session = current_session.get()
        count = 0
        if session is not None and getattr(session, "pending", None) is not None:
            count = len(getattr(session.pending, "pairs", None) or []) or 1
            session.pending = None
        return {"cancelled": True, "persisted": False, "count": count}

    def confirm_staged_batch(actor: Actor, payload: EmptyInput) -> dict:
        session = current_session.get()
        pending = getattr(session, "pending", None) if session is not None else None
        pairs = list(getattr(pending, "pairs", None) or [])
        if not pairs:
            return {"ok": False, "message": "Não há seleção pendente."}
        results = []
        for pair in pairs:
            if pair.suggestion_id and hasattr(ds, "approve_backend_suggestion"):
                try:
                    ds.approve_backend_suggestion(
                        pair.suggestion_id,
                        "Aprovado depois da confirmação explícita da coordenação.",
                    )
                    results.append(
                        {"theme": pair.theme, "professor_name": pair.professor_name, "ok": True, "error": None}
                    )
                    continue
                except Exception as exc:  # noqa: BLE001
                    results.append(
                        {
                            "theme": pair.theme,
                            "professor_name": pair.professor_name,
                            "ok": False,
                            "error": str(exc),
                        }
                    )
                    continue
            response = _registry().invoke(
                actor,
                "approve_assignment",
                group_id=pair.group_id,
                professor_id=pair.professor_id,
                note="Aprovado depois da confirmação explícita da coordenação.",
            )
            error = None
            if not response.ok and response.error is not None:
                error = response.error.message
            results.append(
                {
                    "theme": pair.theme,
                    "professor_name": pair.professor_name,
                    "ok": bool(response.ok),
                    "error": error,
                }
            )
        if session is not None:
            session.pending = None
        approved = sum(1 for item in results if item["ok"])
        return {"persisted": True, "approved": approved, "total": len(results), "results": results}

    return [
        ToolSpec(
            name="refresh_group_rankings",
            description=(
                "Calcula ou lê o ranking dos grupos sem orientador e devolve o professor "
                "de maior valor de cada tema. Use quando pedirem para gerar o match."
            ),
            handler=refresh_group_rankings,
            input_model=EmptyInput,
            action="execute_matching",
            allowed_roles=COORD_ROLES,
            idempotent=False,
            timeout_s=120.0,
        ),
        ToolSpec(
            name="rank_unmatched_groups",
            description=(
                "Ranqueia cada grupo sem orientador e sem matching gravado. "
                "Devolve tema e professores. Não aloca."
            ),
            handler=rank_unmatched_groups,
            input_model=EmptyInput,
            action="execute_matching",
            allowed_roles=COORD_ROLES,
        ),
        ToolSpec(
            name="preview_assignment_batch",
            description=(
                "Monta a prévia tema → professor para vários grupos. "
                "modo=ranking ou modo=simulacao. Não grava. Espere confirmo, recuso ou uma troca."
            ),
            handler=preview_assignment_batch,
            input_model=PreviewInput,
            action="simulate_allocation",
            allowed_roles=COORD_ROLES,
        ),
        ToolSpec(
            name="revise_staged_pair",
            description="Troca o professor de um tema da prévia pendente, pela posição do ranking.",
            handler=revise_staged_pair,
            input_model=ReviseInput,
            action="simulate_allocation",
            allowed_roles=COORD_ROLES,
        ),
        ToolSpec(
            name="cancel_staged_batch",
            description="Descarta a prévia pendente. Nada é gravado. Use quando a pessoa recusar.",
            handler=cancel_staged_batch,
            input_model=EmptyInput,
            action="reject_assignment",
            allowed_roles=COORD_ROLES,
            idempotent=False,
        ),
        ToolSpec(
            name="confirm_staged_batch",
            description="Grava a prévia pendente. Só chame se a pessoa disse confirmo neste turno.",
            handler=confirm_staged_batch,
            input_model=EmptyInput,
            action="approve_assignment",
            allowed_roles=COORD_ROLES,
            idempotent=False,
        ),
    ]


def _public_pairs(pairs: list[PendingPair]) -> list[dict[str, str]]:
    return [
        {"theme": pair.theme, "title": pair.group_title, "professor_name": pair.professor_name}
        for pair in pairs
    ]
