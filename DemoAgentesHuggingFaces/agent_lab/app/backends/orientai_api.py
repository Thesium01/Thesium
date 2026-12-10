"""Cliente da API REST do OrientAI (.NET 8) — os endpoints reais viram fatos para os agentes.

Mapeamento endpoint → método, derivado da leitura de
`Thesium/OrientAI/src/OrientAI.API/Controllers/*.cs` e de `docs/03-api.md`:

| Método deste cliente                 | Endpoint                                  | Policy      |
|--------------------------------------|-------------------------------------------|-------------|
| `login`                              | POST   /auth/login                        | público     |
| `get_student`                        | GET    /alunos/{id}                       | autenticado |
| `list_students`                      | GET    /alunos                            | Coordenador |
| `get_my_student`                     | GET    /alunos/me                         | Aluno       |
| `update_student_profile`             | PUT    /alunos/me/perfil                  | Aluno       |
| `get_group` / `list_groups`          | GET    /grupos/{id} · /grupos             | autenticado |
| `list_group_members`                 | GET    /grupos/{id}/membros               | autenticado |
| `list_projects_by_group`             | GET    /propostas/grupo/{grupoId}         | autenticado |
| `get_project`                        | GET    /propostas/{id}                    | autenticado |
| `list_proposal_comments`             | GET    /propostas/{id}/comentarios        | autenticado |
| `list_proposal_documents`            | GET    /propostas/{id}/documentos         | autenticado |
| `get_professor` / `list_professors`  | GET    /professores/{id} · /professores   | autenticado |
| `get_my_professor`                   | GET    /professores/me                    | Professor   |
| `update_professor_preferences`       | PUT    /professores/me/perfil             | Professor   |
| `generate_backend_suggestions`       | POST   /matches/grupos/{grupoId}/gerar    | Coordenador |
| `get_backend_suggestions`            | GET    /matches/grupos/{grupoId}          | autenticado |
| `approve_backend_suggestion`         | POST   /matches/{id}/aprovar              | Coordenador |
| `reject_backend_suggestion`          | POST   /matches/{id}/rejeitar             | Coordenador |
| `get_dashboard`                      | GET    /dashboard/coordenador             | Coordenador |
| `get_my_dashboard`                   | GET    /dashboard/me                      | autenticado |
| `list_notifications`                 | GET    /notificacoes                      | autenticado |
| `mark_notification_read`             | POST   /notificacoes/{id}/lida            | autenticado |
| `list_areas` / `list_technologies`   | GET    /areas-pesquisa · /tecnologias     | autenticado |
| `list_periods`                       | GET    /periodos                          | autenticado |
| `list_courses` / `list_classes`      | GET    /cursos · /turmas                  | autenticado |
| `get_audit_log`                      | GET    /admin/auditoria                   | Coordenador |
| `get_config`                         | GET    /admin/config/{chave}              | Coordenador |

Conversões de fronteira:
  * score do backend é 0–100; internamente usamos 0–1 (§5.2, §11 fase 8);
  * capacidade vem de `GET /professores/{id}/capacidade` (`capacidadeTotal` + `orientacoesAtivas`);
  * `PalavrasChave` é string única no backend e lista aqui.
"""

from __future__ import annotations

import json
import os
import urllib.error
import urllib.parse
import urllib.request
from typing import Any

from ..config import Settings, get_policy_defaults, get_settings
from ..models.match import Assignment
from ..models.professor import AvailabilityProfile, ProfessorProfile
from ..models.project import CoursePolicy, ProjectProfile
from ..models.student import GroupProfile, StudentProfile
from ..observability.logging import log_event
from ..services.cache import LruCache
from .base import CapabilityMissing, DataSource, DataSourceError, NotFound

_STATUS_TO_ENGLISH = {
    "rascunho": "Rascunho",
    "aguardandoorientador": "AguardandoOrientador",
    "emanalise": "EmAnalise",
    "orientado": "Orientado",
    "encerrado": "Encerrado",
}


def split_keywords(value: str | None) -> list[str]:
    """`PalavrasChave` vem como string única (vírgula/ponto-e-vírgula) no backend."""
    if not value:
        return []
    raw = value.replace(";", ",").replace("|", ",")
    return [part.strip() for part in raw.split(",") if part.strip()]


class OrientAiApiDataSource(DataSource):
    """Acesso somente-leitura por default; escritas exigem token com a policy adequada."""

    name = "orientai-api"

    def __init__(self, settings: Settings | None = None, token: str | None = None) -> None:
        self.settings = settings or get_settings()
        self.base_url = self.settings.api_base_url.rstrip("/")
        self.token = token or self.settings.api_token
        self._cache: LruCache[str, Any] = LruCache(maxsize=256, ttl_s=60)
        self._policy_defaults = get_policy_defaults()

    # ------------------------------------------------------------------ HTTP

    def _request(
        self,
        method: str,
        path: str,
        *,
        body: dict[str, Any] | None = None,
        query: dict[str, Any] | None = None,
        cacheable: bool = False,
    ) -> Any:
        url = f"{self.base_url}{path}"
        if query:
            clean = {k: v for k, v in query.items() if v is not None}
            if clean:
                url = f"{url}?{urllib.parse.urlencode(clean)}"

        cache_key = f"{method}:{url}"
        token = os.getenv("ORIENTAI_API_TOKEN") or self.token
        if token:
            cache_key = f"{cache_key}:{token[:16]}"
        if cacheable and method == "GET":
            cached = self._cache.get(cache_key)
            if cached is not None:
                return cached

        headers = {"Accept": "application/json"}
        data = None
        if body is not None:
            data = json.dumps(body).encode("utf-8")
            headers["Content-Type"] = "application/json"
        if token:
            headers["Authorization"] = f"Bearer {token}"

        request = urllib.request.Request(url, data=data, headers=headers, method=method)
        try:
            with urllib.request.urlopen(request, timeout=self.settings.api_timeout_s) as response:
                payload = response.read().decode("utf-8")
        except urllib.error.HTTPError as exc:
            detail = exc.read().decode("utf-8", errors="replace")[:400]
            if exc.code == 404:
                raise NotFound(f"{method} {path} → 404: {detail}") from exc
            if exc.code in (401, 403):
                raise DataSourceError(
                    f"{method} {path} → {exc.code}: token sem permissão. {detail}"
                ) from exc
            raise DataSourceError(f"{method} {path} → {exc.code}: {detail}") from exc
        except urllib.error.URLError as exc:
            raise DataSourceError(f"API OrientAI indisponível em {self.base_url}: {exc}") from exc

        result = json.loads(payload) if payload.strip() else None
        if cacheable and method == "GET":
            self._cache.put(cache_key, result)
        return result

    def login(self, email: str, senha: str) -> dict[str, Any]:
        """POST /auth/login → guarda o JWT para as chamadas seguintes."""
        payload = self._request("POST", "/auth/login", body={"email": email, "senha": senha})
        self.token = payload.get("token")
        log_event("orientai.login", email=email, perfil=payload.get("perfil"))
        return payload

    # ------------------------------------------------------- mapeadores DTO

    @staticmethod
    def _map_student(dto: dict[str, Any]) -> StudentProfile:
        """AlunoDto(Id, UsuarioId, Nome, Email, Matricula, Curso, Turma)."""
        return StudentProfile(
            student_id=str(dto["id"]),
            user_id=str(dto.get("usuarioId") or "") or None,
            name=dto.get("nome") or "",
            email=dto.get("email"),
            registration=dto.get("matricula"),
            course=dto.get("curso"),
            class_group=dto.get("turma"),
        )

    @staticmethod
    def _map_group(dto: dict[str, Any], members: list[str] | None = None) -> GroupProfile:
        """GrupoDto(Id, Titulo, Tema, Resumo, PalavrasChave, Status, OrientadorId, PeriodoId)."""
        status = _STATUS_TO_ENGLISH.get(
            str(dto.get("status", "")).lower(), str(dto.get("status") or "")
        )
        keywords = split_keywords(dto.get("palavrasChave"))
        return GroupProfile(
            group_id=str(dto["id"]),
            title=dto.get("titulo") or "",
            theme=dto.get("tema") or "",
            abstract=dto.get("resumo") or "",
            keywords=keywords,
            status=status,
            period_id=str(dto["periodoId"]) if dto.get("periodoId") else None,
            advisor_id=str(dto["orientadorId"]) if dto.get("orientadorId") else None,
            member_ids=members or [],
            technologies=keywords,
        )

    @staticmethod
    def _map_project(dto: dict[str, Any]) -> ProjectProfile:
        """PropostaDto(Id, GrupoTccId, Titulo, Problema, Objetivo, Resumo, Area..., Tecnologias)."""
        return ProjectProfile(
            project_id=str(dto["id"]),
            group_id=str(dto.get("grupoTccId") or ""),
            title=dto.get("titulo") or "",
            problem=dto.get("problema") or "",
            objective=dto.get("objetivo") or "",
            abstract=dto.get("resumo") or "",
            main_area=dto.get("areaPrincipalNome"),
            main_area_id=str(dto["areaPrincipalId"]) if dto.get("areaPrincipalId") else None,
            technologies=list(dto.get("tecnologias") or []),
            preferred_professor_id=(
                str(dto["preferenciaProfessorId"]) if dto.get("preferenciaProfessorId") else None
            ),
            status=str(dto.get("status") or "Rascunho"),
            version=int(dto.get("versao") or 1),
        )

    def _map_professor(self, dto: dict[str, Any], load: int | None = None) -> ProfessorProfile:
        """ProfessorDto(Id, UsuarioId, Nome, Biografia, PalavrasChave, VagasDisponiveis,
        AceitaOrientacao, Areas[], Tecnologias[]).

        O backend só expõe `VagasDisponiveis` (vagas restantes). `capacity` é reconstruído
        como `vagas_restantes + carga_atual`; sem `GET /professores/{id}/orientacoes` a carga
        precisa vir de fora (parâmetro `load`), senão assumimos 0.
        """
        keywords = split_keywords(dto.get("palavrasChave"))
        free = int(dto.get("vagasDisponiveis") or 0)
        current = int(load or 0)
        return ProfessorProfile(
            professor_id=str(dto["id"]),
            user_id=str(dto.get("usuarioId") or "") or None,
            name=dto.get("nome") or "",
            biography=dto.get("biografia"),
            keywords=keywords,
            research_areas=list(dto.get("areas") or []),
            technologies=list(dto.get("tecnologias") or []),
            interests=keywords,
            availability=AvailabilityProfile(
                professor_id=str(dto["id"]),
                capacity=free + current,
                current_orientations=current,
                accepts_orientation=bool(dto.get("aceitaOrientacao", True)),
                active=True,
            ),
        )

    # ------------------------------------------------------------- leituras

    def get_student(self, student_id: str) -> StudentProfile:
        return self._map_student(self._request("GET", f"/alunos/{student_id}", cacheable=True))

    def get_my_student(self) -> StudentProfile:
        return self._map_student(self._request("GET", "/alunos/me", cacheable=True))

    def list_students(self) -> list[StudentProfile]:
        return [self._map_student(d) for d in self._request("GET", "/alunos", cacheable=True) or []]

    def get_group(self, group_id: str) -> GroupProfile:
        dto = self._request("GET", f"/grupos/{group_id}", cacheable=True)
        members = [str(m["alunoId"]) for m in self._request(
            "GET", f"/grupos/{group_id}/membros", cacheable=True
        ) or []]
        return self._map_group(dto, members)

    def list_groups(self) -> list[GroupProfile]:
        return [self._map_group(d) for d in self._request("GET", "/grupos", cacheable=True) or []]

    def list_unassigned_groups(self) -> list[GroupProfile]:
        raw = self._request("GET", "/grupos", query={"semOrientador": "true"}, cacheable=True) or []
        return [self._map_group(d) for d in raw]

    def list_group_members(self, group_id: str) -> list[StudentProfile]:
        """MembroDto(AlunoId, Nome, Email, EhLider, StatusConvite) — não traz curso/matrícula."""
        raw = self._request("GET", f"/grupos/{group_id}/membros", cacheable=True) or []
        return [
            StudentProfile(
                student_id=str(m["alunoId"]),
                name=m.get("nome") or "",
                email=m.get("email"),
            )
            for m in raw
        ]

    def get_project(self, project_id: str) -> ProjectProfile:
        return self._map_project(self._request("GET", f"/propostas/{project_id}", cacheable=True))

    def list_projects_by_group(self, group_id: str) -> list[ProjectProfile]:
        raw = self._request("GET", f"/propostas/grupo/{group_id}", cacheable=True) or []
        return [self._map_project(d) for d in raw]

    def list_proposal_comments(self, project_id: str) -> list[dict[str, Any]]:
        return self._request("GET", f"/propostas/{project_id}/comentarios", cacheable=True) or []

    def list_proposal_documents(self, project_id: str) -> list[dict[str, Any]]:
        return self._request("GET", f"/propostas/{project_id}/documentos", cacheable=True) or []

    def get_professor(self, professor_id: str) -> ProfessorProfile:
        dto = self._request("GET", f"/professores/{professor_id}", cacheable=True)
        load = 0
        try:
            cap = self._request("GET", f"/professores/{professor_id}/capacidade", cacheable=True) or {}
            load = int(cap.get("orientacoesAtivas") or 0)
        except DataSourceError:
            load = 0
        return self._map_professor(dto, load=load)

    def get_my_professor(self) -> ProfessorProfile:
        return self._map_professor(self._request("GET", "/professores/me", cacheable=True))

    def list_professors(
        self,
        *,
        com_vagas: bool | None = None,
        area: str | None = None,
        tecnologia: str | None = None,
        busca: str | None = None,
    ) -> list[ProfessorProfile]:
        query: dict[str, Any] = {}
        if com_vagas:
            query["comVagas"] = "true"
        if area:
            query["area"] = area
        if tecnologia:
            query["tecnologia"] = tecnologia
        if busca:
            query["busca"] = busca
        raw = self._request("GET", "/professores", query=query or None, cacheable=True) or []
        return [self._map_professor(d) for d in raw]

    def list_available_professors(self) -> list[ProfessorProfile]:
        raw = self._request("GET", "/professores", query={"comVagas": "true"}, cacheable=True) or []
        return [self._map_professor(d) for d in raw]

    def get_availability(self, professor_id: str) -> AvailabilityProfile:
        dto = self._request("GET", f"/professores/{professor_id}/capacidade", cacheable=True) or {}
        return AvailabilityProfile(
            professor_id=str(dto.get("professorId") or professor_id),
            capacity=int(dto.get("capacidadeTotal") or 0),
            current_orientations=int(dto.get("orientacoesAtivas") or 0),
            accepts_orientation=bool(dto.get("aceitaOrientacao", True)),
            active=bool(dto.get("ativo", True)),
        )

    def list_current_orientations(self, professor_id: str) -> list[GroupProfile]:
        raw = self._request("GET", f"/professores/{professor_id}/orientacoes", cacheable=True) or []
        return [
            GroupProfile(
                group_id=str(item.get("grupoTccId") or item.get("id") or ""),
                title=item.get("titulo") or "",
                theme=item.get("tema") or "",
                status=_STATUS_TO_ENGLISH.get(str(item.get("status", "")).lower(), str(item.get("status") or "")),
                period_id=str(item["periodoId"]) if item.get("periodoId") else None,
                advisor_id=professor_id,
            )
            for item in raw
        ]

    def rank_theme_on_backend(
        self,
        theme: str,
        *,
        top_n: int = 3,
        require_vacancy: bool = True,
        technologies: list[str] | None = None,
        areas: list[str] | None = None,
        titulo: str | None = None,
        resumo: str | None = None,
    ) -> list[dict[str, Any]]:
        """POST /matches/ranquear-tema — mesmo Qdrant do Gerar, sem persistir sugestão."""
        return self._request(
            "POST",
            "/matches/ranquear-tema",
            body={
                "tema": theme,
                "topN": top_n,
                "comVagas": require_vacancy,
                "titulo": titulo,
                "resumo": resumo,
                "tecnologias": technologies or [],
                "areas": areas or [],
            },
        ) or []

    # ------------------------------------------------------------- catálogo

    def get_course_policy(self, course_id: str | None = None) -> CoursePolicy:
        """O backend não expõe regras de curso. Tentamos `GET /admin/config/{chave}`."""
        try:
            config = self.get_config("matching.policy")
            payload = json.loads(config.get("valorJson") or "{}")
            merged = {**self._policy_defaults, **payload}
            return CoursePolicy(course_id=course_id or "default", **merged)
        except (DataSourceError, CapabilityMissing, json.JSONDecodeError, TypeError):
            return CoursePolicy(course_id=course_id or "default", **self._policy_defaults)

    def list_areas(self) -> list[str]:
        raw = self._request("GET", "/areas-pesquisa", cacheable=True) or []
        return [d.get("nome", "") for d in raw]

    def list_technologies(self) -> list[str]:
        raw = self._request("GET", "/tecnologias", cacheable=True) or []
        return [d.get("nome", "") for d in raw]

    def list_periods(self) -> list[dict[str, Any]]:
        return self._request("GET", "/periodos", cacheable=True) or []

    def list_courses(self) -> list[dict[str, Any]]:
        return self._request("GET", "/cursos", cacheable=True) or []

    def list_classes(self, course_id: str | None = None) -> list[dict[str, Any]]:
        return self._request("GET", "/turmas", query={"cursoId": course_id}, cacheable=True) or []

    # ------------------------------------------------------- match (backend)

    def get_backend_suggestions(self, group_id: str) -> list[dict[str, Any]]:
        """GET /matches/grupos/{grupoId}. Score 0–100 é normalizado para 0–1."""
        raw = self._request("GET", f"/matches/grupos/{group_id}") or []
        for item in raw:
            if "score" in item:
                item["score_0_1"] = float(item["score"]) / 100.0
        return raw

    def generate_backend_suggestions(self, group_id: str, top_n: int = 5) -> list[dict[str, Any]]:
        """POST /matches/grupos/{grupoId}/gerar. **Exige policy Coordenador.**"""
        raw = self._request(
            "POST", f"/matches/grupos/{group_id}/gerar", body={"topN": top_n}
        ) or []
        for item in raw:
            if "score" in item:
                item["score_0_1"] = float(item["score"]) / 100.0
        return raw

    def approve_backend_suggestion(self, suggestion_id: str, note: str | None = None) -> bool:
        self._request("POST", f"/matches/{suggestion_id}/aprovar", body={"observacao": note})
        return True

    def reject_backend_suggestion(self, suggestion_id: str, note: str | None = None) -> bool:
        self._request("POST", f"/matches/{suggestion_id}/rejeitar", body={"observacao": note})
        return True

    # ------------------------------------------------------------- escritas

    def persist_assignment(self, assignment: Assignment) -> Assignment:
        """O backend só aprova **sugestão persistida por ele**.

        Um plano de alocação calculado localmente não tem `sugestaoId` correspondente, então
        aprovamos indiretamente: geramos sugestões no backend, localizamos a do professor
        escolhido e a aprovamos. Se o par não estiver entre as sugestões do backend, a
        operação é recusada — não há endpoint para alocação direta (pendência nº 5).
        """
        suggestions = self.get_backend_suggestions(assignment.group_id)
        if not suggestions:
            suggestions = self.generate_backend_suggestions(assignment.group_id, top_n=10)
        match = next(
            (s for s in suggestions if str(s.get("professorId")) == assignment.professor_id),
            None,
        )
        if match is None:
            raise CapabilityMissing(
                "persist_assignment",
                "POST /api/matches/grupos/{grupoId}/alocar  (alocação direta grupo↔professor)",
                "O par calculado localmente não consta nas sugestões do backend.",
            )
        self.approve_backend_suggestion(str(match["id"]), assignment.justification)
        return assignment.model_copy(update={"state": assignment.state})

    def update_professor_preferences(
        self, professor_id: str, payload: dict[str, Any]
    ) -> ProfessorProfile:
        """PUT /professores/me/perfil — o backend só permite editar o **próprio** perfil.

        `areaIds`/`tecnologiaIds` são obrigatórios e exigem GUIDs do catálogo, então o
        chamador precisa resolvê-los antes. Preferências semânticas (metodologia, tipo de
        projeto preferido, orientação técnica/negócio) **não têm campo no backend** e são
        serializadas dentro de `palavrasChave` — pendência nº 8.
        """
        current = self.get_my_professor()
        keywords = payload.get("keywords") or current.keywords
        body = {
            "biografia": payload.get("biography", current.biography),
            "palavrasChave": ", ".join(keywords),
            "vagasDisponiveis": payload.get(
                "capacity",
                current.availability.free_slots if current.availability else 0,
            ),
            "aceitaOrientacao": payload.get(
                "accepts_orientation",
                current.availability.accepts_orientation if current.availability else True,
            ),
            "areaIds": payload.get("area_ids") or [],
            "tecnologiaIds": payload.get("technology_ids") or [],
        }
        return self._map_professor(self._request("PUT", "/professores/me/perfil", body=body))

    def update_student_profile(self, student_id: str, payload: dict[str, Any]) -> StudentProfile:
        """PUT /alunos/me/perfil — só aceita matricula/curso/turma.

        Interesses, tecnologias e preferência técnico↔negócio **não têm campo** (pendência nº 7).
        """
        body = {
            "matricula": payload.get("registration"),
            "curso": payload.get("course"),
            "turma": payload.get("class_group"),
        }
        return self._map_student(self._request("PUT", "/alunos/me/perfil", body=body))

    # --------------------------------------------------------- gestão/audit

    def get_dashboard(self, period_id: str | None = None) -> dict[str, Any]:
        return self._request(
            "GET", "/dashboard/coordenador", query={"periodoId": period_id}
        ) or {}

    def get_my_dashboard(self) -> dict[str, Any]:
        return self._request("GET", "/dashboard/me") or {}

    def get_audit_log(self, page: int = 1, page_size: int = 25) -> list[dict[str, Any]]:
        """GET /admin/auditoria — paginado, **sem filtro por entidade** (pendência nº 11)."""
        payload = self._request(
            "GET", "/admin/auditoria", query={"page": page, "pageSize": page_size}
        ) or {}
        return list(payload.get("itens") or payload.get("items") or [])

    def get_config(self, key: str) -> dict[str, Any]:
        return self._request("GET", f"/admin/config/{urllib.parse.quote(key)}") or {}

    def list_notifications(self) -> list[dict[str, Any]]:
        return self._request("GET", "/notificacoes") or []

    def mark_notification_read(self, notification_id: str) -> bool:
        self._request("POST", f"/notificacoes/{notification_id}/lida")
        return True

    def health(self) -> bool:
        try:
            self._request("GET", "/../health")
            return True
        except DataSourceError:
            return False


def build_datasource(settings: Settings | None = None) -> DataSource:
    """Fábrica de fonte de dados: `ORIENTAI_DATASOURCE=api|mock`."""
    settings = settings or get_settings()
    if settings.use_api:
        log_event("datasource.selected", kind="api", base_url=settings.api_base_url)
        return OrientAiApiDataSource(settings)
    from .mock import MockDataSource

    log_event("datasource.selected", kind="mock")
    return MockDataSource()
