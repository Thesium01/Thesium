"""Sonda os cenários do coordenador e imprime JSON (intenção, tools, resposta)."""

from __future__ import annotations

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from app.chat.contract import ChatTurnRequest
from app.chat.service import ChatService
from app.models.common import Actor, Role
from app.runtime import Runtime

COORD = Actor(user_id="U001", role=Role.COORDINATOR, name="Coordenação", course_id="SIS")


def turn(svc: ChatService, session: str, message: str) -> dict:
    out = svc.turn(COORD, ChatTurnRequest(message=message, sessionId=session, mode="llm"))
    return {
        "message": message,
        "blocked": out.blocked,
        "scope": out.scope,
        "intent": out.intent,
        "engine": out.engine,
        "degraded": out.degraded,
        "degraded_reason": out.degraded_reason,
        "tools": list(out.used_tools or []),
        "answer": out.answer or "",
        "errors": list(out.errors or []),
        "pending": bool(out.ui and out.ui.pending_confirm),
        "actions": [
            {"kind": item.kind, "label": item.label, "prompt": item.prompt}
            for item in (out.ui.actions if out.ui else [])
        ],
    }


def main() -> None:
    runtime = Runtime.build()
    svc = ChatService(runtime)
    sessions: list[tuple[str, list[str]]] = [
        (
            "c1_tema_id",
            ["Qual é o tema do grupo G001?"],
        ),
        (
            "c1_tema_nome",
            ["Qual o tema da plataforma de previsão de demanda para pequenos varejistas?"],
        ),
        (
            "c1_ranking",
            ["Me mostra o ranking atual do grupo de LGPD"],
        ),
        (
            "c1_orientador",
            ["O grupo de acessibilidade já tem orientador? Quem é e qual o tema?"],
        ),
        (
            "c1_professor",
            ["Me traga áreas, vagas e orientações da Prof. Ana Ribeiro"],
        ),
        (
            "c1_vagas",
            ["Quais professores ainda têm vaga para orientar?"],
        ),
        (
            "c1_aluno_tema",
            ["Em qual tema a aluna Alice Moreira está incluída?"],
        ),
        (
            "c1_dois_alunos",
            ["Quais temas incluem Alice Moreira e Bernardo Tavares?"],
        ),
        (
            "c1_lista_alunos_tema",
            ["Liste os alunos e diga o tema de cada um"],
        ),
        (
            "c1_membros_lgpd",
            ["Quem são os integrantes do grupo de LGPD e qual é o tema?"],
        ),
        (
            "c2_sem_matching",
            ["Quais grupos ainda não têm matching gerado?"],
        ),
        (
            "c2_ranquear_todos",
            ["Ranqueie todos os grupos que estão sem nenhum matching gerado"],
        ),
        (
            "c2_simular",
            ["Simule a alocação de todos os grupos sem orientador"],
        ),
        (
            "c2_aprovar_lote",
            [
                "Aprove o primeiro professor de cada grupo que ainda não tem orientador",
            ],
        ),
        (
            "c3_lote",
            [
                "Selecione o melhor professor para cada grupo sem orientador e me mostre o tema com o professor antes de gravar",
                "recuso",
            ],
        ),
        (
            "c3_troca",
            [
                "Monte a seleção de um professor para cada tema sem orientador",
                "Troca o professor do tema de LGPD pelo segundo do ranking e mantém os outros",
                "confirmo",
            ],
        ),
        (
            "c4_elisa",
            ["Me fale da aluna Elisa Prado e em qual tema ela está"],
        ),
        (
            "c4_varios",
            ["Quero informações sobre Camila Duarte e Diego Nunes e os temas em que estão"],
        ),
        (
            "c4_inexistente",
            ["Em qual tema está o aluno João Inexistente?"],
        ),
        (
            "c4_felipe",
            ["O Felipe Arruda está em quais temas?"],
        ),
    ]
    report = []
    for session, messages in sessions:
        steps = []
        for message in messages:
            steps.append(turn(svc, session, message))
        report.append({"id": session, "steps": steps})
    print(json.dumps(report, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
