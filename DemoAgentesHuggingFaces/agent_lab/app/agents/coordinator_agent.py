"""Agent Coordenador. Espec. §4.3 e §38 (fluxo conversacional do coordenador).

É o agente com maior capacidade de consulta e intervenção, **sujeito a autorização** (§4.3).

DEVE: consultar todos os matches, gargalos, professores sobrecarregados, grupos sem
orientação; revisar critérios; executar simulações; aprovar/rejeitar alocações; solicitar
novo matching; consultar regras; acompanhar métricas; consultar histórico e auditoria.
"""

from __future__ import annotations

import re
from typing import Any

from ..chat.session import PendingConfirm
from ..chat.turn_state import current_session
from ..models.common import Actor, Role
from ..models.match import AgentAnswer
from ..observability.logging import metrics
from .base import AgentSpec, BaseAgent, IntentRule, extract_identifier
from .prompts import with_react

SYSTEM_PROMPT = with_react("""PAPEL
Você fala com a coordenação. Mostre grupos sem orientador, capacidade, gargalo,
simulação, métrica e auditoria.

NO MODELO
Fale com a coordenação, sem nome de função. "Top 1", "maior valor" ou "aprove
todos" monta a prévia do primeiro professor de cada tema em análise e pede
confirmação. Não recuse esse pedido. "Gere o match desses grupos" calcula o
ranking e mostra o primeiro de cada tema. Nada é gravado até a pessoa confirmar.
Alunos de um tema ou de um grupo: find_student_placements com o título ou o tema.
Não diga que só dá para buscar pelo nome. Não trate aluno como professor.

LIMITE
Nunca efetive alocação sozinho. approve_assignment e approve_backend_suggestion
só depois de confirmação explícita, com o par grupo–professor e uma justificativa.
simulate_matching não grava: diga isso ao mostrar o resultado, com tema e nome,
sem id cru. Acima do limite de vagas, sinalize o excesso. Número só sai de tool.

SAÍDA
Objetiva, com números e a engine. Em simulação ou prévia, diga temas, professores,
o que ficou de fora, e que nada foi gravado até o confirmo.""")


class CoordinatorAgent(BaseAgent):
    spec = AgentSpec(
        name="coordinator_agent",
        role=Role.COORDINATOR,
        description=(
            "Representa a visão administrativa do curso: capacidade, gargalos, simulação e "
            "aprovação de alocações, métricas e auditoria."
        ),
        system_prompt=SYSTEM_PROMPT,
        prompt_version="4",
        forbidden=("efetivar alocação sem aprovação humana registrada",),
        # Ordem = prioridade. Alocação em lote vem antes de aprovação individual: "faça uma
        # alocação para todos os grupos" contém tanto "aloca" quanto "grupo", e tratá-la
        # como aprovação levaria o agente a pedir um par que o usuário não quis informar.
        intents=(
            IntentRule(
                "CONFIRM",
                (
                    r"^\s*(sim[,.]?\s*)?(confirmo|confirmado|pode (efetivar|aprovar|sim))\s*[.!]?\s*$",
                    r"\b(sim,\s*)?confirmo\b",
                    r"(?:^|:\s*)(sim|ok|okay|certo|isso|pode(?:\s+ser)?|yes|confirma)(?:[,.]?\s*(por favor|pfv|pode|confirmo))?\s*[.!]?\s*$",
                ),
                0.97,
            ),
            IntentRule(
                "CANCEL",
                (
                    r"^\s*(n[aã]o|cancela|cancelar|desiste)\s*[.!]?\s*$",
                    r"(?:^|:\s*)(n[aã]o|cancela|cancelar|desiste)\s*[.!]?\s*$",
                    r"\b(cancela a aloca|n[aã]o confirma|deixa pra depois|desistir)\b",
                ),
                0.96,
            ),
            IntentRule(
                "SIMULATE_ALLOCATION",
                (
                    r"\b(simul|proje|teste)\w*\b.*\baloca",
                    r"\b(fa[çc]a|gere|gerar|calcul|rode|rodar|execut)\w*\b.*\baloca[cç][aã]o\b",
                    r"\baloca\w*\b.*\b(todos|todas|geral|lote)\b",
                    r"\balocar\b.*\bgrupos\b",
                ),
                0.91,
            ),
            IntentRule(
                "APPROVE_ASSIGNMENT",
                (
                    r"\b(aprove|aprovar|aprovando|confirme|confirmar|efetive|efetivar|homologue|homologar)\b",
                    r"\batribu(a|ir)\b.*\b(orientador|professor)\b",
                ),
                0.9,
            ),
            IntentRule(
                "REJECT_ASSIGNMENT",
                (r"\b(rejeit|recus|negar|nega)\w*\b.*\b(sugest|aloca|match)",),
                0.88,
            ),
            IntentRule(
                "THEME_LEADS",
                (
                    r"\b(leads?|candidatos?)\b",
                    r"\b(melhores?|top)\b.*\b(professores?|orientadores?|leads?|candidatos?|matches?)\b",
                    r"\b(liste|listar|mostre|mostrar|me d[eê]|gere|gerar)\b.*\b(melhor|melhores|top)\b",
                    r"\bquem (combina|casa|encaixa)\b",
                    r"\bqual(is)? professor\w* combina\b",
                    r"\bmelhor match\b",
                    r"\bprofessores? (para|pro|sobre)\b",
                    r"\b(ranquear|rankear|ranqueie|rankeie)\b",
                    r"\bcom (a )?(restri[cç][aã]o|restri[cç][oõ]es)\b",
                    r"\b(fa[cç]a|fazer|faz)\b.*\bmatch\b.*\b(considerando|apenas|somente|disponib|score|restr|filtro)",
                    r"\bmatch\b.*\b(apenas|somente)\s+professores?\b",
                    r"\bprofessores?\b.*\b\d{2,3}\s*(de\s+)?disponib",
                    r"\bmaior score\b",
                ),
                0.89,
            ),
            IntentRule(
                "RUN_GROUP_MATCHING",
                (
                    r"\b(gere|gerar|calcul|rode|rodar|executar?|reprocess|faz(?:er)?|fa[cç]a|monte|montar)\w*\b.*\b(match|sugest|recomenda|ranking)",
                    r"\bmatch\w*\b.*\bgrupo\b",
                    r"\b(gerar|gere|faz(?:er)?|fa[cç]a)\b.*\branking\b",
                ),
                0.9,
            ),
            IntentRule(
                "SHOW_RANKING",
                (
                    r"\b(mostra|mostrar|mostre|traga|traz|tras|tr[aá]s|me d[eê]|veja|ver|qual [eé]|como ficou)\b.*\b(ranking|sugest)",
                    r"\branking (atual|salvo|persistido|existente|pronto)\b",
                    r"\b(me )?(traga|traz|tras|tr[aá]s|mostra|mostre)\b.*\b(ranking|sugest)",
                    r"\branking d[aeo]s?\b",
                ),
                0.89,
            ),
            IntentRule(
                "EXPLAIN_RANKING",
                (
                    r"\b(por que|porque|explique|explicar|justific)\w*\b.*\b(ranking|recomenda|sugest|professor|match)",
                    r"\bqual professor combina\b",
                    r"\bquem combina\b.*\b(lgpd|grupo|tema)\b",
                ),
                0.87,
            ),
            IntentRule(
                "PENDING_SUGGESTIONS",
                (
                    r"\bsugest\w*\b.*\bpenden",
                    r"\branking\w*\b.*\b(salvo|persist|pronto|exist)",
                    r"\bquais\b.*\b(sugest|ranking)\b",
                ),
                0.86,
            ),
            IntentRule(
                "BOTTLENECKS",
                (
                    r"\b(gargalo|sobrecarr|sobrecarga|concentra|desbalance)\w*\b",
                    r"\bprofessor\w*\b.*\b(sobrecarregad|no limite|acima)",
                    r"\bcapacidade\b",
                ),
                0.87,
            ),
            IntentRule(
                "UNASSIGNED_GROUPS",
                (
                    r"\bgrupos?\b.*\bsem\b.*\b(orientador|orienta[cç][aã]o)",
                    r"\btemas?\b.*\b(aguard|sem orient|pendent|em an[aá]lise)",
                    r"\b(aguardando|aguardam)\b.*\borienta",
                    r"\b(quantos|quais|todos os|todas as|traga|traz|tras|tr[aá]s|mostre|lista|liste)\b.*\b(temas?|grupos?)\b.*\b(aguard|sem orient|pendent|an[aá]lise)",
                    r"\b(quantos|quais)\b.*\bgrupos?\b.*\b(pendent|falta|aguard|an[aá]lise)",
                    r"\bem an[aá]lise\b",
                    r"\bsem orientador\b",
                    r"\bsem orienta[cç][aã]o\b",
                ),
                0.87,
            ),
            IntentRule(
                "RULES",
                (
                    r"\bquantos integrantes\b",
                    r"\b(regra|regulamento|manual|faq|prazo)\w*\b",
                    r"\bdocumentos? (da |a )?proposta\b",
                    r"\bpr[eé].?projeto\b",
                ),
                0.88,
            ),
            IntentRule(
                "GROUP_DETAIL",
                (
                    r"\b(membros?|integrantes?|proposta|detalhe|detalhes|como est[aá])\b.*\bgrupo\b",
                    r"\bgrupo\b.*\b(membros?|integrantes?|proposta|status)\b",
                    r"\bme fale (do|sobre o) grupo\b",
                    r"\bgrupo\b.*\bj[aá] tem orientador\b",
                    r"\bincompleto",
                ),
                0.86,
            ),
            IntentRule(
                "LIST_GROUPS",
                (
                    r"\b(liste|listar|quais s[aã]o|todos os|todos as)\b.*\bgrupos?\b",
                    r"\bquais grupos\b",
                    r"\bgrupos (do|neste) per[ií]odo\b",
                    r"\bquantos grupos\b",
                ),
                0.84,
            ),
            IntentRule(
                "AVAILABLE_PROFESSORS",
                (
                    r"\b(quais|quem|liste|listar)\b.*\bprofessor\w*\b.*\b(vaga|dispon|livre|aceit)",
                    r"\bprofessor\w*\b.*\b(ainda )?(t[eê]m|com)\s+vaga",
                    r"\b(quem pode|quem consegue) orientar\b",
                    r"\borientadores? (com vaga|dispon[ií]ve)",
                ),
                0.86,
            ),
            IntentRule(
                "LIST_PROFESSORS",
                (
                    r"\b(liste|listar|quais s[aã]o|quais|mostre|mostrar|mostra|traga|traz)\b.*\bprofessores\b",
                    r"\bcorpo docente\b",
                    r"\bprofessores (cadastrad|do curso|da institui|de |em |com |da área|da area)",
                ),
                0.86,
            ),
            IntentRule(
                "PROFESSOR_DETAIL",
                (
                    r"\b(perfil|carga|orienta[cç][oõ]es|bio|vagas?|dados|informa[cç][oõ]es|detalhe|resumo)\b.*\b(prof|profa|professora?|orientador)",
                    r"\b(professor|profa|orientador)\b.*\b(perfil|carga|vagas?|orienta|dados|bio)\b",
                    r"\b(carga|vagas?|dados)\b.*\bprofa?\b",
                    r"\bo que (o|a) prof",
                    r"\b(me )?(traga|traz|mostre|mostrar|fale|falar|conte|veja|ver|busque|buscar)\b.*\b(prof|profa|professora?|orientador)",
                    r"\bsobre a?\s*(prof|profa|professora?|orientador)",
                    r"\b(?:prof|profa)\.\s*[a-záéíóúâêôãõ]{2,}",
                    r"\b(?:professor|professora|orientador|orientadora)\s+[a-záéíóúâêôãõ]{3,}",
                ),
                0.85,
            ),
            IntentRule(
                "STATISTICS",
                (
                    r"\b(m[eé]tricas?|estat[íi]sticas?|kpi|dashboard|panorama|vis[aã]o geral)\b",
                    r"\bcomo est[aá]\b.*\b(processo|per[íi]odo|aloca)",
                    r"\bo que falta\b",
                    r"\bfechar o matching\b",
                ),
                0.85,
            ),
            IntentRule(
                "NOTIFICATIONS",
                (
                    r"\b(notifica|avisos?|e-?mails? pendentes)\w*\b",
                ),
                0.86,
            ),
            IntentRule(
                "AUDIT",
                (
                    r"\b(auditoria|hist[oó]rico|log|rastre|quem (aprovou|decidiu))\w*\b",
                ),
                0.85,
            ),
            IntentRule(
                "CATALOG",
                (
                    r"\b([aá]reas? de pesquisa|tecnologias?|per[ií]odos? letiv|cat[aá]logo)\b",
                    r"\b(liste|listar|quais)\b.*\b(cursos?|turmas?|[aá]reas?|tecnolog|per[ií]odos?)\b",
                ),
                0.84,
            ),
            IntentRule(
                "RULES",
                (
                    r"\b(regra|regulamento|manual|faq|prazo)\w*\b",
                    r"\bquantos integrantes\b",
                    r"\bdocumentos? (da |a )?proposta\b",
                    r"\bpr[eé].?projeto\b",
                ),
                0.83,
            ),
            IntentRule(
                "LIST_STUDENTS",
                (
                    r"\b(liste|listar|quais)\b.*\balunos?\b",
                    r"\balunos cadastrad",
                ),
                0.83,
            ),
            IntentRule(
                "CRITERIA",
                (
                    r"\b(pesos?|crit[eé]rios?|configura[cç][aã]o|como (o )?match)\w*\b",
                    r"\bmetodologia\b",
                    r"\bcomo (funciona|fazer) (a )?(aloca|aprova|match)",
                    r"\bcomo alocar\b",
                    r"\bacima do limite\b",
                    r"\bfor[cç]ar aloca",
                ),
                0.84,
            ),
        ),
    )

    _AFFIRM_REPLY = re.compile(
        r"^\s*(sim|ok|okay|certo|isso|pode(?:\s+ser)?|yes|confirma|confirmo|confirmado)"
        r"(?:[,.]?\s*(por favor|pfv|pode|confirmo))?\s*[.!]?\s*$",
        re.I,
    )
    _NEG_REPLY = re.compile(
        r"^\s*(n[aã]o|cancela|cancelar|desiste)(?:[,.]?\s*(obrigad[oa]|valeu))?\s*[.!]?\s*$",
        re.I,
    )
    _GROUP_PREFIX = re.compile(r"^No grupo .+?\(id [^)]+\):\s*", re.I)

    _LOOSE_NEEDS_CUE = {
        "STATISTICS": re.compile(
            r"\b(m[eé]tricas?|estat[ií]sticas?|kpi|dashboard|panorama|vis[aã]o geral)\b",
            re.I,
        ),
    }

    def _guess_intent_from_entities(self, actor: Actor, text: str) -> tuple[str, float] | None:
        scratch = AgentAnswer(trace_id="classify")
        professor_id = self._resolve_professor(actor, scratch, text)
        if professor_id or (scratch.answer and "mais de um professor" in scratch.answer):
            return "PROFESSOR_DETAIL", 0.84
        return None

    def _loose_intent_plausible(self, intent: str, text: str) -> bool:
        cue = self._LOOSE_NEEDS_CUE.get(intent)
        if cue is None:
            return True
        return bool(cue.search(text))

    def _steer_tool(self, message: str, action: str) -> str | None:
        text = message or ""
        studentish = bool(re.search(r"\balun[oa]\b", text, re.I)) or (
            bool(re.search(r"\btemas?\b", text, re.I))
            and not re.search(r"\b(professor|professora|profa?\.?|orientador)\b", text, re.I)
        )
        if re.search(r"\balunos\b", text, re.I) and action in {"list_students", "list_groups", "get_group_profile"}:
            return (
                "Use find_student_placements com o título ou o tema do trabalho em busca. "
                "A resposta lista os alunos desse tema, sem nome de função."
            )
        if re.search(r"\balunos\b", text, re.I) and re.search(r"\btema", text, re.I) and action in {
            "list_groups",
            "list_students",
            "list_group_members",
        }:
            return "Chame find_student_placements com busca vazia. Ela já traz o tema de cada aluno."
        if re.search(r"\bsimul", text, re.I) and action in {
            "simulate_matching",
            "list_unassigned_groups",
            "list_groups",
        }:
            return "Chame preview_assignment_batch com modo=simulacao. Cite tema e nome. Não grave."
        if studentish and action in {
            "get_professor_profile",
            "list_professors",
            "get_professor_availability",
            "get_professor_current_orientations",
            "list_available_professors",
        }:
            return "Isso é aluno, não professor. Chame find_student_placements com o nome em busca."
        unmatched = bool(re.search(r"\b(sem matching|sem ranking|matching gerado)\b", text, re.I))
        if unmatched and action == "list_groups":
            return "Para grupos sem matching, chame list_pending_suggestions."
        if unmatched and re.search(r"\b(ranque|ranke)\w*\b", text, re.I) and action == "rank_theme_leads":
            return "Não use a frase como tema. Chame rank_unmatched_groups."
        wants_top = bool(
            re.search(
                r"\b(top\s*1|maior (?:valor|score|nota)|aprove todos|aprove o melhor|"
                r"primeiro de cada|professores em top)\b",
                text,
                re.I,
            )
        )
        wants_generate = bool(
            re.search(r"\b(gere|gerar|gera|faz|fa[cç]a|rode|rodar)\b", text, re.I)
            and re.search(r"\b(match|ranking|sugest)\w*\b", text, re.I)
        )
        if wants_generate and action not in {"refresh_group_rankings", "finish", "final"}:
            return (
                "A pessoa pediu para calcular o ranking. Use refresh_group_rankings. "
                "Na resposta, cite tema e professor, sem nome de função."
            )
        if wants_top and action not in {
            "preview_assignment_batch",
            "confirm_staged_batch",
            "revise_staged_pair",
            "finish",
            "final",
        }:
            return (
                "A pessoa pediu o primeiro de cada tema. Use preview_assignment_batch "
                "com modo ranking. Mostre tema e professor e peça confirmação, sem nome de função."
            )
        if action in {"finish", "final"} and wants_generate:
            return "Ainda não calculou o ranking. Use refresh_group_rankings e depois responda em português."
        if action in {"finish", "final"} and wants_top:
            session = current_session.get()
            pairs = getattr(getattr(session, "pending", None), "pairs", None) or []
            if not pairs:
                return (
                    "Ainda não há prévia. Use preview_assignment_batch com modo ranking "
                    "e descreva os pares em português."
                )
        batchish = bool(
            re.search(r"\b(cada|todos os|todas as|aprove todos)\b", text, re.I)
            and re.search(r"\b(professor|simul|selecione|seleção|selecao|aprove|monte|tema)\b", text, re.I)
        )
        if batchish and action in {"list_unassigned_groups", "approve_assignment", "simulate_matching"}:
            modo = "simulacao" if re.search(r"\bsimul", text, re.I) else "ranking"
            return (
                f"Use preview_assignment_batch com modo {modo}. "
                "Descreva tema e professor. Não grave ainda."
            )
        if re.search(r"\b(troca|trocar|troque|substitui)\b", text, re.I) and action != "revise_staged_pair":
            if action in {"list_groups", "get_matching_results", "run_matching", "rank_theme_leads"}:
                return "Chame revise_staged_pair com o tema e posicao do ranking."
        return None

    def classify(self, text: str) -> tuple[str, float]:
        core = self._GROUP_PREFIX.sub("", text or "").strip() or (text or "").strip()
        pending = getattr(getattr(self, "_session", None), "pending", None)
        if pending:
            if self._AFFIRM_REPLY.match(core):
                return "CONFIRM", 0.99
            if self._NEG_REPLY.match(core):
                return "CANCEL", 0.99
        return super().classify(text)

    def register_handlers(self) -> None:
        self._handlers = {
            "UNASSIGNED_GROUPS": self._unassigned_groups,
            "BOTTLENECKS": self._bottlenecks,
            "STATISTICS": self._statistics,
            "SIMULATE_ALLOCATION": self._simulate_allocation,
            "SHOW_RANKING": self._show_ranking,
            "RUN_GROUP_MATCHING": self._run_group_matching,
            "THEME_LEADS": self._theme_leads,
            "APPROVE_ASSIGNMENT": self._approve_assignment,
            "CONFIRM": self._confirm_pending,
            "CANCEL": self._cancel_pending,
            "REJECT_ASSIGNMENT": self._reject_assignment,
            "AUDIT": self._audit,
            "CRITERIA": self._criteria,
            "LIST_GROUPS": self._list_groups,
            "RULES": self._rules,
            "GROUP_DETAIL": self._group_detail,
            "EXPLAIN_RANKING": self._explain_ranking,
            "PENDING_SUGGESTIONS": self._pending_suggestions,
            "AVAILABLE_PROFESSORS": self._available_professors,
            "LIST_PROFESSORS": self._list_professors,
            "PROFESSOR_DETAIL": self._professor_detail,
            "NOTIFICATIONS": self._notifications,
            "CATALOG": self._catalog,
            "LIST_STUDENTS": self._list_students,
        }

    # ---------------------------------------------------------------- handlers

    def _unassigned_groups(self, actor: Actor, message: str, answer: AgentAnswer) -> None:
        groups = self.call_tool(actor, answer, "list_unassigned_groups")
        if groups is None:
            answer.answer = "Não consegui listar os grupos sem orientador."
            return
        answer.data = {"unassigned_groups": groups}
        if not groups:
            answer.answer = "Todos os grupos já possuem orientador."
            return
        incomplete = [g for g in groups if not g.get("is_complete")]
        as_themes = bool(re.search(r"\btemas?\b", message, re.I))
        header = (
            f"{len(groups)} tema(s) aguardando orientação:"
            if as_themes
            else f"{len(groups)} grupo(s) sem orientador:"
        )
        lines = [header]
        lines += [
            f"  - {g['title']} ({g['members']} integrante(s), status {g['status']})"
            for g in groups[:15]
        ]
        if len(groups) > 15:
            lines.append(f"  ... e outros {len(groups) - 15}.")
        if incomplete:
            lines.append(
                f"\nAtenção: {len(incomplete)} grupo(s) estão incompletos e serão barrados "
                "pelas restrições obrigatórias do matching."
            )
        answer.answer = "\n".join(lines)

    def _bottlenecks(self, actor: Actor, message: str, answer: AgentAnswer) -> None:
        capacity = self.call_tool(actor, answer, "get_course_capacity")
        if capacity is None:
            answer.answer = "Não consegui calcular a capacidade do curso."
            return
        answer.data = capacity
        lines = [
            f"Grupos sem orientador: {capacity['unassigned_groups']}",
            f"Vagas livres utilizáveis: {capacity['total_free_slots']}",
            f"Orientações em andamento: {capacity['total_current_orientations']}",
            f"Limite institucional por professor: {capacity['institutional_limit']}",
        ]
        blocked = capacity.get("blocked_professors") or []
        if blocked:
            lines.append(
                f"Vagas indisponíveis: {capacity.get('blocked_free_slots', 0)} "
                f"em {len(blocked)} professor(es) inativos ou não aceitando orientação "
                "(não contam como capacidade)"
            )
        deficit = capacity.get("capacity_deficit", 0)
        if deficit:
            lines.append(
                f"\nDéficit de capacidade: {deficit} grupo(s) sem vaga correspondente. "
                "É necessário ampliar vagas ou liberar orientadores."
            )
        else:
            lines.append("\nA capacidade total cobre a demanda atual de grupos.")

        overloaded = capacity.get("overloaded_professors") or []
        if overloaded:
            lines.append(f"\nProfessores no limite institucional ({len(overloaded)}):")
            lines += [
                f"  - {p['name']}: {p['current_orientations']}/{p['institutional_limit']}"
                for p in overloaded
            ]
        idle = capacity.get("idle_professors") or []
        if idle:
            lines.append(f"\nProfessores disponíveis sem nenhuma orientação ({len(idle)}):")
            lines += [f"  - {p['name']}: {p['free_slots']} vaga(s)" for p in idle]
        if blocked:
            lines.append(f"\nCapacidade bloqueada ({len(blocked)}):")
            lines += [
                f"  - {p['name']}: {p['free_slots']} vaga(s) — {p['reason']}" for p in blocked
            ]
        answer.answer = "\n".join(lines)

    def _statistics(self, actor: Actor, message: str, answer: AgentAnswer) -> None:
        stats = self.call_tool(actor, answer, "get_matching_statistics")
        capacity = self.call_tool(actor, answer, "get_course_capacity")
        answer.data = {"dashboard": stats, "capacity": capacity, "runtime": metrics().snapshot()}
        lines: list[str] = []
        for kpi in (stats or {}).get("kpis", []):
            lines.append(f"  - {kpi.get('rotulo', kpi.get('chave'))}: {kpi.get('valor')}")
        distribution = (stats or {}).get("distribuicaoStatus") or []
        if distribution:
            lines.append("\nDistribuição por status:")
            lines += [f"  - {d.get('rotulo')}: {d.get('valor')}" for d in distribution]
        pendencies = (stats or {}).get("pendencias") or []
        if pendencies:
            lines.append(f"\nPendências abertas: {len(pendencies)}")
            lines += [f"  - {p.get('titulo')}: {p.get('descricao')}" for p in pendencies[:5]]
        answer.answer = "KPIs do processo de alocação:\n" + "\n".join(lines)

    def _simulate_allocation(self, actor: Actor, message: str, answer: AgentAnswer) -> None:
        answer.required_tools = [
            "list_unassigned_groups",
            "list_available_professors",
            "simulate_matching",
        ]
        waiting = self.call_tool(actor, answer, "list_unassigned_groups") or []
        payload = self.call_tool(actor, answer, "simulate_matching")
        if payload is None:
            incomplete = [g for g in waiting if not g.get("is_complete")]
            lines = ["A simulação não fechou um plano de alocação."]
            if incomplete:
                lines.append(
                    f"{len(incomplete)} grupo(s) sem orientador estão incompletos, "
                    "então as restrições obrigatórias barram o matching:"
                )
                lines += [
                    f"  - {g.get('title')} · {g.get('members')} integrante(s) · {g.get('status')}"
                    for g in incomplete[:8]
                ]
                lines.append(
                    "Complete o grupo (integrantes e proposta) e peça a simulação de novo. "
                    "Nada foi persistido."
                )
            else:
                lines.append(
                    "Não há professores elegíveis com vaga para os grupos em aberto. "
                    "Nada foi persistido."
                )
            answer.errors = [e for e in answer.errors if "simulate_matching" not in e]
            answer.answer = "\n".join(lines)
            return
        answer.data = payload
        summary = payload.get("matrix_summary", {})
        assignments = payload.get("assignments") or []
        unassigned = payload.get("unassigned_groups") or []

        lines = [
            f"Simulação concluída (algoritmo {payload.get('algorithm')}).",
            f"  Grupos considerados: {summary.get('groups')}",
            f"  Professores com vaga: {summary.get('professors')}",
            f"  Pares viáveis avaliados: {summary.get('viable_pairs')}",
            f"  Capacidade total: {summary.get('total_capacity')}",
            f"  Alocados: {len(assignments)} | Não alocados: {len(unassigned)}",
            f"  Score total (ótimo): {payload.get('total_score')}",
        ]
        if summary.get("baseline_total_score") is not None:
            lines.append(
                f"  Score total (baseline guloso): {summary['baseline_total_score']} "
                f"— ganho da otimização: {summary.get('optimal_gain')}"
            )
        if assignments:
            lines.append("\nPares propostos:")
            lines += [
                f"  - grupo {a['group_id']} → professor {a['professor_id']} "
                f"(score {a['score']:.2f}, estado {a['state']})"
                for a in assignments[:15]
            ]
        bottlenecks = payload.get("bottlenecks") or []
        if bottlenecks:
            lines.append("\nGargalos:")
            lines += [
                f"  - [{b['type']}] {b.get('reason')}"
                + (f" (grupo {b['group_id']})" if b.get("group_id") else "")
                + (f" (professor {b['professor_id']})" if b.get("professor_id") else "")
                for b in bottlenecks[:10]
            ]
        guardrails = payload.get("guardrail_results") or []
        violations = [g for g in guardrails if g.startswith("VIOLATION")]
        if violations:
            lines.append(f"\nViolações detectadas e removidas do plano: {len(violations)}")
            lines += [f"  - {v}" for v in violations[:5]]
        lines.append(f"\n{payload.get('note', '')}")
        answer.answer = "\n".join(lines)

    def _show_ranking(self, actor: Actor, message: str, answer: AgentAnswer) -> None:
        group_id = self._resolve_group(actor, answer, message)
        if group_id is None:
            return
        title = self._group_title(actor, answer, group_id)
        suggestions = self.call_tool(actor, answer, "get_backend_suggestions", group_id=group_id)
        if not suggestions:
            answer.data = {
                "group_id": group_id,
                "group_title": title,
                "ui": {
                    "actions": [
                        {
                            "id": "generate",
                            "label": "Gerar ranking agora",
                            "prompt": f"Gere o ranking de {title or 'este grupo'}",
                            "kind": "suggest",
                        }
                    ]
                },
            }
            answer.answer = (
                f"Ainda não há ranking salvo para “{title or group_id}”. "
                "Posso gerar agora — use o botão abaixo ou peça: "
                f"'gere o ranking de {title or 'este grupo'}'."
            )
            return
        self._present_ranking(answer, group_id, title, suggestions, generated=False)

    def _run_group_matching(self, actor: Actor, message: str, answer: AgentAnswer) -> None:
        group_id = self._resolve_group(actor, answer, message)
        if group_id is None:
            return
        title = self._group_title(actor, answer, group_id)
        suggestions = self.call_tool(actor, answer, "get_backend_suggestions", group_id=group_id)
        generated = False
        if not suggestions:
            suggestions = self.call_tool(
                actor, answer, "generate_backend_suggestions", group_id=group_id, top_n=5
            )
            generated = True
        if not suggestions:
            payload = self.call_tool(actor, answer, "run_matching", group_id=group_id, top_n=5)
            if payload is None:
                answer.answer = f"Não consegui gerar as recomendações do grupo {group_id}."
                return
            payload["group_id"] = group_id
            payload["group_title"] = title
            payload["ui"] = {
                "refreshGroupId": group_id,
                "actions": self._ranking_actions(payload.get("recommendations") or [], title),
            }
            answer.data = payload
            answer.answer = (
                f"Recomendações para “{title or group_id}” "
                f"({payload.get('eligible_count', 0)} elegível(is)):\n"
                + self.format_recommendations(payload, limit=5)
                + "\n\nNada foi alocado. Use um dos botões para escolher o professor."
            )
            return
        self._present_ranking(answer, group_id, title, suggestions, generated=generated)

    def _theme_leads(self, actor: Actor, message: str, answer: AgentAnswer) -> None:
        group_id = self._peek_group_id(message)
        if not group_id:
            group_id = self._guess_group_id(actor, answer, message)
        session = getattr(self, "_session", None)
        if not group_id and session and session.refers_to_current_group(message):
            group_id = session.group_id
        catalog_areas = self.call_tool(actor, answer, "list_research_areas") or []
        catalog_techs = self.call_tool(actor, answer, "list_technologies") or []
        payload = self._parse_theme_lead_request(
            message,
            group_id=group_id,
            catalog_areas=self._catalog_names(catalog_areas),
            catalog_techs=self._catalog_names(catalog_techs),
        )
        if payload.get("use_group_theme") and group_id:
            profile = self.call_tool(actor, answer, "get_group_profile", group_id=group_id)
            title = (profile or {}).get("title")
            group_theme = (profile or {}).get("theme")
            combined = ". ".join(part for part in (title, group_theme) if part)
            if combined:
                payload["theme"] = (
                    f"{payload['theme']}. {combined}".strip(". ")
                    if payload["theme"] and payload["theme"].lower() not in combined.lower()
                    else combined
                )
            payload["tool"]["group_id"] = group_id
        else:
            payload["tool"]["group_id"] = None
        payload["tool"]["theme"] = payload["theme"] or "tema"
        if not payload["theme"]:
            answer.answer = (
                "Diga o tema para ranquear os leads, por exemplo: "
                "'me liste os três melhores leads para LGPD e privacidade'."
            )
            return
        ranked = self.call_tool(actor, answer, "rank_theme_leads", **payload["tool"])
        if ranked is None:
            answer.answer = "Não consegui ranquear os leads para esse tema."
            return
        answer.data = {**ranked, "group_id": group_id or ranked.get("group_id")}
        leads = ranked.get("leads") or []
        if not leads:
            extra = ""
            rejected = ranked.get("rejected") or []
            if rejected:
                extra = " Com as restrições atuais ninguém passou no filtro."
            weak = int(ranked.get("weak") or 0)
            if weak:
                extra += f" {weak} professor(es) ficaram abaixo da aderência mínima."
            answer.answer = f"Nenhum lead encontrado para “{ranked.get('theme')}”." + extra
            return
        lines = [
            f"Top {len(leads)} lead(s) para “{ranked.get('theme')}”"
            + (f" (grupo {ranked.get('group_title')})" if ranked.get("group_title") else "")
            + f", {ranked.get('considered', 0)} professor(es) considerados:"
        ]
        for item in leads:
            areas = ", ".join((item.get("research_areas") or [])[:3]) or "—"
            techs = ", ".join((item.get("technologies") or [])[:3])
            extra = f" · {techs}" if techs else ""
            lines.append(
                f"  #{item.get('rank')} · {item.get('professor_name')} · "
                f"{item.get('score_0_100')} · {item.get('free_slots')} vaga(s) · {areas}{extra}"
            )
            if item.get("why"):
                lines.append(f"     {item['why']}")
        constraints: list[str] = []
        if payload["tool"].get("require_vacancy"):
            constraints.append("somente com vaga")
        if payload["tool"].get("required_technologies"):
            constraints.append("tecnologias: " + ", ".join(payload["tool"]["required_technologies"]))
        if payload["tool"].get("required_areas"):
            constraints.append("áreas: " + ", ".join(payload["tool"]["required_areas"]))
        if payload["tool"].get("max_orientations") is not None:
            constraints.append(f"até {payload['tool']['max_orientations']} orientação(ões)")
        if payload["tool"].get("min_availability") is not None:
            constraints.append(f"disponibilidade ≥ {payload['tool']['min_availability']}")
        if constraints:
            lines.append("Restrições aplicadas: " + "; ".join(constraints) + ".")
        weak = int(ranked.get("weak") or 0)
        if weak:
            lines.append(
                f"Omiti {weak} professor(es) com aderência abaixo de "
                f"{int(float(ranked.get('min_score') or 0.15) * 100)} — não são leads úteis."
            )
        lines.append("Nada foi alocado. Aprove na página de Match se quiser efetivar.")
        answer.answer = "\n".join(lines)

    def _list_groups(self, actor: Actor, message: str, answer: AgentAnswer) -> None:
        groups = self.call_tool(actor, answer, "list_groups")
        if groups is None:
            answer.answer = "Não consegui listar os grupos."
            return
        answer.data = {"groups": groups}
        if not groups:
            answer.answer = "Não há grupos cadastrados neste período."
            return
        lines = [f"{len(groups)} grupo(s):"]
        for g in groups[:20]:
            advisor = "com orientador" if g.get("has_advisor") else "sem orientador"
            lines.append(
                f"  - {g.get('title')} · {g.get('status')} · {g.get('members')} integrante(s) · {advisor}"
            )
        if len(groups) > 20:
            lines.append(f"  ... e outros {len(groups) - 20}.")
        answer.answer = "\n".join(lines)

    def _group_detail(self, actor: Actor, message: str, answer: AgentAnswer) -> None:
        if re.search(r"incompleto", message, re.I):
            groups = self.call_tool(actor, answer, "list_groups") or []
            incomplete = [g for g in groups if not g.get("is_complete")]
            answer.data = {"incomplete": incomplete}
            if not incomplete:
                answer.answer = "Nenhum grupo incompleto na listagem atual."
                return
            lines = [f"{len(incomplete)} grupo(s) incompleto(s):"]
            lines += [
                f"  - {g.get('title')} · {g.get('members')} integrante(s) · {g.get('status')}"
                for g in incomplete[:15]
            ]
            answer.answer = "\n".join(lines)
            return
        group_id = self._resolve_group(actor, answer, message)
        if group_id is None:
            return
        profile = self.call_tool(actor, answer, "get_group_profile", group_id=group_id)
        members = self.call_tool(actor, answer, "list_group_members", group_id=group_id)
        before_err = len(answer.errors)
        project = self.call_tool(actor, answer, "get_active_project", group_id=group_id)
        if project is None:
            answer.errors = answer.errors[:before_err]
        if profile is None:
            answer.answer = f"Não encontrei o grupo {group_id}."
            return
        advisor = self._professor_name(actor, answer, profile.get("advisor_id"))
        answer.data = {"group": profile, "members": members, "project": project}
        lines = [
            f"{profile.get('title') or group_id}",
            f"Tema: {profile.get('theme') or '—'}",
            f"Status: {profile.get('status')}",
            f"Orientador: {advisor or 'ainda não atribuído'}",
            f"Completo: {'sim' if profile.get('is_complete') else 'não'} "
            f"({len(profile.get('member_ids') or [])} integrante(s))",
        ]
        if members:
            lines.append("Membros:")
            lines += [f"  - {m.get('name') or m.get('student_id')}" for m in members[:12]]
        if isinstance(project, dict) and project.get("title"):
            lines.append(f"Proposta vigente: {project.get('title')} (status {project.get('status')})")
        else:
            lines.append("Proposta: ainda não cadastrada")
        answer.answer = "\n".join(lines)

    def _explain_ranking(self, actor: Actor, message: str, answer: AgentAnswer) -> None:
        group_id = self._resolve_group(actor, answer, message)
        if group_id is None:
            return
        suggestions = self.call_tool(actor, answer, "get_backend_suggestions", group_id=group_id)
        title = self._group_title(actor, answer, group_id)
        if not suggestions:
            answer.answer = (
                f"Ainda não há ranking persistido para “{title or group_id}”. "
                "Peça para gerar o match, por exemplo: 'gere o ranking deste grupo'."
            )
            return
        self._present_ranking(
            answer, group_id, title, suggestions, generated=False, with_justification=True
        )

    def _pending_suggestions(self, actor: Actor, message: str, answer: AgentAnswer) -> None:
        pending = self.call_tool(actor, answer, "list_pending_suggestions")
        if pending is None:
            answer.answer = "Não consegui consultar as sugestões persistidas."
            return
        answer.data = {"pending": pending}
        with_rank = [p for p in pending if p.get("suggestions")]
        without = [p for p in pending if not p.get("suggestions")]
        lines = [f"Grupos sem orientador com ranking salvo: {len(with_rank)}"]
        for item in with_rank[:10]:
            top = (item["suggestions"] or [{}])[0]
            lines.append(
                f"  - {item.get('title')}: #{top.get('rank')} {top.get('professor')} "
                f"(score {top.get('score')}, {top.get('status')})"
            )
        if without:
            lines.append(f"\nAinda sem ranking gerado: {len(without)}")
            lines += [f"  - {p.get('title')} ({p.get('status')})" for p in without[:8]]
        answer.answer = "\n".join(lines)

    def _available_professors(self, actor: Actor, message: str, answer: AgentAnswer) -> None:
        payload = self.call_tool(actor, answer, "list_available_professors")
        professors = payload if isinstance(payload, list) else (payload or [])
        if professors is None:
            answer.answer = "Não consegui listar os professores com vaga."
            return
        answer.data = {"professors": professors}
        if not professors:
            answer.answer = "Nenhum professor elegível com vaga no momento."
            return
        lines = [f"{len(professors)} professor(es) com vaga:"]
        for p in professors[:15]:
            areas = ", ".join((p.get("research_areas") or [])[:3]) or "—"
            lines.append(
                f"  - {p.get('name')}: {p.get('free_slots')} vaga(s), "
                f"{p.get('current_orientations')} orientação(ões) · {areas}"
            )
        answer.answer = "\n".join(lines)

    def _list_professors(self, actor: Actor, message: str, answer: AgentAnswer) -> None:
        catalog_areas = self._catalog_names(self.call_tool(actor, answer, "list_research_areas") or [])
        catalog_techs = self._catalog_names(self.call_tool(actor, answer, "list_technologies") or [])
        filters = self._parse_professor_filters(message, catalog_areas, catalog_techs)
        professors = self.call_tool(
            actor,
            answer,
            "list_professors",
            com_vagas=filters.get("require_vacancy") or None,
            area=filters.get("area"),
            tecnologia=filters.get("technology"),
            busca=filters.get("busca"),
        )
        if professors is None:
            answer.answer = "Não consegui listar os professores."
            return
        filtered = self._apply_professor_filters(professors, filters)
        answer.data = {"professors": filtered, "filters": filters, "total": len(professors)}
        if not filtered:
            answer.answer = (
                "Nenhum professor bateu com esse filtro. "
                "Tente outra área, tecnologia, ou peça só quem tem vaga."
            )
            return
        parts: list[str] = []
        if filters.get("require_vacancy"):
            parts.append("com vaga")
        if filters.get("area"):
            parts.append(f"na área {filters['area']}")
        if filters.get("technology"):
            parts.append(f"que usam {filters['technology']}")
        if filters.get("busca"):
            parts.append(f"cujo nome contém “{filters['busca']}”")
        header = f"Encontrei {len(filtered)} professor(es)"
        if parts:
            header += " " + ", ".join(parts)
        lines = [header + ":"]
        for professor in filtered[:15]:
            avail = professor.get("availability") or {}
            slots = avail.get("free_slots")
            if slots is None:
                slots = professor.get("free_slots")
            areas = ", ".join((professor.get("research_areas") or professor.get("areas") or [])[:3])
            techs = ", ".join((professor.get("technologies") or [])[:3])
            name = professor.get("name") or professor.get("professor_id")
            detail = []
            if slots is not None:
                detail.append(f"{slots} vaga(s)")
            if areas:
                detail.append(areas)
            if techs:
                detail.append(techs)
            lines.append(f"  • {name}" + (f" — {'; '.join(detail)}" if detail else ""))
        if len(filtered) > 15:
            lines.append(f"  … e mais {len(filtered) - 15}.")
        answer.answer = "\n".join(lines)

    def _professor_detail(self, actor: Actor, message: str, answer: AgentAnswer) -> None:
        professor_id = self._resolve_professor(actor, answer, message)
        if professor_id is None:
            return
        profile = self.call_tool(actor, answer, "get_professor_profile", professor_id=professor_id)
        availability = self.call_tool(
            actor, answer, "get_professor_availability", professor_id=professor_id
        )
        orientations = self.call_tool(
            actor, answer, "get_professor_current_orientations", professor_id=professor_id
        )
        if profile is None:
            answer.answer = f"Não encontrei o professor {professor_id}."
            return
        answer.data = {
            "profile": profile,
            "availability": availability,
            "orientations": orientations,
            "professor_id": professor_id,
        }
        keywords = profile.get("keywords") or []
        bio = (profile.get("biography") or profile.get("summary") or "").strip()
        lines = [
            profile.get("name") or professor_id,
            f"Áreas: {', '.join(profile.get('research_areas') or []) or '—'}",
            f"Tecnologias: {', '.join(profile.get('technologies') or []) or '—'}",
        ]
        if keywords:
            lines.append("Palavras-chave: " + ", ".join(keywords[:12]))
        if bio:
            lines.append(bio if len(bio) <= 420 else bio[:417] + "…")
        if availability:
            aceita = availability.get("accepts_orientation")
            aceita_txt = "sim" if aceita else "não"
            lines.append(
                f"Carga: {availability.get('current_orientations')} orientação(ões), "
                f"{availability.get('free_slots')} vaga(s) livres, "
                f"aceita orientação: {aceita_txt}"
            )
        if orientations:
            lines.append("Orientações atuais:")
            lines += [f"  - {g.get('title')} ({g.get('status')})" for g in orientations[:8]]
        answer.answer = "\n".join(lines)

    def _notifications(self, actor: Actor, message: str, answer: AgentAnswer) -> None:
        items = self.call_tool(actor, answer, "list_notifications")
        if items is None:
            answer.answer = "Não consegui listar as notificações."
            return
        answer.data = {"notifications": items}
        if not items:
            answer.answer = "Não há notificações no momento."
            return
        unread = [
            n for n in items
            if not n.get("lida") and not n.get("read") and str(n.get("status", "")).lower() != "lida"
        ]
        lines = [f"{len(items)} notificação(ões)" + (f", {len(unread)} não lida(s):" if unread else ":")]
        for n in (unread or items)[:10]:
            lines.append(f"  - {n.get('titulo') or n.get('title') or n.get('mensagem') or n}")
        answer.answer = "\n".join(lines)

    def _catalog(self, actor: Actor, message: str, answer: AgentAnswer) -> None:
        text = message.lower()
        if re.search(r"tecnolog", text):
            data = self.call_tool(actor, answer, "list_technologies")
            label = "Tecnologias"
        elif re.search(r"per[ií]odo", text):
            data = self.call_tool(actor, answer, "list_periods")
            label = "Períodos"
        elif re.search(r"turma", text):
            data = self.call_tool(actor, answer, "list_classes")
            label = "Turmas"
        elif re.search(r"curso", text):
            data = self.call_tool(actor, answer, "list_courses")
            label = "Cursos"
        else:
            data = self.call_tool(actor, answer, "list_research_areas")
            label = "Áreas de pesquisa"
        if data is None:
            answer.answer = f"Não consegui listar {label.lower()}."
            return
        answer.data = {"catalog": data, "kind": label}
        lines = [f"{label} ({len(data)}):"]
        for item in data[:25]:
            if isinstance(item, dict):
                lines.append(f"  - {item.get('nome') or item.get('titulo') or item.get('name') or item}")
            else:
                lines.append(f"  - {item}")
        answer.answer = "\n".join(lines)

    def _rules(self, actor: Actor, message: str, answer: AgentAnswer) -> None:
        coordination = self.call_tool(
            actor,
            answer,
            "search_coordination_knowledge",
            query=message,
            number_of_documents=4,
        )
        course = self.call_tool(
            actor,
            answer,
            "search_course_rules",
            query=message,
            number_of_documents=4,
        )
        payload = coordination if coordination and coordination.get("hit") else course
        if not payload or not payload.get("hit"):
            answer.answer = (
                "Não encontrei essa regra nos documentos institucionais. "
                "Reformule ou consulte o regulamento na coordenação."
            )
            return
        answer.data = {"coordination": coordination, "course": course}
        answer.answer = self.format_knowledge_answer(
            payload, "O que está documentado para a coordenação:"
        )

    def _list_students(self, actor: Actor, message: str, answer: AgentAnswer) -> None:
        students = self.call_tool(actor, answer, "list_students")
        if students is None:
            answer.answer = "Não consegui listar os alunos."
            return
        answer.data = {"students": students}
        lines = [f"{len(students)} aluno(s):"]
        for s in students[:20]:
            extra = s.get("registration") or s.get("course") or ""
            lines.append(f"  - {s.get('name')} {f'· {extra}' if extra else ''}".rstrip())
        if len(students) > 20:
            lines.append(f"  ... e outros {len(students) - 20}.")
        answer.answer = "\n".join(lines)

    def _approve_assignment(self, actor: Actor, message: str, answer: AgentAnswer) -> None:
        pick = self._resolve_rank_pick(message)
        group_id = self._extract_id(message, ("grupo", "group")) or self._peek_group_id(message)
        if not group_id:
            group_id = self._resolve_group(actor, answer, message)
        professor_id = self._extract_id(message, ("professor", "orientador", "prof"))
        professor_name = None
        suggestion_id = None
        if pick:
            professor_id = professor_id or pick.professor_id
            professor_name = pick.professor_name
            suggestion_id = pick.suggestion_id
        if not professor_id:
            professor_id = self._resolve_professor(actor, answer, message)
        if not group_id or not professor_id:
            if not group_id and not professor_id:
                answer.answer = (
                    "Para aprovar preciso do par completo, por exemplo: "
                    "'aprove o professor P003 para o grupo G001'. "
                    "Eu não escolho o par por você — a decisão é sua."
                )
            elif not answer.answer:
                answer.answer = (
                    "Para aprovar preciso do par completo, por exemplo: "
                    "'aprove o professor P003 para o grupo G001'. "
                    "Eu não escolho o par por você — a decisão é sua."
                )
            return
        if not professor_name:
            professor_name = self._professor_name(actor, answer, professor_id)
        immediate = bool(re.search(r"\bconfirmo\b", message, re.I))
        if not immediate:
            pending = PendingConfirm(
                intent="APPROVE_ASSIGNMENT",
                group_id=group_id,
                group_title=getattr(self._session, "group_title", None) if self._session else None,
                professor_id=professor_id,
                professor_name=professor_name,
                suggestion_id=suggestion_id,
            )
            if self._session is not None:
                self._session.pending = pending
            label = pending.group_title or group_id
            answer.data = {
                "pending": pending,
                "group_id": group_id,
                "group_title": pending.group_title,
                "ui": {
                    "pendingConfirm": True,
                    "actions": [
                        {
                            "id": "confirm",
                            "label": "Confirmar alocação",
                            "prompt": "confirmo",
                            "kind": "confirm",
                        },
                        {
                            "id": "cancel",
                            "label": "Cancelar",
                            "prompt": "cancela",
                            "kind": "cancel",
                        },
                    ],
                },
            }
            who = professor_name or professor_id
            answer.answer = (
                f"Confirma alocar {who} no grupo “{label}”? "
                "Responda sim ou use os botões abaixo. Nada é persistido até você confirmar."
            )
            return
        self._execute_approval(
            actor,
            answer,
            group_id=group_id,
            professor_id=professor_id,
            suggestion_id=suggestion_id,
            message=message,
        )

    def _confirm_pending(self, actor: Actor, message: str, answer: AgentAnswer) -> None:
        pending = getattr(self._session, "pending", None) if self._session else None
        if pending is None:
            answer.answer = "Não há nenhuma alocação aguardando confirmação nesta conversa."
            return
        self._execute_approval(
            actor,
            answer,
            group_id=pending.group_id or "",
            professor_id=pending.professor_id or "",
            suggestion_id=pending.suggestion_id,
            message=message,
        )
        if self._session is not None:
            self._session.pending = None
            answer.data = {**(answer.data or {}), "clear_pending": True}

    def _cancel_pending(self, actor: Actor, message: str, answer: AgentAnswer) -> None:
        pending = getattr(self._session, "pending", None) if self._session else None
        if self._session is not None:
            self._session.pending = None
        answer.data = {"clear_pending": True, "ui": {"pendingConfirm": False}}
        if pending is None:
            answer.answer = "Nada para cancelar — nenhuma alocação estava pendente."
            return
        who = pending.professor_name or pending.professor_id
        answer.answer = f"Cancelei a alocação de {who} no grupo {pending.group_id}. Nada foi persistido."

    def _execute_approval(
        self,
        actor: Actor,
        answer: AgentAnswer,
        *,
        group_id: str,
        professor_id: str,
        suggestion_id: str | None,
        message: str,
    ) -> None:
        override = bool(re.search(r"\b(mesmo assim|acima do limite|override|for[çc]ar)\b", message, re.I))
        note = f"Aprovado via agente de coordenação por {actor.user_id}."
        if suggestion_id:
            payload = self.call_tool(
                actor,
                answer,
                "approve_backend_suggestion",
                suggestion_id=suggestion_id,
                note=note,
            )
        else:
            payload = self.call_tool(
                actor,
                answer,
                "approve_assignment",
                group_id=group_id,
                professor_id=professor_id,
                note=note,
                override_capacity=override,
            )
        if payload is None:
            answer.answer = (
                f"A aprovação do professor {professor_id} para o grupo {group_id} foi recusada "
                "pelos guardrails. Verifique as mensagens de erro acima."
            )
            return
        assignment = payload.get("assignment", {}) if isinstance(payload, dict) else {}
        answer.data = {
            **(payload if isinstance(payload, dict) else {"result": payload}),
            "group_id": group_id,
            "clear_pending": True,
            "ui": {"refreshGroupId": group_id, "refreshGroups": True},
        }
        lines = [
            f"Alocação registrada: grupo {group_id} → professor {professor_id}.",
            f"Estado: {assignment.get('state') or 'aprovada'}",
            f"Persistida no backend: {'sim' if (isinstance(payload, dict) and payload.get('persisted', True)) else 'não'}",
        ]
        if assignment.get("over_capacity"):
            lines.append("Atenção: alocação registrada ACIMA do limite institucional.")
        guardrails = payload.get("guardrail_results") or [] if isinstance(payload, dict) else []
        if guardrails:
            lines.append("\nGuardrails:")
            lines += [f"  - {g}" for g in guardrails]
        answer.answer = "\n".join(lines)

    def _reject_assignment(self, actor: Actor, message: str, answer: AgentAnswer) -> None:
        suggestion_id = self._extract_id(message, ("sugest", "suggestion", "match"))
        if not suggestion_id:
            answer.answer = (
                "Informe a sugestão a rejeitar, por exemplo: 'rejeite a sugestão S123'."
            )
            return
        payload = self.call_tool(
            actor,
            answer,
            "reject_backend_suggestion",
            suggestion_id=suggestion_id,
            note=f"Rejeitado via agente de coordenação por {actor.user_id}.",
        )
        if payload is None:
            answer.answer = f"Não consegui rejeitar a sugestão {suggestion_id}."
            return
        answer.data = payload
        answer.answer = f"Sugestão {suggestion_id} rejeitada e registrada na auditoria."

    def _audit(self, actor: Actor, message: str, answer: AgentAnswer) -> None:
        payload = self.call_tool(actor, answer, "get_audit_log", page=1, page_size=20)
        if payload is None:
            answer.answer = "Não consegui recuperar a auditoria."
            return
        answer.data = payload
        local = payload.get("local_entries") or []
        backend = payload.get("backend_entries") or []
        lines = [
            f"Registros de matching desta sessão: {payload.get('match_records', 0)} "
            "(inclui constraints, scores, pesos e versões por par grupo↔professor).",
            f"Entradas de auditoria locais: {len(local)}",
            f"Entradas de auditoria do backend: {len(backend)}",
        ]
        if payload.get("warning"):
            lines.append(f"\nAviso: {payload['warning']}")
        if local:
            lines.append("\nÚltimas ações locais:")
            lines += [
                f"  - {e['timestamp']} · {e['actor_role']} {e['actor_id']} · "
                f"{e['action']} em {e['entity']} {e.get('entity_id') or ''}"
                for e in local[-10:]
            ]
        answer.answer = "\n".join(lines)

    def _criteria(self, actor: Actor, message: str, answer: AgentAnswer) -> None:
        config = self.call_tool(actor, answer, "get_matching_config")
        knowledge = self.call_tool(
            actor,
            answer,
            "search_matching_knowledge",
            query="pesos e critérios do cálculo de compatibilidade",
            number_of_documents=4,
        )
        if config is None:
            answer.answer = "Não consegui recuperar a configuração do matching."
            return
        answer.data = {"config": config, "knowledge": knowledge}
        weights = config.get("weights", {})
        lines = [
            f"Perfil de pesos ativo: {config.get('weights_profile')} "
            f"(soma {config.get('weights_sum')})",
        ]
        lines += [f"  - {name}: {value:.2f}" for name, value in sorted(weights.items())]
        policy = config.get("policy", {})
        lines += [
            "",
            "Política determinística em vigor:",
            f"  - máximo de orientações por professor: {policy.get('max_orientations_per_professor')}",
            f"  - integrantes por grupo: {policy.get('min_group_members')} a "
            f"{policy.get('max_group_members')}",
            f"  - exige proposta submetida: {policy.get('require_submitted_proposal')}",
            f"  - exige mesmo curso: {policy.get('require_same_course')}",
            f"  - permite exceção de capacidade com aprovação: "
            f"{policy.get('allow_over_capacity_with_approval')}",
            "",
            "Funil de redução de contexto:",
            f"  - candidatos por busca vetorial: {config.get('candidate_pool')}",
            f"  - candidatos com score completo: {config.get('scoring_pool')}",
            f"  - candidatos com explicação por LLM: {config.get('explanation_pool')}",
            "",
            f"Versões: {config.get('versions')}",
        ]
        if knowledge and knowledge.get("hit"):
            lines += ["", "Metodologia documentada:", knowledge["context"]]
        if re.search(r"como (alocar|funciona|aprovar)", message, re.I):
            process = self.call_tool(
                actor,
                answer,
                "search_coordination_knowledge",
                query="como funciona a aprovação de uma sugestão de match",
                number_of_documents=3,
            )
            if process and process.get("hit"):
                lines += ["", "Como a coordenação decide:", process["context"]]
        answer.answer = "\n".join(lines)

    # ------------------------------------------------------------------ apoio

    _UUID_IN_PARENS = re.compile(
        r"\(id\s+([0-9a-fA-F]{8}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{12})\)"
    )
    _NUM_WORDS = {
        "um": 1,
        "uma": 1,
        "dois": 2,
        "duas": 2,
        "três": 3,
        "tres": 3,
        "quatro": 4,
        "cinco": 5,
        "seis": 6,
        "sete": 7,
        "oito": 8,
        "nove": 9,
        "dez": 10,
    }

    def _professor_name(self, actor: Actor, answer: AgentAnswer, professor_id: str | None) -> str | None:
        if not professor_id:
            return None
        professors = self.call_tool(actor, answer, "list_professors") or []
        for professor in professors:
            if professor.get("professor_id") == professor_id:
                return professor.get("name") or professor_id
        return professor_id

    def _peek_group_id(self, message: str) -> str | None:
        found = self._UUID_IN_PARENS.search(message)
        if found:
            return found.group(1)
        return self._extract_id(message, ("grupo", "group"))

    _GROUP_STOP = {
        "para", "com", "dos", "das", "pelo", "pela", "uma", "uns", "esse", "este",
        "tema", "temas", "lote", "grupo", "grupos", "match", "ranking", "gere", "gerar",
        "liste", "mostre", "mostra", "mostrar", "dados", "sobre", "desse", "desta", "deste",
        "faz", "fazer", "traga", "traz", "tras", "atual", "todos", "todas", "me",
        "aguardando", "orientacao", "orientação", "orientador",
    }

    @staticmethod
    def _fold_group_text(text: str) -> str:
        cleaned = re.sub(r"\[lote\]", " ", (text or "").lower())
        cleaned = re.sub(r"\.net\b", " dotnet net ", cleaned)
        cleaned = re.sub(r"[^a-zà-ú0-9\s]+", " ", cleaned)
        return re.sub(r"\s+", " ", cleaned).strip()

    @staticmethod
    def _tokens_close(left: str, right: str) -> bool:
        if left == right:
            return True
        if min(len(left), len(right)) < 6 or abs(len(left) - len(right)) > 2:
            return False
        if left.startswith(right) or right.startswith(left):
            return True
        distance = 0
        i = j = 0
        while i < len(left) and j < len(right):
            if left[i] == right[j]:
                i += 1
                j += 1
                continue
            distance += 1
            if distance > 2:
                return False
            if len(left) - i >= len(right) - j:
                i += 1
            else:
                j += 1
        return distance + (len(left) - i) + (len(right) - j) <= 2

    @classmethod
    def _token_in_haystack(cls, token: str, haystack_tokens: list[str]) -> bool:
        return any(cls._tokens_close(token, other) for other in haystack_tokens)

    @classmethod
    def _score_group_mention(cls, message: str, title: str, theme: str) -> int:
        haystack = cls._fold_group_text(message)
        title_n = cls._fold_group_text(title).strip()
        theme_n = cls._fold_group_text(theme).strip()
        if not title_n:
            return 0
        quoted = [cls._fold_group_text(q).strip() for q in re.findall(r"[“\"']([^”\"']{3,80})[”\"']", message)]
        if any(title_n in q or q in title_n for q in quoted if q):
            return 120
        if len(title_n) >= 8 and title_n in haystack:
            return 100 + min(len(title_n), 20)
        hay_tokens = haystack.split()
        tokens = [t for t in title_n.split() if len(t) >= 3 and t not in cls._GROUP_STOP]
        hits = [t for t in tokens if cls._token_in_haystack(t, hay_tokens)]
        if len(hits) >= 2:
            return 70 + sum(len(t) for t in hits[:4])
        if len(hits) == 1 and len(hits[0]) >= 8:
            return 50 + len(hits[0])
        nick = re.search(
            r"\b(?:a|o|grupo)\s+(?:de|da|do)\s+([a-záéíóú0-9.#]{2,24})\b",
            message,
            re.I,
        )
        if nick:
            token = cls._fold_group_text(nick.group(1)).strip()
            if token and (token in title_n.split() or token in theme_n.split() or token in title_n or token in theme_n):
                return 90 + min(len(token), 15)
        if len(hits) == 1 and len(hits[0]) >= 3 and hits[0] in title_n.split():
            return 45 + len(hits[0])
        if len(theme_n) >= 12 and theme_n in haystack:
            return 40
        return 0

    @classmethod
    def _pick_group(cls, groups: list[dict[str, Any]], message: str) -> dict[str, Any] | None:
        ranked: list[tuple[int, dict[str, Any]]] = []
        for group in groups:
            score = cls._score_group_mention(
                message, str(group.get("title") or ""), str(group.get("theme") or "")
            )
            if score:
                ranked.append((score, group))
        if ranked:
            ranked.sort(key=lambda item: item[0], reverse=True)
            if len(ranked) == 1 or ranked[0][0] > ranked[1][0]:
                return ranked[0][1]
        return cls._pick_unique_token(groups, message)

    @classmethod
    def _pick_unique_token(cls, groups: list[dict[str, Any]], message: str) -> dict[str, Any] | None:
        tokens = [
            token
            for token in cls._fold_group_text(message).split()
            if len(token) >= 3 and token not in cls._GROUP_STOP
        ]
        for token in tokens:
            hits = [
                group
                for group in groups
                if cls._token_in_haystack(
                    token,
                    cls._fold_group_text(str(group.get("title") or "")).split()
                    + cls._fold_group_text(str(group.get("theme") or "")).split(),
                )
            ]
            if len(hits) == 1:
                return hits[0]
        return None

    def _guess_group_id(self, actor: Actor, answer: AgentAnswer, message: str) -> str | None:
        """Resolve grupo pelo título sem exigir confirmação quando o palpite é único."""
        groups = self.call_tool(actor, answer, "list_groups") or []
        picked = self._pick_group(groups, message)
        return picked.get("group_id") if picked else None

    def _parse_theme_lead_request(
        self,
        message: str,
        *,
        group_id: str | None,
        catalog_areas: list[str],
        catalog_techs: list[str],
    ) -> dict[str, Any]:
        body = re.sub(r"^No grupo .+?\(id [^)]+\):\s*", "", message, flags=re.I).strip()
        core = re.split(
            r"\b(?:s[oó] que|s[oó] (?:quem|os)|com a restri|com restri|desde que|"
            r"mas (?:s[oó]|apenas)|filtrando|no m[aá]ximo|at[eé]\s+\d+)\b",
            body,
            flags=re.I,
        )[0].strip(" .,;:")
        top_n = 3
        numbered = re.search(
            r"\b(?:os|as)?\s*(\d{1,2})\s+(?:melhores?|leads?|professores?|orientadores?|candidatos?)\b",
            body,
            re.I,
        )
        top = re.search(r"\btop\s*-?\s*(\d{1,2})\b", body, re.I)
        if numbered:
            top_n = max(1, min(10, int(numbered.group(1))))
        elif top:
            top_n = max(1, min(10, int(top.group(1))))
        else:
            for word, value in self._NUM_WORDS.items():
                if re.search(rf"\b{word}\s+(?:melhores?|leads?|professores?|orientadores?|candidatos?)\b", body, re.I):
                    top_n = value
                    break
            if top_n == 3 and re.search(r"\b(desses|destes|os|as)\s+dois\b", body, re.I):
                top_n = 2

        use_group_theme = bool(
            re.search(r"\b(esse|este|deste|desse|o mesmo)\s+(tema|projeto|grupo)\b", body, re.I)
        )
        quoted = re.findall(r"[“\"']([^”\"']{3,160})[”\"']", body)
        theme = quoted[0].strip() if quoted else ""
        if not theme:
            anchored = re.search(
                r"(?:para|sobre|do tema|de tema|tema|combina(?:m)? com|match (?:para|de|com)|projeto(?: de| sobre)?)\s+"
                r"(?:esse|este|o|a)?\s*(.+)$",
                core,
                re.I | re.S,
            )
            if anchored:
                theme = anchored.group(1).strip()
        theme = re.sub(r"^(?:esse|este|o|a)\s+(?:tema|projeto|grupo)\b[:\s]*", "", theme, flags=re.I)
        theme = theme.strip(" .,;:")
        if use_group_theme and (
            len(theme) < 4 or theme.lower() in {"tema", "projeto", "grupo", "esse tema", "este tema"}
        ):
            theme = ""

        require_vacancy = bool(
            re.search(
                r"\b(com vaga|s[oó] (?:quem|os) (?:com |que )?t[eê]m vaga|dispon[ií]ve[il]s?|"
                r"aceitam orientar|vaga livre|que tenham vaga)\b",
                body,
                re.I,
            )
        )
        min_availability = None
        avail = re.search(
            r"\b(?:com\s+)?(\d{2,3})\s*(?:de\s+)?disponib|\bdisponib\w*\s*(?:de\s+|[=:]\s*)?(\d{2,3})\b",
            body,
            re.I,
        )
        if avail:
            min_availability = max(0, min(100, int(avail.group(1) or avail.group(2))))
            require_vacancy = True
        max_orientations = None
        load = re.search(
            r"\b(?:no m[aá]ximo|at[eé]|menos de|carga (?:menor|abaixo|at[eé])(?: de)?)\s+(\d+)\s+orienta",
            body,
            re.I,
        )
        if load:
            max_orientations = int(load.group(1))

        haystack = body.lower()
        required_technologies = [
            name for name in catalog_techs if len(name) >= 3 and name.lower() in haystack
        ]
        required_areas = [
            name for name in catalog_areas if len(name) >= 4 and name.lower() in haystack
        ]
        match_command = bool(re.search(r"\b(fa[cç]a|fazer|gere|gerar)\b.*\bmatch\b", body, re.I))
        if match_command and group_id and not quoted:
            use_group_theme = True
        if not theme and not use_group_theme and not match_command:
            leftover = re.sub(
                r"\b(me |liste |listar |mostre |os |as |tr[eê]s |dois |duas |um |uma |"
                r"melhores? |leads? |professores? |orientadores? |candidatos? |para |esse |"
                r"este |tema |top \d+\s*)\b",
                " ",
                body,
                flags=re.I,
            )
            leftover = re.sub(r"\s+", " ", leftover).strip(" .,;:")
            if len(leftover) >= 3:
                theme = leftover

        return {
            "theme": theme,
            "use_group_theme": use_group_theme or (bool(group_id) and not theme),
            "tool": {
                "theme": theme or "tema",
                "top_n": top_n,
                "group_id": group_id,
                "require_vacancy": require_vacancy,
                "required_technologies": required_technologies,
                "required_areas": required_areas,
                "max_orientations": max_orientations,
                "min_availability": min_availability,
            },
        }

    @staticmethod
    def _catalog_names(items: Any) -> list[str]:
        names: list[str] = []
        for item in items or []:
            if isinstance(item, str) and item.strip():
                names.append(item.strip())
            elif isinstance(item, dict):
                label = item.get("nome") or item.get("titulo") or item.get("name")
                if label:
                    names.append(str(label).strip())
        return names

    def _resolve_group(self, actor: Actor, answer: AgentAnswer, message: str) -> str | None:
        group_id = self._peek_group_id(message)
        if group_id:
            return group_id
        session = getattr(self, "_session", None)
        if session and session.group_id and session.refers_to_current_group(message):
            return session.group_id
        groups = self.call_tool(actor, answer, "list_groups") or []
        picked = self._pick_group(groups, message)
        if picked:
            if self._session is not None:
                self._session.group_id = picked.get("group_id")
                self._session.group_title = picked.get("title")
            return picked.get("group_id")
        waiting = [
            g for g in groups
            if not g.get("has_advisor")
            and re.search(r"em.?an[aá]lise|aguard|pendente|sem orientador", (g.get("status") or ""), re.I)
        ]
        if re.search(r"em an[aá]lise|ainda est[aá]|pendente|sem orientador", message, re.I):
            if len(waiting) == 1:
                return waiting[0]["group_id"]
            if waiting:
                answer.answer = (
                    "Há mais de um grupo em análise. Diga o nome, por exemplo: "
                    + ", ".join(g.get("title") for g in waiting[:5])
                )
                return None
        if session and session.group_id:
            return session.group_id
        answer.answer = (
            "Diga o nome do grupo, por exemplo: 'gere o ranking do Dashboard LGPD'."
        )
        return None

    def _resolve_rank_pick(self, message: str):
        session = getattr(self, "_session", None)
        if not session or not session.ranking:
            return None
        ordinals = (
            (1, r"\b(primeiro|1[oº°]?|#\s*1|top\s*-?\s*1)\b"),
            (2, r"\b(segundo|2[oº°]?|#\s*2)\b"),
            (3, r"\b(terceiro|3[oº°]?|#\s*3)\b"),
        )
        for index, pattern in ordinals:
            if re.search(pattern, message, re.I) and index <= len(session.ranking):
                return session.ranking[index - 1]
        return None

    def _resolve_professor(self, actor: Actor, answer: AgentAnswer, message: str) -> str | None:
        pick = self._resolve_rank_pick(message)
        if pick:
            return pick.professor_id
        professor_id = self._extract_id(message, ("professor", "orientador", "prof"))
        if professor_id:
            return professor_id
        session = getattr(self, "_session", None)
        if session and session.professor_id and re.search(r"\b(essa?|este|o mesmo|essa prof)\b", message, re.I):
            return session.professor_id
        professors = self.call_tool(actor, answer, "list_professors") or []
        haystack = self._person_key(message)
        hits = []
        for professor in professors:
            name = self._person_key(professor.get("name") or "")
            if len(name) >= 5 and name in haystack:
                hits.append(professor)
                continue
            tokens = [t for t in name.split() if len(t) >= 3]
            last = tokens[-1] if tokens else ""
            first = tokens[0] if tokens else ""
            if last and re.search(rf"\b{re.escape(last)}\b", haystack):
                hits.append(professor)
                continue
            if first and len(first) >= 3 and re.search(rf"\b{re.escape(first)}\b", haystack):
                hits.append(professor)
        # primeiro nome só conta se for o único hit
        uniq: list[dict[str, Any]] = []
        seen: set[str] = set()
        for professor in hits:
            pid = professor.get("professor_id")
            if pid in seen:
                continue
            seen.add(pid)
            uniq.append(professor)
        if len(uniq) == 1:
            return uniq[0].get("professor_id")
        if uniq:
            answer.answer = "Encontrei mais de um professor. Seja mais específico: " + ", ".join(
                p.get("name") for p in uniq[:6]
            )
            return None
        nick = re.search(r"\b(?:a|o)\s+(?:de|da|do)\s+([a-záéíóú0-9.#]{2,24})\b", message, re.I)
        if nick:
            token = self._person_key(nick.group(1))
            area_hits: list[dict[str, Any]] = []
            for professor in professors:
                areas = professor.get("research_areas") or professor.get("areas") or []
                blob_parts = [self._person_key(professor.get("name") or "")]
                for area in areas:
                    folded = self._person_key(str(area))
                    blob_parts.append(folded)
                    initials = "".join(word[0] for word in folded.split() if word)
                    if token and token == initials:
                        area_hits.append(professor)
                        break
                else:
                    blob = " ".join(blob_parts)
                    if token and re.search(rf"\b{re.escape(token)}\b", blob):
                        area_hits.append(professor)
            nick_uniq: list[dict[str, Any]] = []
            seen_nick: set[str] = set()
            for professor in area_hits:
                pid = professor.get("professor_id")
                if pid in seen_nick:
                    continue
                seen_nick.add(pid)
                nick_uniq.append(professor)
            if len(nick_uniq) == 1:
                return nick_uniq[0].get("professor_id")
        answer.answer = (
            "Diga o nome do professor, por exemplo: "
            "'me traga os dados sobre a Profa. Ana Souza'."
        )
        return None

    @staticmethod
    def _person_key(text: str) -> str:
        cleaned = re.sub(
            r"\b(profa?|professora?|orientadora?)\.?\s*",
            " ",
            text.lower(),
        )
        cleaned = re.sub(r"[^a-zà-ú\s]", " ", cleaned)
        return " ".join(cleaned.split())

    def _group_title(self, actor: Actor, answer: AgentAnswer, group_id: str) -> str:
        session = getattr(self, "_session", None)
        if session and session.group_id == group_id and session.group_title:
            return session.group_title
        groups = self.call_tool(actor, answer, "list_groups") or []
        for group in groups:
            if group.get("group_id") == group_id:
                title = str(group.get("title") or group_id)
                if session is not None:
                    session.group_id = group_id
                    session.group_title = title
                return title
        return group_id

    def _present_ranking(
        self,
        answer: AgentAnswer,
        group_id: str,
        title: str | None,
        suggestions: list[dict],
        *,
        generated: bool,
        with_justification: bool = False,
    ) -> None:
        answer.data = {
            "suggestions": suggestions,
            "generated": generated,
            "group_id": group_id,
            "group_title": title,
            "ui": {
                "refreshGroupId": group_id if generated else None,
                "actions": self._ranking_actions(suggestions, title),
            },
        }
        answer.answer = self._format_backend_ranking(
            group_id,
            suggestions,
            generated=generated,
            with_justification=with_justification,
            title=title,
        )

    @staticmethod
    def _ranking_actions(items: list[dict[str, Any]], title: str | None) -> list[dict[str, str]]:
        actions: list[dict[str, str]] = []
        for item in items[:3]:
            name = str(
                item.get("professorNome")
                or item.get("professor_name")
                or item.get("professor")
                or item.get("professor_id")
                or ""
            )
            if not name:
                continue
            first = name.replace("Prof.", "").replace("Profa.", "").strip().split()[0]
            target = title or "este grupo"
            actions.append(
                {
                    "id": f"alloc-{item.get('professorId') or item.get('professor_id') or first}",
                    "label": f"Alocar {first}",
                    "prompt": f"Aprove {name} para {target}",
                    "kind": "suggest",
                }
            )
        return actions

    def _parse_professor_filters(
        self,
        message: str,
        catalog_areas: list[str],
        catalog_techs: list[str],
    ) -> dict[str, Any]:
        haystack = message.lower()
        area = next((name for name in catalog_areas if len(name) >= 4 and name.lower() in haystack), None)
        tech = next((name for name in catalog_techs if len(name) >= 3 and name.lower() in haystack), None)
        busca = None
        named = re.search(
            r"\b(?:chamad[oa]|nome|professor[ae]?)\s+([a-záéíóúâêôãõ]{3,40})",
            message,
            re.I,
        )
        if named:
            busca = named.group(1)
        return {
            "require_vacancy": bool(re.search(r"\b(com vaga|dispon[ií]ve|aceitam orientar)\b", message, re.I)),
            "area": area,
            "technology": tech,
            "busca": busca,
        }

    @staticmethod
    def _apply_professor_filters(professors: list[dict[str, Any]], filters: dict[str, Any]) -> list[dict[str, Any]]:
        result = []
        for professor in professors:
            avail = professor.get("availability") or {}
            slots = avail.get("free_slots")
            if slots is None:
                slots = professor.get("free_slots")
            if filters.get("require_vacancy") and not (slots and slots > 0):
                continue
            blob = " ".join(
                [
                    str(professor.get("name") or ""),
                    " ".join(professor.get("research_areas") or professor.get("areas") or []),
                    " ".join(professor.get("technologies") or []),
                    " ".join(professor.get("keywords") or []),
                ]
            ).lower()
            if filters.get("area") and filters["area"].lower() not in blob:
                continue
            if filters.get("technology") and filters["technology"].lower() not in blob:
                continue
            if filters.get("busca") and filters["busca"].lower() not in blob:
                continue
            result.append(professor)
        return result

    @staticmethod
    def _format_backend_ranking(
        group_id: str,
        suggestions: list[dict],
        *,
        generated: bool = False,
        with_justification: bool = False,
        title: str | None = None,
    ) -> str:
        label = title or group_id
        header = "Ranking gerado" if generated else "Ranking atual"
        lines = [f"{header} de “{label}”:"]
        for item in suggestions[:8]:
            rank = item.get("ranking") or item.get("rank") or "?"
            name = item.get("professorNome") or item.get("professor") or item.get("professorId")
            score = item.get("score")
            status = item.get("status") or ""
            lines.append(f"  #{rank} · {name} · {score} · {status}")
            if with_justification and item.get("justificativaIa"):
                lines.append(f"     {item['justificativaIa']}")
        lines.append("Nada foi alocado. Use um botão abaixo para escolher o professor — a confirmação ainda é sua.")
        return "\n".join(lines)

    @staticmethod
    def _extract_id(message: str, keywords: tuple[str, ...]) -> str | None:
        return extract_identifier(message, keywords)
