"""Agent Professor Orientador. Espec. §4.2 e §37 (fluxo conversacional do professor).

DEVE: consultar perfil, áreas de interesse, disponibilidade, orientações atuais; analisar
propostas compatíveis; explicar por que um grupo é compatível; informar preferências;
sinalizar capacidade; receber recomendações de grupos; consultar regras de orientação.

NÃO DEVE: alterar dados críticos sem autorização, manipular ranking, acessar dados de
outros professores além do permitido, burlar regras institucionais.
"""

from __future__ import annotations

import re
from typing import Any

from ..models.common import Actor, Role
from ..models.match import AgentAnswer
from .base import AgentSpec, BaseAgent, IntentRule
from .prompts import with_react

SYSTEM_PROMPT = with_react("""PAPEL
Você fala com um professor orientador. Mostre o perfil dele, as vagas, as
orientações atuais, os grupos mais aderentes e as regras de orientação.

LIMITE
Não aprove alocação e não altere o ranking. Disponibilidade e orientações
atuais são deste professor. De outro professor, só o que get_professor_profile
devolver. Grupos aderentes: get_candidate_groups. Regra de orientação:
search_professor_knowledge, com a consulta em forma afirmativa.

SAÍDA
Curta. Em grupo candidato, cite score, engine e as dimensões de maior aderência.
Se vier degradado, diga.""")


class ProfessorAgent(BaseAgent):
    spec = AgentSpec(
        name="professor_agent",
        role=Role.PROFESSOR,
        description=(
            "Representa o ponto de vista do professor: perfil, disponibilidade, capacidade, "
            "grupos candidatos e regras de orientação."
        ),
        system_prompt=SYSTEM_PROMPT,
        prompt_version="3",
        forbidden=(
            "manipular ranking",
            "aprovar alocação",
            "acessar dados de outros professores",
            "burlar regras institucionais",
        ),
        # A ordem é a prioridade. As frases deste domínio se sobrepõem muito ("grupo",
        # "orientação", "limite"), então as intenções mais específicas vêm primeiro:
        # explicação antes de listagem, orientações atuais antes de candidatos, e pergunta
        # sobre regra antes de pergunta sobre a própria disponibilidade.
        intents=(
            IntentRule(
                "EXPLAIN_GROUP_MATCH",
                (
                    r"\bpor\s*qu[eê]\b.*\b(grupo|projeto|compat|ader)",
                    r"\bexplic\w+\b.*\b(grupo|projeto|ader[eê]ncia|compatibilidade)",
                    r"\bo\s+que\b.*\b(aproxima|conecta)\b",
                ),
                0.92,
            ),
            IntentRule(
                "ORIENTATION_RULES",
                (
                    r"\b(regra|regulamento|norma|procedimento|pol[íi]tica)\w*\b",
                    r"\blimite\b.*\borienta",
                    r"\bquantas?\b.*\borienta\w*\b.*\b(permitid|m[aá]ximo|limite)",
                    r"\b(obrigat|devo|responsabilidade)\w*\b",
                ),
                0.9,
            ),
            IntentRule(
                "CURRENT_ORIENTATIONS",
                (
                    r"\b(oriento|orientando)\b",
                    # Possessivo adjacente, senão "minha disponibilidade e quantas
                    # orientações posso assumir" cairia aqui em vez de AVAILABILITY.
                    r"\b(minhas|meus)\s+orienta[cç][oõ]es\b",
                    r"\bgrupos?\b.*\b(sob minha|que eu oriento|meus)",
                ),
                0.89,
            ),
            IntentRule(
                "CANDIDATE_GROUPS",
                (
                    r"\b(quais|que)\b.*\bgrupos?\b",
                    r"\bgrupos?\b.*\b(ader|compat[íi]v|combin|encaix|perfil)",
                    r"\b(candidat|sugest)\w*\b.*\bgrupos?\b",
                ),
                0.88,
            ),
            IntentRule(
                "AVAILABILITY",
                (
                    r"\b(disponibilidade|vagas?|capacidade)\b",
                    r"\bquantas?\s+orienta\w*\b",
                    r"\b(posso|consigo)\b.*\b(aceitar|orientar|assumir|pegar)\b",
                ),
                0.87,
            ),
            IntentRule(
                "UPDATE_PREFERENCES",
                (
                    r"\b(atualiz|alter|mud|registr|defin)\w*\b.*\b(prefer|interesse|palavra|metodolog|biografia)",
                    r"\b(n[aã]o\s+)?(aceito|aceitar)\b.*\borienta",
                    r"\bprefiro\b",
                ),
                0.85,
            ),
            IntentRule("PROFILE", (r"\b(meu perfil|meus dados|minhas [aá]reas)\b",), 0.8),
        ),
    )

    def register_handlers(self) -> None:
        self._handlers = {
            "PROFILE": self._profile,
            "AVAILABILITY": self._availability,
            "CURRENT_ORIENTATIONS": self._current_orientations,
            "CANDIDATE_GROUPS": self._candidate_groups,
            "EXPLAIN_GROUP_MATCH": self._explain_group_match,
            "UPDATE_PREFERENCES": self._update_preferences,
            "ORIENTATION_RULES": self._orientation_rules,
        }

    # ------------------------------------------------------------- utilitários

    def _professor_context(self, actor: Actor, answer: AgentAnswer):
        from ..skills.student_profile import ProfessorContextInput, ProfessorProfileSkill

        skill = ProfessorProfileSkill(self.context, self.registry)
        outcome = skill.run(actor, ProfessorContextInput(professor_id=actor.professor_id))
        answer.used_tools.extend(outcome.used_tools)
        answer.errors.extend(outcome.errors)
        answer.guardrail_results.extend(f"SKILL: {w}" for w in outcome.warnings)
        return outcome.output

    # ---------------------------------------------------------------- handlers

    def _profile(self, actor: Actor, message: str, answer: AgentAnswer) -> None:
        context = self._professor_context(actor, answer)
        if context is None or context.professor is None:
            answer.answer = "Não consegui carregar seu perfil de orientador."
            return
        professor = context.professor
        answer.data = {"professor": professor.model_dump(mode="json")}
        answer.answer = "\n".join(
            [
                f"Nome: {professor.name}",
                f"Áreas de pesquisa: {', '.join(professor.research_areas) or 'não informadas'}",
                f"Tecnologias: {', '.join(professor.technologies) or 'não informadas'}",
                f"Palavras-chave: {', '.join(professor.keywords) or 'não informadas'}",
                f"Metodologias: {', '.join(professor.methodologies) or 'não informadas'}",
                f"Orientação técnica: {professor.technical_orientation:.2f} | "
                f"negócio: {professor.business_orientation:.2f}",
                f"Biografia: {professor.biography or 'não informada'}",
            ]
        )

    def _availability(self, actor: Actor, message: str, answer: AgentAnswer) -> None:
        context = self._professor_context(actor, answer)
        if context is None:
            answer.answer = "Não consegui carregar sua disponibilidade."
            return
        signal = context.capacity_signal
        availability = context.availability
        lines = [
            f"Vagas livres: {signal.get('free_slots', 0)}",
            f"Orientações em andamento: {signal.get('current_orientations', 0)}",
            f"Limite institucional: {signal.get('institutional_limit', '?')}",
            f"Aceita novas orientações: "
            f"{'sim' if availability.get('accepts_orientation', True) else 'não'}",
        ]
        if signal.get("at_institutional_limit"):
            lines.append(
                "\nVocê está no limite institucional de orientações. Novas alocações exigiriam "
                "autorização expressa da coordenação."
            )
        elif signal.get("can_accept_more"):
            lines.append("\nVocê pode receber novos grupos neste período.")
        else:
            lines.append(
                "\nVocê não está elegível a novos grupos agora (sem vaga ou não aceitando "
                "orientação)."
            )
        answer.answer = "\n".join(lines)
        answer.data = {"availability": availability, "capacity_signal": signal}
        self.add_evidence(answer, context.rules_evidence[:2])

    def _current_orientations(self, actor: Actor, message: str, answer: AgentAnswer) -> None:
        context = self._professor_context(actor, answer)
        if context is None:
            answer.answer = "Não consegui carregar suas orientações."
            return
        orientations = context.current_orientations
        if not orientations:
            answer.answer = "Você não possui grupos sob sua orientação neste momento."
            answer.data = {"current_orientations": []}
            return
        lines = [f"Você orienta {len(orientations)} grupo(s):"]
        lines += [
            f"  - {item.get('title')} (status {item.get('status')}, "
            f"{item.get('members')} integrante(s))"
            for item in orientations
        ]
        answer.answer = "\n".join(lines)
        answer.data = {"current_orientations": orientations}

    def _candidate_groups(self, actor: Actor, message: str, answer: AgentAnswer) -> None:
        answer.required_tools = ["get_professor_availability", "get_candidate_groups"]
        payload = self.call_tool(
            actor, answer, "get_candidate_groups", professor_id=actor.professor_id, top_n=5
        )
        if payload is None:
            answer.answer = "Não consegui calcular os grupos candidatos agora."
            return

        answer.data = payload
        candidates = payload.get("candidates") or []
        signal = payload.get("capacity_signal") or {}

        if not candidates:
            ineligible = payload.get("ineligible_groups") or []
            lines = ["Nenhum grupo candidato compatível no momento."]
            if signal.get("capacity_reached"):
                lines.append("Motivo principal: você está sem vagas disponíveis.")
            elif not signal.get("accepts_orientation", True):
                lines.append("Motivo principal: seu perfil está marcado como não aceitando orientação.")
            if ineligible:
                lines.append(f"\n{len(ineligible)} grupo(s) foram descartados por restrições:")
                lines += [
                    f"  - {item['title']}: {'; '.join(item['reasons'])}" for item in ineligible[:5]
                ]
            answer.answer = "\n".join(lines)
            return

        lines = [f"{len(candidates)} grupo(s) com maior aderência ao seu perfil:"]
        for item in candidates:
            detail = self._top_dimensions(item.get("scores", {}))
            lines.append(
                f"{item.get('rank')}. {item.get('title')} — score {item.get('score', 0):.2f}"
                + (f" ({detail})" if detail else "")
            )
            lines.append(f"   Tema: {item.get('theme')}")
        lines.append(
            f"\nSua capacidade: {signal.get('free_slots', 0)} vaga(s) livre(s), "
            f"{signal.get('current_orientations', 0)} orientação(ões) em andamento."
        )
        lines.append(
            "Observação: esta é uma análise de aderência. A alocação é decidida pela coordenação."
        )
        answer.answer = "\n".join(lines)

    def _explain_group_match(self, actor: Actor, message: str, answer: AgentAnswer) -> None:
        payload = self.call_tool(
            actor, answer, "get_candidate_groups", professor_id=actor.professor_id, top_n=10
        )
        if payload is None:
            answer.answer = "Não consegui recuperar a análise de aderência."
            return

        candidates = payload.get("candidates") or []
        target = self._extract_group(message, candidates)
        if target is None:
            answer.answer = (
                "Sobre qual grupo você quer a explicação? Candidatos atuais:\n"
                + "\n".join(
                    f"  - {c.get('title')} (score {c.get('score', 0):.2f})" for c in candidates[:5]
                )
            )
            answer.data = payload
            return

        from ..matching.ranking import DIMENSION_LABELS, DIMENSION_TO_WEIGHT

        scores = target.get("scores", {})
        weights = self.context.weights
        ordered = sorted(
            (
                (dimension, scores.get(dimension, 0.0), weights.get(key) * scores.get(dimension, 0.0))
                for dimension, key in DIMENSION_TO_WEIGHT.items()
                if weights.get(key) > 0
            ),
            key=lambda triple: triple[2],
            reverse=True,
        )
        lines = [
            f"Grupo: {target.get('title')}",
            f"Tema: {target.get('theme')}",
            f"Score de aderência: {target.get('score', 0):.2f}",
            "",
            "Dimensões que pesam no score (score → contribuição):",
        ]
        lines += [
            f"  - {DIMENSION_LABELS.get(dimension, dimension)}: "
            f"{value:.2f} → {contribution:.3f}"
            for dimension, value, contribution in ordered
        ]
        weak = [
            f"{DIMENSION_LABELS.get(dimension, dimension)} ({value:.2f})"
            for dimension, value, _ in ordered
            if value < 0.35
        ]
        if weak:
            lines += ["", "Pontos de menor aderência: " + ", ".join(weak) + "."]
        lines += [
            "",
            "Os números vêm de comparação semântica entre o tema/proposta do grupo e seu "
            "perfil cadastrado, mais fatores determinísticos de área, experiência e carga.",
        ]
        answer.answer = "\n".join(lines)
        answer.data = {"group": target}

    def _update_preferences(self, actor: Actor, message: str, answer: AgentAnswer) -> None:
        if not actor.professor_id:
            answer.answer = "Não consegui identificar seu cadastro de professor."
            return

        updates: dict[str, Any] = {}
        keywords = re.search(r"palavras?.chave\s*(?:s[aã]o|:)\s*([^.;]+)", message, re.I)
        if keywords:
            updates["keywords"] = self._split(keywords.group(1))
        interests = re.search(r"interesses?\s*(?:s[aã]o|:)\s*([^.;]+)", message, re.I)
        if interests:
            updates["interests"] = self._split(interests.group(1))
        methodologies = re.search(r"metodologias?\s*(?:s[aã]o|:)\s*([^.;]+)", message, re.I)
        if methodologies:
            updates["methodologies"] = self._split(methodologies.group(1))
        project_types = re.search(
            r"(?:tipos? de projetos?|prefiro (?:projetos?|trabalhos?))\s*(?:s[aã]o|:)?\s*([^.;]+)",
            message,
            re.I,
        )
        if project_types:
            updates["preferred_project_types"] = self._split(project_types.group(1))
        if re.search(r"\bn[aã]o\s+(?:aceito|quero|vou)\b.*orienta", message, re.I):
            updates["accepts_orientation"] = False
        elif re.search(r"\b(volto a|passo a|quero|aceito)\b.*orienta", message, re.I):
            updates["accepts_orientation"] = True

        if not updates:
            answer.answer = (
                "Diga exatamente o que registrar, por exemplo: "
                "'minhas palavras-chave são machine learning, dados', "
                "'minhas metodologias são design science, survey' ou "
                "'não aceito orientação neste período'."
            )
            return

        payload = self.call_tool(
            actor,
            answer,
            "update_professor_preferences",
            professor_id=actor.professor_id,
            **updates,
        )
        if payload is None:
            answer.answer = "Não consegui atualizar suas preferências."
            return
        answer.data = {"professor": payload}
        answer.answer = (
            f"Preferências atualizadas: {', '.join(sorted(updates))}. "
            "Os rankings em cache foram invalidados e serão recalculados na próxima consulta."
        )

    def _orientation_rules(self, actor: Actor, message: str, answer: AgentAnswer) -> None:
        payload = self.call_tool(
            actor, answer, "search_professor_knowledge", query=message, number_of_documents=5
        )
        if not payload or not payload.get("hit"):
            payload = self.call_tool(
                actor,
                answer,
                "search_knowledge",
                query=self.context.retriever.normalize_query(message),
                number_of_documents=7,
            )
        if not payload or not payload.get("hit"):
            answer.answer = (
                "Não encontrei essa regra nos documentos disponíveis. Confirme com a "
                "coordenação — não vou responder sem fonte."
            )
            return
        answer.data = payload
        answer.answer = self.format_knowledge_answer(
            payload, "Com base nas regras de orientação:"
        )

    # ------------------------------------------------------------------ apoio

    def _top_dimensions(self, scores: dict[str, Any], limit: int = 3) -> str:
        """Dimensões de maior contribuição (score × peso), com rótulo em português."""
        from ..matching.ranking import DIMENSION_LABELS, DIMENSION_TO_WEIGHT

        weights = self.context.weights
        ranked = sorted(
            (
                (dimension, scores.get(dimension, 0.0), weights.get(key) * scores.get(dimension, 0.0))
                for dimension, key in DIMENSION_TO_WEIGHT.items()
                if weights.get(key) > 0
            ),
            key=lambda triple: triple[2],
            reverse=True,
        )
        return ", ".join(
            f"{DIMENSION_LABELS.get(dimension, dimension)} {value:.2f}"
            for dimension, value, contribution in ranked[:limit]
            if contribution > 0
        )

    @staticmethod
    def _split(raw: str) -> list[str]:
        return [item.strip() for item in re.split(r",| e ", raw) if item.strip()]

    @staticmethod
    def _extract_group(message: str, candidates: list[dict[str, Any]]) -> dict[str, Any] | None:
        lowered = message.lower()
        for item in candidates:
            title = (item.get("title") or "").lower()
            if title and any(word in lowered for word in title.split() if len(word) > 4):
                return item
            if (item.get("group_id") or "").lower() in lowered:
                return item
        if re.search(r"\b(primeir\w+|melhor|top\s*1|1[ºo])\b", lowered) and candidates:
            return candidates[0]
        return None
