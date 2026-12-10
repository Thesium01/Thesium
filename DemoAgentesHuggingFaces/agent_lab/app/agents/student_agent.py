"""Agent Aluno. Espec. §4.1 e §36 (fluxo conversacional do aluno).

DEVE: entender objetivo do grupo, estruturar perfil, interpretar tema, identificar
preferência técnico vs negócio, consultar regras acadêmicas, consultar recomendações,
explicar por que um professor foi recomendado, solicitar refinamento, informar
incompatibilidades, auxiliar na preparação da proposta.

NÃO DEVE: alterar disponibilidade de professor, aprovar alocação, ignorar regras
institucionais, acessar dados administrativos não autorizados, modificar ranking.
"""

from __future__ import annotations

import re
from typing import Any

from ..models.common import Actor, KnowledgeDomain, Role
from ..models.match import AgentAnswer
from ..rag.metadata import build_filters
from .base import AgentSpec, BaseAgent, IntentRule, extract_identifier
from .prompts import with_react

SYSTEM_PROMPT = with_react("""PAPEL
Você fala com um aluno ou com o grupo dele. Ajude no status do grupo, na proposta,
nas regras do TCC e no entendimento das recomendações de orientador.

LIMITE
Só dados deste aluno e deste grupo. Não aprove alocação, não altere professor e
não mude o ranking. Leads: rank_theme_leads ou get_backend_suggestions. O porquê
de um professor: explain_match. Regra do curso: search_course_rules, com a
consulta em forma afirmativa.

SAÍDA
Curta. Em recomendação, cite score, engine e as dimensões que mais pesaram.
Se vier degradado, diga.""")


class StudentAgent(BaseAgent):
    spec = AgentSpec(
        name="student_agent",
        role=Role.STUDENT,
        description=(
            "Representa o ponto de vista do aluno/grupo: status, proposta, regras de TCC e "
            "entendimento das recomendações de orientador."
        ),
        system_prompt=SYSTEM_PROMPT,
        prompt_version="3",
        forbidden=(
            "alterar disponibilidade de professor",
            "aprovar alocação",
            "modificar ranking",
            "acessar dados administrativos",
        ),
        intents=(
            IntentRule(
                "THEME_LEADS",
                (
                    r"\b(leads?|candidatos?)\b",
                    r"\b(melhores?|top)\b.*\b(professores?|orientadores?|leads?|candidatos?)\b",
                    r"\b(liste|listar|mostre)\b.*\b(melhor|melhores|top)\b",
                    r"\bcom (a )?(restri[cç][aã]o|restri[cç][oõ]es)\b",
                    r"\b(fa[cç]a|fazer|faz)\b.*\bmatch\b.*\b(considerando|apenas|somente|disponib|score)",
                    r"\bmaior score\b",
                ),
                0.91,
            ),
            IntentRule(
                "EXPLAIN_MATCH",
                (
                    r"\bpor\s*qu[eê]\b.*\b(recomend|indic|sugeri)",
                    r"\bexplic\w+\b.*\b(match|recomenda|orientador|professor)",
                    r"\bmotivo\b.*\b(recomenda|indica)",
                ),
                0.9,
            ),
            # Pedido de refinamento é avaliado ANTES de MATCH_PROFESSOR: as duas frases
            # mencionam "match"/"recomendação", e recalcular quando o aluno pediu revisão
            # seria ignorar o que ele disse.
            IntentRule(
                "REQUEST_REFINEMENT",
                (
                    r"\b(refin|recalcul)\w*\b",
                    r"\b(revis|outra|nova|outro)\w*\b.*\b(recomenda|match|sugest)",
                    r"\bn[aã]o\s+(gost|concord|acham)\w*\b",
                ),
                0.85,
            ),
            IntentRule(
                "MATCH_PROFESSOR",
                (
                    r"\b(qual|quais|que)\b.*\b(professor|orientador)\w*\b",
                    r"\b(combina|encaixa|aderente|compat[íi]vel)\b.*\b(projeto|tema|grupo)",
                    r"\b(recomenda|sugere|indica)\w*\b.*\b(orientador|professor)",
                    r"\bmatch\w*\b",
                ),
                0.88,
            ),
            IntentRule(
                "GROUP_STATUS",
                (
                    r"\b(status|situa[cç][aã]o|em que p[eé]|andamento)\b",
                    r"\b(meu|nosso)\s+grupo\b",
                    r"\bfalta\w*\b.*\b(fazer|entregar|enviar)",
                ),
                0.85,
            ),
            IntentRule(
                "PROPOSAL_HELP",
                (
                    r"\b(proposta|pr[eé].?projeto|pr[eé]-projeto)\b",
                    r"\b(problema|objetivo|resumo|justificativa)\b.*\b(escrev|prepar|melhor)",
                ),
                0.82,
            ),
            IntentRule(
                "COURSE_RULES",
                (
                    r"\b(regra|regulamento|prazo|calend[aá]rio|norma|crit[eé]rio|abnt)\w*\b",
                    r"\b(posso|permitid|obrigat[oó]ri)\w*\b",
                    r"\bquantos?\s+(integrantes|alunos|membros)\b",
                ),
                0.8,
            ),
            IntentRule(
                "UPDATE_PROFILE",
                (
                    r"\b(atualiz|alter|mud|corrig)\w*\b.*\b(perfil|interesse|tecnologia|matr[íi]cula)",
                    r"\b(meus?|minhas?)\s+(interesses?|tecnologias?)\b.*\b(s[aã]o|:)",
                ),
                0.8,
            ),
            IntentRule("PROFILE", (r"\b(meu perfil|meus dados|minha matr[íi]cula)\b",), 0.8),
        ),
    )

    def register_handlers(self) -> None:
        self._handlers = {
            "GROUP_STATUS": self._group_status,
            "THEME_LEADS": self._theme_leads,
            "MATCH_PROFESSOR": self._match_professor,
            "EXPLAIN_MATCH": self._explain_match,
            "REQUEST_REFINEMENT": self._request_refinement,
            "PROPOSAL_HELP": self._proposal_help,
            "COURSE_RULES": self._course_rules,
            "PROFILE": self._profile,
            "UPDATE_PROFILE": self._update_profile,
        }

    # ------------------------------------------------------------- utilitários

    def _resolve_group_id(self, actor: Actor, answer: AgentAnswer, message: str) -> str | None:
        """Grupo mencionado na mensagem > claim do ator > lookup na fonte."""
        explicit = extract_identifier(message, ("grupo", "group"))
        if explicit:
            return explicit
        if actor.group_ids:
            return actor.group_ids[0]
        group = self.call_tool(actor, answer, "get_my_group")
        return group.get("group_id") if group else None

    def _student_context(self, actor: Actor, answer: AgentAnswer, group_id: str | None):
        from ..skills.student_profile import StudentContextInput, StudentProfileSkill

        skill = StudentProfileSkill(self.context, self.registry)
        outcome = skill.run(
            actor, StudentContextInput(student_id=actor.student_id, group_id=group_id)
        )
        answer.used_tools.extend(outcome.used_tools)
        answer.errors.extend(outcome.errors)
        answer.guardrail_results.extend(f"SKILL: {w}" for w in outcome.warnings)
        return outcome.output

    # ---------------------------------------------------------------- handlers

    def _theme_leads(self, actor: Actor, message: str, answer: AgentAnswer) -> None:
        from .coordinator_agent import CoordinatorAgent

        CoordinatorAgent(self.context, self.registry)._theme_leads(actor, message, answer)

    def _group_status(self, actor: Actor, message: str, answer: AgentAnswer) -> None:
        group_id = self._resolve_group_id(actor, answer, message)
        context = self._student_context(actor, answer, group_id)
        if context is None or context.group is None:
            answer.answer = (
                "Não consegui localizar seu grupo de TCC. Verifique se você já foi vinculado "
                "a um grupo na plataforma."
            )
            return

        group = context.group
        readiness = context.readiness
        lines = [
            f"Grupo: {group.title}",
            f"Tema: {group.theme}",
            f"Status: {group.status}",
            f"Integrantes: {len(group.member_ids)}",
            f"Orientador: {'definido' if group.has_advisor else 'ainda não definido'}",
        ]
        if context.project:
            lines.append(
                f"Proposta: {context.project.title} "
                f"(v{context.project.version}, status {context.project.status})"
            )
        else:
            lines.append("Proposta: nenhuma cadastrada")

        if readiness.get("ready"):
            lines.append("\nO grupo está apto a receber recomendações de orientador.")
        else:
            lines.append("\nPendências antes do matching:")
            lines.extend(f"  - {item}" for item in readiness.get("blockers", []))

        answer.answer = "\n".join(lines)
        answer.data = {
            "group": group.model_dump(mode="json"),
            "readiness": readiness,
            "project": context.project.model_dump(mode="json") if context.project else None,
        }
        self.add_evidence(answer, context.rules_evidence[:2])

    def _match_professor(self, actor: Actor, message: str, answer: AgentAnswer) -> None:
        group_id = self._resolve_group_id(actor, answer, message)
        if group_id is None:
            answer.answer = "Preciso identificar seu grupo antes de calcular as recomendações."
            return

        answer.required_tools = ["get_group_profile", "get_active_project", "run_matching"]
        payload = self.call_tool(actor, answer, "run_matching", group_id=group_id, top_n=5)
        if payload is None:
            context = self._student_context(actor, answer, group_id)
            blockers = (context.readiness.get("blockers") if context else None) or []
            answer.answer = (
                "Não foi possível calcular as recomendações agora."
                + ("\nPendências identificadas:\n" + "\n".join(f"  - {b}" for b in blockers)
                   if blockers else "")
            )
            return

        answer.data = payload
        header = (
            f"Encontrei {len(payload.get('recommendations', []))} orientador(es) compatível(is) "
            f"entre {payload.get('eligible_count', 0)} elegível(is):"
        )
        answer.answer = f"{header}\n{self.format_recommendations(payload)}"
        if payload.get("rejected_count"):
            answer.answer += (
                f"\n\n{payload['rejected_count']} professor(es) foram descartados por restrições "
                "obrigatórias (disponibilidade, capacidade, curso ou impedimento). "
                "Pergunte sobre um professor específico para ver o motivo."
            )

    def _explain_match(self, actor: Actor, message: str, answer: AgentAnswer) -> None:
        group_id = self._resolve_group_id(actor, answer, message)
        if group_id is None:
            answer.answer = "Preciso identificar seu grupo para explicar a recomendação."
            return

        results = self.call_tool(actor, answer, "get_matching_results", group_id=group_id)
        if results is None:
            results = self.call_tool(actor, answer, "run_matching", group_id=group_id, top_n=5)
        if results is None:
            answer.answer = "Não há um matching calculado para explicar."
            return

        recommendations = results.get("recommendations") or []
        professor_id = self._extract_professor(message, recommendations)
        if professor_id is None:
            answer.answer = (
                "Sobre qual professor você quer saber? As recomendações atuais são:\n"
                + self.format_recommendations(results, limit=5)
            )
            answer.data = results
            return

        explanation = self.call_tool(
            actor, answer, "explain_match", group_id=group_id, professor_id=professor_id
        )
        if explanation is None:
            answer.answer = "Não consegui recuperar a explicação dessa recomendação."
            return

        answer.data = explanation
        if not explanation.get("recommended"):
            answer.answer = explanation.get("answer") or (
                "Este professor não foi recomendado por restrições obrigatórias."
            )
            return

        contributions = explanation.get("dimension_contributions") or []
        lines = [
            f"{explanation.get('professor_name') or professor_id} ficou em "
            f"{explanation.get('rank')}º lugar com score {explanation.get('score', 0):.2f}.",
            "",
            "Dimensões que mais contribuíram:",
        ]
        lines += [
            f"  - {item['label']}: score {item['score']:.2f} "
            f"→ contribuiu {item['contribution']:.3f} do total"
            for item in contributions[:4]
        ]
        if explanation.get("explanation"):
            lines += ["", explanation["explanation"]]
        above = explanation.get("ranked_above") or []
        if above:
            lines += [
                "",
                "Ficaram acima no ranking: "
                + ", ".join(f"{a['professor_id']} ({a['score']:.2f})" for a in above),
            ]
        answer.answer = "\n".join(lines)

    def _request_refinement(self, actor: Actor, message: str, answer: AgentAnswer) -> None:
        group_id = self._resolve_group_id(actor, answer, message)
        if group_id is None:
            answer.answer = "Preciso identificar seu grupo para registrar o pedido."
            return
        reason = message if len(message) >= 10 else f"Pedido de refinamento: {message}"
        payload = self.call_tool(
            actor, answer, "request_match_refinement", group_id=group_id, reason=reason
        )
        if payload is None:
            answer.answer = "Não consegui registrar o pedido de refinamento."
            return
        answer.data = payload
        answer.answer = (
            "Pedido de refinamento registrado. Ele fica na trilha de auditoria do grupo para a "
            "coordenação avaliar. Observação importante: eu não altero o ranking — apenas "
            "registro a solicitação.\n\n"
            f"{payload.get('note', '')}"
        )

    def _proposal_help(self, actor: Actor, message: str, answer: AgentAnswer) -> None:
        group_id = self._resolve_group_id(actor, answer, message)
        context = self._student_context(actor, answer, group_id)
        if context is None:
            answer.answer = "Não consegui carregar o contexto do seu grupo."
            return

        filters = build_filters(
            actor.access_level, domain=KnowledgeDomain.STUDENT, course_id=actor.course_id
        )
        retrieval = self.context.retriever.multi_step(
            [
                "estrutura obrigatória da proposta de TCC",
                "critérios de avaliação da proposta",
                "prazo de submissão da proposta",
            ],
            filters,
            top_k=5,
        )
        answer.used_tools.append("search_student_knowledge")
        evidence = self.context.retriever.to_evidence(retrieval)
        self.add_evidence(answer, evidence)

        lines: list[str] = []
        if context.project is None:
            lines.append("Seu grupo ainda não tem proposta cadastrada.")
        else:
            project = context.project
            lines.append(f"Proposta atual: {project.title} (v{project.version}, {project.status}).")
            gaps: list[str] = []
            if not project.problem.strip():
                gaps.append("problema de pesquisa não descrito")
            if not project.objective.strip():
                gaps.append("objetivo não descrito")
            if not project.abstract.strip():
                gaps.append("resumo não descrito")
            if not project.technologies:
                gaps.append("nenhuma tecnologia informada (prejudica o score técnico)")
            if not project.main_area:
                gaps.append("área principal não definida")
            if gaps:
                lines.append("Lacunas a corrigir: " + "; ".join(gaps) + ".")
            else:
                lines.append("Os campos obrigatórios da proposta estão preenchidos.")

        if evidence:
            lines += ["", "Regras aplicáveis (fonte institucional):"]
            lines += [f"  - {e.source}" for e in evidence[:4]]
        else:
            lines.append(
                "Não encontrei regras específicas na base de conhecimento para fundamentar "
                "orientações de formato."
            )
        answer.answer = "\n".join(lines)
        answer.data = {
            "project": context.project.model_dump(mode="json") if context.project else None,
            "readiness": context.readiness,
        }

    def _course_rules(self, actor: Actor, message: str, answer: AgentAnswer) -> None:
        payload = self.call_tool(
            actor, answer, "search_course_rules", query=message, number_of_documents=5
        )
        if payload is None:
            answer.answer = "Não consegui consultar a base de regras agora."
            return

        # Self-query: se não achou, reformula em forma afirmativa e tenta de novo (Agentic RAG).
        if not payload.get("hit"):
            reformulated = self.context.retriever.normalize_query(message)
            payload = self.call_tool(
                actor,
                answer,
                "search_knowledge",
                query=reformulated,
                number_of_documents=7,
            )

        if not payload or not payload.get("hit"):
            answer.answer = (
                "Não encontrei essa informação nos documentos institucionais disponíveis. "
                "Recomendo confirmar com a coordenação — não vou arriscar uma resposta sem fonte."
            )
            return

        answer.data = payload
        answer.answer = self.format_knowledge_answer(
            payload, "Com base nos documentos institucionais:"
        )

    def _profile(self, actor: Actor, message: str, answer: AgentAnswer) -> None:
        context = self._student_context(actor, answer, None)
        if context is None or context.student is None:
            answer.answer = "Não consegui carregar seu perfil."
            return
        student = context.student
        answer.data = {"student": student.model_dump(mode="json")}
        answer.answer = "\n".join(
            [
                f"Nome: {student.name}",
                f"Matrícula: {student.registration or 'não informada'}",
                f"Curso: {student.course or 'não informado'}",
                f"Turma: {student.class_group or 'não informada'}",
                f"Interesses: {', '.join(student.interests) or 'não informados'}",
                f"Tecnologias: {', '.join(student.technologies) or 'não informadas'}",
                f"Preferência técnica: {student.technical_preference:.2f} | "
                f"negócio: {student.business_preference:.2f}",
            ]
        )

    def _update_profile(self, actor: Actor, message: str, answer: AgentAnswer) -> None:
        """Extração determinística de listas simples; nada é inferido pelo LLM."""
        if not actor.student_id:
            answer.answer = "Não consegui identificar seu cadastro de aluno."
            return

        updates: dict[str, Any] = {}
        interests = re.search(r"interesses?\s*(?:s[aã]o|:)\s*([^.;]+)", message, re.I)
        if interests:
            updates["interests"] = [t.strip() for t in re.split(r",| e ", interests.group(1)) if t.strip()]
        technologies = re.search(r"tecnologias?\s*(?:s[aã]o|:)\s*([^.;]+)", message, re.I)
        if technologies:
            updates["technologies"] = [
                t.strip() for t in re.split(r",| e ", technologies.group(1)) if t.strip()
            ]

        if not updates:
            answer.answer = (
                "Diga exatamente o que atualizar, por exemplo: "
                "'meus interesses são machine learning, dados' ou "
                "'minhas tecnologias são Python, FastAPI'."
            )
            return

        payload = self.call_tool(
            actor, answer, "update_student_profile", student_id=actor.student_id, **updates
        )
        if payload is None:
            answer.answer = "Não consegui atualizar seu perfil."
            return
        answer.data = {"student": payload}
        answer.answer = f"Perfil atualizado: {', '.join(sorted(updates))}."

    @staticmethod
    def _extract_professor(message: str, recommendations: list[dict[str, Any]]) -> str | None:
        """Casa nome ou id do professor mencionado, ou aceita 'o primeiro'/'o top 1'."""
        lowered = message.lower()
        for item in recommendations:
            name = (item.get("professor_name") or "").lower()
            if name and any(part in lowered for part in name.split() if len(part) > 3):
                return item.get("professor_id")
            if (item.get("professor_id") or "").lower() in lowered:
                return item.get("professor_id")
        if re.search(r"\b(primeir\w+|melhor|top\s*1|1[ºo])\b", lowered) and recommendations:
            return recommendations[0].get("professor_id")
        return None
