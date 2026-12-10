"""Authorization guardrails (RBAC). Espec. §26 — autorização ANTES da execução da tool.

A matriz conceitual do §26 é codificada aqui. Regras de escopo de dados (um aluno só vê o
próprio grupo; um professor só vê o próprio perfil e seus candidatos) também.
"""

from __future__ import annotations

from dataclasses import dataclass

from ..models.common import Actor, Role


class AuthorizationError(PermissionError):
    def __init__(self, message: str, *, rule: str = "rbac") -> None:
        self.rule = rule
        super().__init__(message)


# Matriz do §26. `ALL` = qualquer papel autenticado.
ALL_ROLES = frozenset({Role.STUDENT, Role.PROFESSOR, Role.COORDINATOR, Role.ADMIN, Role.SYSTEM})
PRIVILEGED = frozenset({Role.COORDINATOR, Role.ADMIN, Role.SYSTEM})

ACTION_MATRIX: dict[str, frozenset[Role]] = {
    "view_own_profile": ALL_ROLES,
    "view_third_party_profile": frozenset({Role.PROFESSOR, Role.COORDINATOR, Role.ADMIN, Role.SYSTEM}),
    "view_own_matching": ALL_ROLES,
    "view_all_matching": PRIVILEGED,
    "request_matching": ALL_ROLES,
    "execute_matching": PRIVILEGED,
    "approve_assignment": PRIVILEGED,
    "reject_assignment": PRIVILEGED,
    "simulate_allocation": PRIVILEGED,
    "change_rules": frozenset({Role.ADMIN, Role.SYSTEM}),
    "view_audit": PRIVILEGED,
    "view_own_audit": frozenset({Role.PROFESSOR, Role.COORDINATOR, Role.ADMIN, Role.SYSTEM}),
    "update_own_profile": ALL_ROLES,
    "update_professor_preferences": frozenset({Role.PROFESSOR, Role.ADMIN, Role.SYSTEM}),
    "update_student_profile": frozenset({Role.STUDENT, Role.ADMIN, Role.SYSTEM}),
    "view_coordination_knowledge": PRIVILEGED,
    "view_dashboard": PRIVILEGED,
}


@dataclass(frozen=True)
class AuthorizationDecision:
    allowed: bool
    rule: str
    reason: str = ""

    def raise_if_denied(self) -> None:
        if not self.allowed:
            raise AuthorizationError(self.reason or "Ação não autorizada", rule=self.rule)


def can(actor: Actor, action: str) -> AuthorizationDecision:
    roles = ACTION_MATRIX.get(action)
    if roles is None:
        return AuthorizationDecision(False, "unknown_action", f"Ação '{action}' não mapeada no RBAC")
    if actor.role not in roles:
        return AuthorizationDecision(
            False,
            f"rbac:{action}",
            f"Papel {actor.role.value} não pode executar '{action}'",
        )
    return AuthorizationDecision(True, f"rbac:{action}")


def require(actor: Actor, action: str) -> None:
    can(actor, action).raise_if_denied()


def assert_group_scope(actor: Actor, group_id: str) -> None:
    """Escopo de dados: aluno só acessa grupo do qual é membro (§26)."""
    if actor.role in PRIVILEGED:
        return
    if actor.role is Role.STUDENT:
        if group_id not in actor.group_ids:
            raise AuthorizationError(
                f"Aluno {actor.user_id} não pertence ao grupo {group_id}",
                rule="scope:group_membership",
            )
        return
    if actor.role is Role.PROFESSOR:
        # Professor vê grupos candidatos e os que orienta; a checagem fina de "é candidato"
        # depende do matching e é feita na business rule, não aqui.
        return


def assert_professor_scope(actor: Actor, professor_id: str) -> None:
    """Professor não acessa dados de outros professores além do permitido (§4.2)."""
    if actor.role in PRIVILEGED:
        return
    if actor.role is Role.PROFESSOR and actor.professor_id != professor_id:
        raise AuthorizationError(
            "Professor só pode consultar o próprio perfil detalhado",
            rule="scope:professor_self",
        )
    if actor.role is Role.STUDENT:
        # Aluno vê o perfil público do professor (é o que /professores/{id} devolve),
        # mas não disponibilidade interna nem carga.
        return


def assert_student_scope(actor: Actor, student_id: str) -> None:
    if actor.role in PRIVILEGED:
        return
    if actor.role is Role.STUDENT and actor.student_id != student_id:
        raise AuthorizationError(
            "Aluno só pode consultar o próprio perfil", rule="scope:student_self"
        )


def filter_visible_fields(actor: Actor, payload: dict, sensitive: set[str]) -> dict:
    """Remove campos sensíveis para papéis não privilegiados (§4.2: dados não autorizados)."""
    if actor.role in PRIVILEGED:
        return payload
    return {k: v for k, v in payload.items() if k not in sensitive}
