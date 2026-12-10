"""API HTTP do agent_lab: contrato de chat + endpoints legados.

    pip install fastapi uvicorn
    python run_chat.py

O Actor NUNCA vem do corpo. JWT do OrientAI ou, só em dev, X-Debug-Actor.
"""

from __future__ import annotations

import json
import os
import threading
from pathlib import Path
from typing import Any

from pydantic import BaseModel, Field

from .chat.contract import ChatTurnRequest
from .chat.jwt_actor import JwtError, actor_from_claims, enrich_actor, verify_orientai_jwt
from .chat.models import activate_model, list_models
from .chat.presentation import simulated_render_enabled, simulated_ui_enabled
from .chat.service import ChatService, suggestions_for
from .config import get_settings
from .models.common import Actor, Role
from .runtime import Runtime

try:
    from fastapi import Depends, FastAPI, Header, HTTPException
    from fastapi.middleware.cors import CORSMiddleware
    from fastapi.responses import HTMLResponse

    FASTAPI_AVAILABLE = True
except ImportError:  # pragma: no cover
    FASTAPI_AVAILABLE = False
    app = None  # type: ignore[assignment]


class AskRequest(BaseModel):
    message: str = Field(min_length=1, max_length=4000)
    mode: str | None = Field(default=None, description="'deterministic' ou 'llm'")


class MatchingRequest(BaseModel):
    group_id: str
    top_n: int = Field(default=5, ge=1, le=10)
    explain: bool = True
    weights_profile: str | None = None


class ApprovalRequest(BaseModel):
    group_id: str
    professor_id: str
    note: str | None = Field(default=None, max_length=1000)
    override_capacity: bool = False


class SessionRequest(BaseModel):
    email: str = Field(min_length=3, max_length=200)
    senha: str = Field(min_length=3, max_length=200)


class ModelRequest(BaseModel):
    name: str = Field(min_length=1, max_length=200)
    apply_aws: bool = False


class _State:
    runtime: Runtime | None
    chat: ChatService | None
    tokens: dict[str, dict[str, Any]]
    ready: bool
    error: str | None

    def __init__(self, runtime: Runtime | None = None) -> None:
        self.runtime = None
        self.chat = None
        self.tokens = {}
        self.ready = False
        self.error = None
        if runtime is not None:
            self._apply(runtime)

    def _apply(self, runtime: Runtime) -> None:
        self.runtime = runtime
        self.chat = ChatService(runtime)
        self.ready = True
        self.error = None

    def boot(self) -> None:
        try:
            self._apply(Runtime.build_or_fallback())
            threading.Thread(target=_warmup_llm, args=(self.runtime,), daemon=True).start()
        except Exception as exc:  # noqa: BLE001 - /health precisa continuar no ar
            self.error = str(exc)
            from .observability.logging import log_event

            log_event("chat.boot_failed", error=str(exc))

    def rebuild(self) -> None:
        get_settings.cache_clear()
        self._apply(Runtime.build_or_fallback())


def create_app(runtime: Runtime | None = None) -> Any:
    if not FASTAPI_AVAILABLE:
        raise ImportError("FastAPI não instalado. Rode: pip install fastapi uvicorn")

    state = _State(runtime)
    if runtime is None:
        # Liga :8765 na hora; o Runtime (Qdrant/Ollama) sobe em background.
        # Sem isso o Ansible vê connection refused enquanto o import ainda indexa.
        threading.Thread(target=state.boot, daemon=True).start()
    api = FastAPI(
        title="OrientAI — Chat conversacional",
        description=(
            "Sidecar pronto para anexar ao backend .NET. "
            "A IA sugere; a coordenação decide. Guardrails de escopo e injeção estão sempre ligados."
        ),
        version="1.1.0",
    )
    api.add_middleware(
        CORSMiddleware,
        allow_origins=[
            origin.strip()
            for origin in os.getenv(
                "CHAT_CORS_ORIGINS",
                "http://localhost:4200,http://127.0.0.1:4200",
            ).split(",")
            if origin.strip()
        ],
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )

    def resolve_actor(
        authorization: str | None = Header(default=None),
        x_debug_actor: str | None = Header(default=None),
    ) -> Actor:
        if authorization and authorization.lower().startswith("bearer "):
            token = authorization.split(" ", 1)[1].strip()
            cached = state.tokens.get(token)
            if cached and cached.get("actor"):
                return cached["actor"]
            try:
                payload = verify_orientai_jwt(token)
            except JwtError as exc:
                raise HTTPException(status_code=401, detail=str(exc)) from exc
            actor = actor_from_claims(payload)
            api_base = (
                os.getenv("ORIENTAI_API_BASE_URL")
                or (state.runtime.settings.api_base_url if state.runtime else "http://127.0.0.1:8080/api")
            ).rstrip("/")
            actor = enrich_actor(actor, api_base=api_base, token=token)
            state.tokens[token] = {"actor": actor, "payload": payload}
            os.environ["ORIENTAI_API_TOKEN"] = token
            return actor
        if authorization:
            raise HTTPException(status_code=401, detail="Authorization deve ser Bearer")
        if os.getenv("CHAT_ALLOW_DEBUG_ACTOR") == "1" and x_debug_actor:
            parts = (x_debug_actor.split("|") + [""] * 5)[:5]
            role_raw, user_id, student_id, professor_id, group_id = parts
            try:
                role = Role(role_raw.strip().upper())
            except ValueError:
                raise HTTPException(status_code=400, detail=f"Papel inválido: {role_raw}") from None
            return Actor(
                user_id=user_id or "debug",
                role=role,
                student_id=student_id or None,
                professor_id=professor_id or None,
                group_ids=tuple(g for g in [group_id] if g),
            )
        raise HTTPException(status_code=401, detail="Identidade não informada")

    def _require_ready() -> None:
        if not state.ready or state.runtime is None or state.chat is None:
            raise HTTPException(
                status_code=503,
                detail=state.error or "Sidecar ainda inicializando",
            )

    @api.get("/health")
    def health() -> dict[str, Any]:
        if not state.ready or state.runtime is None:
            return {
                "status": "starting",
                "ready": False,
                "error": state.error,
                "simulated_render": simulated_render_enabled(),
                "simulated_ui": simulated_ui_enabled(),
            }
        payload = state.runtime.health()
        payload["status"] = "ok"
        payload["ready"] = True
        payload["simulated_render"] = simulated_render_enabled()
        payload["simulated_ui"] = simulated_ui_enabled()
        payload["models"] = list_models()
        return payload

    @api.get("/", response_class=HTMLResponse)
    def ui() -> Any:
        if not simulated_ui_enabled():
            raise HTTPException(status_code=404, detail="CHAT_SIMULATED_UI=0")
        html = Path(__file__).resolve().parent / "chat" / "ui.html"
        return HTMLResponse(html.read_text(encoding="utf-8"))

    @api.post("/v1/chat/session")
    def open_session(request: SessionRequest) -> dict[str, Any]:
        _require_ready()
        login = _orientai_login(request.email, request.senha)
        token = str(login.get("token") or "")
        if not token:
            raise HTTPException(status_code=401, detail="login sem token")
        os.environ["ORIENTAI_API_TOKEN"] = token
        try:
            payload = verify_orientai_jwt(token)
            actor = actor_from_claims(payload)
        except JwtError:
            actor = Actor(
                user_id=str(login.get("usuarioId") or ""),
                role=Role.from_orientai(str(login.get("perfil") or "Aluno")),
                name=login.get("nome"),
            )
        api_base = (
            os.getenv("ORIENTAI_API_BASE_URL")
            or (state.runtime.settings.api_base_url if state.runtime else "http://127.0.0.1:8080/api")
        ).rstrip("/")
        actor = enrich_actor(actor, api_base=api_base, token=token)
        state.tokens[token] = {"actor": actor, "login": login}
        info = state.chat._model_info()
        return {
            "token": token,
            "usuarioId": actor.user_id,
            "nome": actor.name or login.get("nome"),
            "perfil": login.get("perfil"),
            "role": actor.role.value,
            "simulatedRender": simulated_render_enabled(),
            "suggestions": [item.model_dump() for item in suggestions_for(actor, "help")],
            "models": list_models(),
            "model": info.model_dump(),
        }

    @api.post("/v1/chat/turn")
    def turn(request: ChatTurnRequest, actor: Actor = Depends(resolve_actor)) -> dict[str, Any]:
        _require_ready()
        return state.chat.turn(actor, request).model_dump(mode="json", by_alias=True)

    @api.post("/v1/chat/turn/stream")
    def turn_stream(request: ChatTurnRequest, actor: Actor = Depends(resolve_actor)):
        _require_ready()
        from fastapi.responses import StreamingResponse

        def events():
            yield 'event: status\ndata: {"stage":"consultando"}\n\n'
            result = state.chat.turn(actor, request).model_dump(mode="json", by_alias=True)
            yield f"event: done\ndata: {json.dumps(result, ensure_ascii=False)}\n\n"

        return StreamingResponse(events(), media_type="text/event-stream")

    @api.get("/v1/chat/models")
    def models(actor: Actor = Depends(resolve_actor)) -> dict[str, Any]:
        _require_coord(actor)
        return list_models()

    @api.post("/v1/chat/models")
    def set_model(request: ModelRequest, actor: Actor = Depends(resolve_actor)) -> dict[str, Any]:
        _require_ready()
        _require_coord(actor)
        try:
            result = activate_model(request.name, apply_aws=request.apply_aws)
        except ValueError as exc:
            raise HTTPException(status_code=400, detail=str(exc)) from exc
        except RuntimeError as exc:
            raise HTTPException(status_code=502, detail=str(exc)) from exc
        state.rebuild()
        result["model"] = state.chat._model_info().model_dump()
        return result

    @api.get("/tools")
    def tools(actor: Actor = Depends(resolve_actor)) -> list[dict[str, Any]]:
        _require_ready()
        return state.runtime.registry.catalog(actor.role)

    @api.post("/ask")
    def ask(request: AskRequest, actor: Actor = Depends(resolve_actor)) -> dict[str, Any]:
        _require_ready()
        answer = state.runtime.ask(actor, request.message, mode=request.mode)
        return answer.model_dump(mode="json")

    @api.post("/matching")
    def matching(request: MatchingRequest, actor: Actor = Depends(resolve_actor)) -> dict[str, Any]:
        _require_ready()
        graph_state = state.runtime.graph.run(
            actor,
            request.group_id,
            top_n=request.top_n,
            explain=request.explain,
            weights_profile=request.weights_profile,
        )
        if graph_state.failed:
            raise HTTPException(status_code=422, detail={"errors": graph_state.errors, "stage": graph_state.stage.value})
        return {
            "result": graph_state.final_result.model_dump(mode="json") if graph_state.final_result else None,
            "requires_human_review": graph_state.requires_human_review,
            "replay": state.runtime.graph.replay(graph_state),
        }

    @api.post("/assignments/approve")
    def approve(request: ApprovalRequest, actor: Actor = Depends(resolve_actor)) -> dict[str, Any]:
        _require_ready()
        response = state.runtime.registry.invoke(
            actor,
            "approve_assignment",
            group_id=request.group_id,
            professor_id=request.professor_id,
            note=request.note,
            override_capacity=request.override_capacity,
        )
        if not response.ok:
            status = 403 if response.error and response.error.code == "FORBIDDEN" else 422
            raise HTTPException(
                status_code=status,
                detail=response.error.model_dump() if response.error else "falha",
            )
        return response.data

    @api.post("/allocation/simulate")
    def simulate(actor: Actor = Depends(resolve_actor)) -> dict[str, Any]:
        _require_ready()
        response = state.runtime.registry.invoke(actor, "simulate_matching")
        if not response.ok:
            raise HTTPException(status_code=403, detail=response.error.model_dump())
        return response.data

    @api.get("/audit")
    def audit(actor: Actor = Depends(resolve_actor)) -> dict[str, Any]:
        _require_ready()
        response = state.runtime.registry.invoke(actor, "get_audit_log")
        if not response.ok:
            raise HTTPException(status_code=403, detail=response.error.model_dump())
        return response.data

    return api


def _warmup_llm(runtime: Runtime) -> None:
    """Mantém o modelo no Ollama carregado para a primeira mensagem não pagar o cold start."""
    settings = runtime.settings
    if not settings.llm_enabled:
        return
    try:
        runtime.context.llm.generate("ok", system="Responda só: ok", max_tokens=4, temperature=0.0)
    except Exception as exc:  # noqa: BLE001 - warmup não pode derrubar o sidecar
        from .observability.logging import log_event

        log_event("llm.warmup_failed", error=str(exc))


def _require_coord(actor: Actor) -> None:
    if actor.role not in {Role.COORDINATOR, Role.ADMIN}:
        raise HTTPException(status_code=403, detail="Somente coordenação troca o modelo conversacional.")


def _orientai_login(email: str, senha: str) -> dict[str, Any]:
    import urllib.error
    import urllib.request

    base = (os.getenv("ORIENTAI_API_BASE_URL") or get_settings().api_base_url).rstrip("/")
    body = json.dumps({"email": email, "senha": senha}).encode("utf-8")
    req = urllib.request.Request(
        f"{base}/auth/login",
        data=body,
        method="POST",
        headers={"Content-Type": "application/json", "Accept": "application/json"},
    )
    try:
        with urllib.request.urlopen(req, timeout=20) as resp:
            return json.loads(resp.read().decode("utf-8"))
    except urllib.error.HTTPError as exc:
        detail = exc.read().decode("utf-8", errors="replace")[:400]
        raise HTTPException(status_code=exc.code, detail=detail or "falha no login") from exc
    except urllib.error.URLError as exc:
        raise HTTPException(status_code=502, detail=f"OrientAI indisponível: {exc}") from exc


if FASTAPI_AVAILABLE:  # pragma: no cover
    app = create_app()
