"""Composição da aplicação: monta contexto, registry, agentes e orquestrador.

Ponto único de wiring. Tudo abaixo é substituível por configuração:
  fonte de dados (mock ↔ API OrientAI) · LLM (determinístico ↔ Ollama ↔ HF ↔ Bedrock)
  embeddings (TF-IDF ↔ Ollama ↔ Bedrock) · pesos (perfil do YAML) · modo do agente.
"""

from __future__ import annotations

import os
from dataclasses import dataclass
from functools import cached_property
from pathlib import Path
from typing import Any

from .agents.coordinator_agent import CoordinatorAgent
from .agents.evaluation_agent import EvaluationAgent
from .agents.matching_agent import MatchingAnalysisAgent
from .agents.professor_agent import ProfessorAgent
from .agents.student_agent import StudentAgent
from .backends.orientai_api import build_datasource
from .config import Settings, get_settings, get_weights
from .models.common import Actor, Role
from .observability.logging import log_event
from .orchestrator.graph import MatchingGraph
from .rag.ingestion import load_knowledge_base
from .rag.retriever import KnowledgeRetriever
from .services.audit import AuditService
from .services.cache import CacheBundle
from .services.embedding import build_embedding_provider
from .services.llm import build_llm_provider
from .tools.registry import ToolContext, ToolRegistry, build_registry


@dataclass
class Runtime:
    """Aplicação montada. Use `Runtime.build()`."""

    context: ToolContext
    registry: ToolRegistry
    settings: Settings

    @classmethod
    def build(
        cls,
        *,
        settings: Settings | None = None,
        knowledge_dir: Path | None = None,
        audit_sink: Path | None = None,
    ) -> "Runtime":
        settings = settings or get_settings()

        datasource = build_datasource(settings)
        embedding_provider = build_embedding_provider(settings)
        store = load_knowledge_base(knowledge_dir, embedding_provider)
        retriever = KnowledgeRetriever(store, settings)
        llm = build_llm_provider(settings)
        weights = get_weights(settings.weights_profile)
        audit = AuditService(sink_path=audit_sink)
        caches = CacheBundle.default()

        context = ToolContext(
            datasource=datasource,
            retriever=retriever,
            llm=llm,
            weights=weights,
            audit=audit,
            caches=caches,
            settings=settings,
        )
        context.refresh_versions()
        registry = build_registry(context)

        log_event(
            "runtime.built",
            datasource=datasource.name,
            llm=llm.name,
            embeddings=embedding_provider.model_name,
            weights_profile=weights.name,
            agent_mode=settings.agent_mode,
            tools=len(registry.names()),
            knowledge_chunks=store.stats(),
        )
        return cls(context=context, registry=registry, settings=settings)

    @classmethod
    def build_or_fallback(cls) -> "Runtime":
        """Sobe o runtime mesmo se Qdrant/Ollama embeddings falharem no boot."""
        try:
            return cls.build()
        except Exception as exc:  # noqa: BLE001
            log_event("runtime.build_failed", error=str(exc), using="tfidf-memory")
            os.environ["AGENTLAB_EMBEDDING_PROVIDER"] = "tfidf"
            os.environ["AGENTLAB_VECTOR_DB"] = "memory"
            get_settings.cache_clear()
            return cls.build()

    # --- agentes ---

    @cached_property
    def student_agent(self) -> StudentAgent:
        return StudentAgent(self.context, self.registry)

    @cached_property
    def professor_agent(self) -> ProfessorAgent:
        return ProfessorAgent(self.context, self.registry)

    @cached_property
    def coordinator_agent(self) -> CoordinatorAgent:
        return CoordinatorAgent(self.context, self.registry)

    @cached_property
    def matching_agent(self) -> MatchingAnalysisAgent:
        return MatchingAnalysisAgent(self.context)

    @cached_property
    def evaluation_agent(self) -> EvaluationAgent:
        return EvaluationAgent(self.context)

    @cached_property
    def graph(self) -> MatchingGraph:
        return MatchingGraph(self.context)

    def agent_for(self, role: Role):
        """Roteia o ator ao agente do seu papel (§52: orquestrador → agente por papel)."""
        return {
            Role.STUDENT: self.student_agent,
            Role.PROFESSOR: self.professor_agent,
            Role.COORDINATOR: self.coordinator_agent,
            Role.ADMIN: self.coordinator_agent,
            Role.SYSTEM: self.coordinator_agent,
        }[role]

    def ask(self, actor: Actor, message: str, *, mode: str | None = None, session=None):
        """Entrada conversacional única. O papel do ator escolhe o agente."""
        return self.agent_for(actor.role).run(actor, message, mode=mode, session=session)

    # --- utilidades ---

    def health(self) -> dict[str, Any]:
        return {
            "datasource": self.context.datasource.name,
            "llm": self.context.llm.name,
            "llm_enabled": self.settings.llm_enabled,
            "embeddings": self.context.retriever.store.embedding_provider.model_name,
            "vector_db": self.settings.vector_db,
            "knowledge": self.context.retriever.store.stats(),
            "weights_profile": self.context.weights.name,
            "weights_sum": round(sum(self.context.weights.as_dict().values()), 6),
            "agent_mode": self.settings.agent_mode,
            "tools": self.registry.names(),
            "versions": self.context.versions.model_dump(mode="json"),
            "caches": self.context.caches.snapshot(),
        }

    def tool_matrix(self) -> dict[str, list[str]]:
        """Allowlist efetiva por papel — a matriz do §26 materializada."""
        return {
            role.value: [spec.name for spec in self.registry.for_role(role)]
            for role in (Role.STUDENT, Role.PROFESSOR, Role.COORDINATOR, Role.ADMIN)
        }


def build_actor_from_orientai(payload: dict[str, Any], **extra: Any) -> Actor:
    """Converte a resposta de `POST /api/auth/login` num `Actor`.

    `AuthResponseDto(token, usuarioId, nome, email, perfil)` não traz `alunoId`/`professorId`
    nem os grupos do usuário — é a pendência nº 12 do documento de endpoints. Por isso os
    identificadores de domínio precisam ser passados em `extra` ou resolvidos via
    `/alunos/me` e `/professores/me`.
    """
    return Actor(
        user_id=str(payload.get("usuarioId") or payload.get("user_id") or ""),
        role=Role.from_orientai(payload.get("perfil") or payload.get("role") or "Aluno"),
        name=payload.get("nome") or payload.get("name"),
        **extra,
    )
