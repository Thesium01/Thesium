#!/usr/bin/env python3
"""POC na AWS: massa demo do OrientAI + ranking embeddings/Qdrant + agentes.

Chamado por exemplo_poc.sh. Só usa a stdlib; o agent_lab é opcional.
"""

from __future__ import annotations

import argparse
import json
import os
import subprocess
import sys
import tempfile
import time
import urllib.error
import urllib.request
from pathlib import Path
from typing import Any

RULE = "=" * 78
PREFERRED_GROUP = "Portal de Monitoria Inteligente"
BLOCKING_STATUS = {"Orientado", "Encerrado"}

COORD_EMAIL = os.environ.get("POC_COORD_EMAIL", "coordenador@thesium.local")
COORD_SENHA = os.environ.get("POC_COORD_SENHA", "Coord@123")
ALUNO_EMAIL = os.environ.get("POC_ALUNO_EMAIL", "aluno.camila@orientai.local")
ALUNO_SENHA = os.environ.get("POC_ALUNO_SENHA", "Aluno@123")
PROF_EMAIL = os.environ.get("POC_PROF_EMAIL", "prof.bruno@orientai.local")
PROF_SENHA = os.environ.get("POC_PROF_SENHA", "Prof@123")


def header(title: str) -> None:
    print(f"\n{RULE}\n{title}\n{RULE}", flush=True)


def info(message: str) -> None:
    print(f"  {message}", flush=True)


def fail(message: str, code: int = 1) -> None:
    print(f"\nERRO: {message}", file=sys.stderr)
    raise SystemExit(code)


def request_json(
    method: str,
    url: str,
    *,
    token: str | None = None,
    body: dict[str, Any] | None = None,
    timeout: float = 30,
) -> Any:
    headers = {"Accept": "application/json"}
    data = None
    if body is not None:
        data = json.dumps(body).encode("utf-8")
        headers["Content-Type"] = "application/json"
    if token:
        headers["Authorization"] = f"Bearer {token}"
    req = urllib.request.Request(url, data=data, headers=headers, method=method)
    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            raw = resp.read().decode("utf-8")
            return json.loads(raw) if raw.strip() else None
    except urllib.error.HTTPError as exc:
        detail = exc.read().decode("utf-8", errors="replace")[:800]
        raise RuntimeError(f"{method} {url} → {exc.code}: {detail}") from exc
    except urllib.error.URLError as exc:
        raise RuntimeError(f"{method} {url} → {exc}") from exc


def login(base: str, email: str, senha: str) -> dict[str, Any]:
    payload = request_json(
        "POST",
        f"{base}/api/auth/login",
        body={"email": email, "senha": senha},
        timeout=20,
    )
    if not isinstance(payload, dict) or not payload.get("token"):
        fail(f"login sem token para {email}: {payload}")
    return payload


def pick_group(groups: list[dict[str, Any]], requested: str | None) -> dict[str, Any]:
    if requested:
        for group in groups:
            if requested.lower() in str(group.get("titulo") or "").lower() or requested == str(group.get("id")):
                return group
        fail(f"grupo '{requested}' não encontrado na massa demo")

    for group in groups:
        if PREFERRED_GROUP.lower() in str(group.get("titulo") or "").lower():
            if str(group.get("status")) not in BLOCKING_STATUS:
                return group

    for group in groups:
        if str(group.get("status")) not in BLOCKING_STATUS:
            return group
    fail("nenhum grupo elegível para gerar match (todos orientados/encerrados)")


def generate_on_api(group_id: str, token: str, top_n: int) -> list[dict[str, Any]]:
    """POST gerar match na EC2 privada via Ansible (o mesmo salto SSH do deploy)."""
    root = Path(__file__).resolve().parent
    inventory = root / "inventory.ini"
    if not inventory.exists():
        raise RuntimeError(f"{inventory} não encontrado")

    play_src = """
- name: POC — gerar match na API privada
  hosts: backend
  gather_facts: false
  become: false
  tasks:
    - name: POST /api/matches/grupos/{id}/gerar
      ansible.builtin.uri:
        url: "http://127.0.0.1:8080/api/matches/grupos/{{ poc_group_id }}/gerar"
        method: POST
        body:
          topN: "{{ poc_top_n | int }}"
        body_format: json
        headers:
          Authorization: "Bearer {{ poc_token }}"
        timeout: 280
        status_code: [200, 400]
        dest: /tmp/orientai-poc-match.json
      register: poc_match

    - name: Trazer JSON para o laptop
      ansible.builtin.fetch:
        src: /tmp/orientai-poc-match.json
        dest: "{{ poc_result_dir }}/"
        flat: true
""".lstrip()

    with tempfile.TemporaryDirectory(prefix="orientai-poc-") as tmp:
        tmp_path = Path(tmp)
        play = tmp_path / "gerar.yaml"
        extra = tmp_path / "extra.json"
        result_dir = tmp_path / "out"
        result_dir.mkdir()
        result = result_dir / "orientai-poc-match.json"
        play.write_text(play_src, encoding="utf-8")
        extra.write_text(
            json.dumps(
                {
                    "poc_group_id": group_id,
                    "poc_token": token,
                    "poc_top_n": int(top_n),
                    "poc_result_dir": str(result_dir),
                }
            ),
            encoding="utf-8",
        )
        cmd = [
            "ansible-playbook",
            "-i",
            str(inventory),
            str(play),
            "-e",
            f"@{extra}",
        ]
        info("usando Ansible (inventory.ini) para chamar a API em 127.0.0.1:8080")
        completed = subprocess.run(
            cmd,
            cwd=str(root),
            capture_output=True,
            text=True,
            timeout=320,
        )
        if completed.returncode != 0:
            tail = (completed.stdout or "")[-2000:] + "\n" + (completed.stderr or "")[-800:]
            raise RuntimeError(f"ansible-playbook gerar match falhou:\n{tail.strip()}")
        if not result.exists() or not result.read_text(encoding="utf-8").strip():
            raise RuntimeError(
                "Ansible rodou mas não gravou o JSON do match. "
                f"stdout:\n{(completed.stdout or '')[-1500:]}"
            )
        payload = json.loads(result.read_text(encoding="utf-8"))

    if isinstance(payload, dict) and payload.get("erro"):
        raise RuntimeError(str(payload.get("erro")))
    if not isinstance(payload, list):
        raise RuntimeError(f"gerar match não devolveu lista: {payload!r}"[:500])
    return payload


def print_ranking(suggestions: list[dict[str, Any]]) -> None:
    if not suggestions:
        info("(nenhuma sugestão)")
        return
    for item in sorted(suggestions, key=lambda s: int(s.get("ranking") or 99)):
        score = item.get("score")
        notas = item.get("notasParciaisJson") or ""
        try:
            parsed = json.loads(notas) if isinstance(notas, str) and notas else notas
        except json.JSONDecodeError:
            parsed = notas
        info(
            f"{item.get('ranking')}. {item.get('professorNome')}  "
            f"score {score}  status={item.get('status')}"
        )
        just = (item.get("justificativaIa") or "").strip()
        if just:
            info(f"    {just}")
        if isinstance(parsed, dict) and parsed:
            info(
                "    notas: "
                + ", ".join(f"{k}={v}" for k, v in parsed.items())
            )


def section_aws(base: str, group_filter: str | None, top_n: int) -> dict[str, Any]:
    header("1. SAÚDE DA API NA AWS")
    health = request_json("GET", f"{base}/health", timeout=15)
    info(f"GET /health → {health}")
    info(f"app: {base}")

    header("2. LOGIN NA MASSA DEMO")
    coord = login(base, COORD_EMAIL, COORD_SENHA)
    info(f"coordenador: {coord.get('nome')} <{coord.get('email')}> perfil={coord.get('perfil')}")
    token = coord["token"]

    header("3. PAINEL E MASSA")
    dash = request_json("GET", f"{base}/api/dashboard/coordenador", token=token)
    for kpi in dash.get("kpis") or []:
        info(f"KPI {kpi.get('rotulo')}: {kpi.get('valor')}")
    for pend in (dash.get("pendencias") or [])[:5]:
        info(f"pendência: {pend.get('tipo')} — {pend.get('titulo')}")

    groups = request_json("GET", f"{base}/api/grupos", token=token) or []
    info(f"{len(groups)} grupo(s) na seed:")
    for group in groups:
        info(f"- {group.get('titulo')}  status={group.get('status')}  id={group.get('id')}")

    professors = request_json("GET", f"{base}/api/professores", token=token) or []
    info(f"{len(professors)} professor(es):")
    for prof in professors:
        areas = ", ".join(prof.get("areas") or []) or "—"
        info(
            f"- {prof.get('nome')}  vagas={prof.get('vagasDisponiveis')}  "
            f"áreas={areas}"
        )

    group = pick_group(groups, group_filter)
    header(f"4. MATCH NA AWS (embeddings + Qdrant) — {group.get('titulo')}")
    info(f"grupo {group.get('id')}  tema: {group.get('tema')}")
    info("disparando POST /api/matches/grupos/{id}/gerar na EC2 privada (pode levar 1–3 min)...")
    started = time.time()
    try:
        suggestions = generate_on_api(str(group["id"]), token, top_n)
        info(f"concluído em {time.time() - started:.1f}s  ({len(suggestions)} sugestões)")
    except RuntimeError as exc:
        info(f"gerar novo ranking falhou ({exc}). Lendo sugestões já persistidas...")
        listed = request_json(
            "GET",
            f"{base}/api/matches/grupos/{group['id']}",
            token=token,
        ) or []
        suggestions = [
            row for row in listed
            if str(row.get("status") or "") in {"Pendente", "Aprovada"}
        ] or listed
        if not suggestions:
            raise
        info(f"{len(suggestions)} sugestão(ões) já existentes para o grupo")
    print_ranking(suggestions)

    return {
        "base": base,
        "token": token,
        "coord": coord,
        "group": group,
        "suggestions": suggestions,
    }


def ollama_up() -> bool:
    try:
        request_json("GET", "http://127.0.0.1:11434/api/tags", timeout=3)
        return True
    except Exception:
        return False


def qdrant_up() -> bool:
    try:
        urllib.request.urlopen("http://127.0.0.1:6333/healthz", timeout=3).read()
        return True
    except Exception:
        return False


def show_answer(label: str, answer: Any) -> None:
    print(f"\n[{label}]")
    print(f"  intenção: {getattr(answer, 'intent', '?')} (confiança {getattr(answer, 'confidence', 0):.2f})")
    tools = getattr(answer, "used_tools", None) or []
    print(f"  tools: {', '.join(tools) or 'nenhuma'}")
    errors = getattr(answer, "errors", None) or []
    if errors:
        print(f"  erros: {'; '.join(str(e) for e in errors[:3])}")
    text = getattr(answer, "answer", None) or "(vazia)"
    for line in str(text).splitlines()[:12]:
        print(f"    {line}")


def section_agents(ctx: dict[str, Any], lab_root: str) -> None:
    header("5. AGENTES SOBRE A API DA AWS")
    agent_dir = os.path.join(lab_root, "agent_lab")
    if not os.path.isdir(agent_dir):
        info(f"agent_lab não encontrado em {agent_dir} — pulando agentes")
        return

    os.environ["ORIENTAI_DATASOURCE"] = "api"
    os.environ["ORIENTAI_API_BASE_URL"] = f"{ctx['base']}/api"
    os.environ["ORIENTAI_API_TOKEN"] = ctx["token"]
    os.environ["ORIENTAI_API_TIMEOUT"] = os.environ.get("ORIENTAI_API_TIMEOUT", "60")
    os.environ.setdefault("AGENTLAB_AGENT_MODE", "deterministic")
    os.environ.setdefault("AGENTLAB_LLM_PROVIDER", "deterministic")
    os.environ.setdefault("AGENTLAB_EMBEDDING_PROVIDER", "tfidf")
    os.environ.setdefault("AGENTLAB_VECTOR_DB", "memory")

    if ollama_up():
        info("Ollama no túnel: http://127.0.0.1:11434")
        os.environ["AGENTLAB_OLLAMA_URL"] = "http://127.0.0.1:11434"
        if os.environ.get("POC_USE_LLM") == "1":
            os.environ["AGENTLAB_LLM_PROVIDER"] = "ollama"
            os.environ["AGENTLAB_AGENT_MODE"] = "llm"
            os.environ["AGENTLAB_EMBEDDING_PROVIDER"] = "ollama"
    else:
        info("Ollama não está no localhost — agentes em modo determinístico (tools na API AWS)")
    if qdrant_up():
        info("Qdrant no túnel: http://127.0.0.1:6333")
        os.environ["AGENTLAB_QDRANT_URL"] = "http://127.0.0.1:6333"
        if os.environ.get("POC_USE_LLM") == "1":
            os.environ["AGENTLAB_VECTOR_DB"] = "qdrant"

    sys.path.insert(0, agent_dir)
    from app.config import get_settings  # noqa: WPS433
    from app.models.common import Actor, Role  # noqa: WPS433
    from app.runtime import Runtime  # noqa: WPS433

    get_settings.cache_clear()
    runtime = Runtime.build()
    health = runtime.health()
    info(
        f"runtime: datasource={health.get('datasource')}  "
        f"llm={health.get('llm')}  embeddings={health.get('embeddings')}  "
        f"vector_db={health.get('vector_db')}"
    )

    group = ctx["group"]
    group_id = str(group["id"])
    coord_payload = ctx["coord"]
    coord = Actor(
        user_id=str(coord_payload.get("usuarioId") or ""),
        role=Role.COORDINATOR,
        name=coord_payload.get("nome") or "Coordenação",
        course_id="SI",
    )
    members = request_json(
        "GET",
        f"{ctx['base']}/api/grupos/{group_id}/membros",
        token=ctx["token"],
    ) or []
    leader = next((m for m in members if m.get("ehLider")), members[0] if members else {})
    student = Actor(
        user_id=str(leader.get("usuarioId") or leader.get("alunoId") or "aluno"),
        role=Role.STUDENT,
        name=leader.get("nome") or "Aluno da massa demo",
        course_id="SI",
        student_id=str(leader.get("alunoId") or ""),
        group_ids=(group_id,),
    )

    show_answer(
        "coordenador · grupos sem orientador",
        runtime.ask(coord, "Quais grupos estão sem orientador?"),
    )
    show_answer(
        "coordenador · critérios",
        runtime.ask(coord, "Quais são os pesos e critérios do match?"),
    )
    backend = runtime.registry.invoke(coord, "get_backend_suggestions", group_id=group_id)
    if backend.ok:
        info("coordenador · get_backend_suggestions (ranking persistido na AWS):")
        rows = backend.data if isinstance(backend.data, list) else []
        seen: set[str] = set()
        unique_rows: list[dict[str, Any]] = []
        for row in rows:
            if str(row.get("status") or "Pendente") not in {"Pendente", "Aprovada"}:
                continue
            key = str(row.get("professorId") or row.get("professorNome") or row.get("ranking"))
            if key in seen:
                continue
            seen.add(key)
            unique_rows.append(row)
        for row in unique_rows[:5]:
            info(
                f"  {row.get('ranking')}. {row.get('professorNome')}  "
                f"score {row.get('score')}  {str(row.get('justificativaIa') or '')[:120]}"
            )
    else:
        info(f"get_backend_suggestions falhou: {backend.error}")

    show_answer(
        f"aluno ({student.name}) · status do grupo",
        runtime.ask(student, "Qual é o status do nosso grupo de TCC e o que ainda falta?"),
    )
    show_answer(
        f"aluno ({student.name}) · matching",
        runtime.ask(student, "Qual professor combina melhor com o nosso projeto?"),
    )
    show_answer(
        "aluno · regras (RAG)",
        runtime.ask(student, "Quantos integrantes o grupo de TCC pode ter?"),
    )

    local = runtime.registry.invoke(coord, "run_matching", group_id=group_id, top_n=5, explain=True)
    if local.ok:
        info("orquestrador local (8 fases) sobre os fatos da API AWS:")
        recs = (local.data or {}).get("recommendations") or []
        for rec in recs[:5]:
            info(
                f"  {rec.get('rank')}. {rec.get('professor_name')}  "
                f"score {rec.get('score')}  ({rec.get('score_0_100')}/100)"
            )
    else:
        info(f"run_matching local falhou: {local.error}")


def main() -> int:
    parser = argparse.ArgumentParser(description="POC OrientAI na AWS")
    parser.add_argument("--base-url", required=True, help="URL do ALB, ex.: http://thesium-alb-....amazonaws.com")
    parser.add_argument("--group", default=None, help="Título ou UUID do grupo (default: Portal de Monitoria)")
    parser.add_argument("--top-n", type=int, default=5)
    parser.add_argument("--skip-agents", action="store_true")
    parser.add_argument("--lab-root", default="")
    args = parser.parse_args()

    base = args.base_url.rstrip("/")
    ctx = section_aws(base, args.group, args.top_n)
    if not args.skip_agents:
        lab_root = args.lab_root or os.environ.get("POC_LAB_ROOT", "")
        try:
            section_agents(ctx, lab_root)
        except Exception as exc:  # noqa: BLE001
            print(f"\nAgentes falharam (o match na AWS já foi gerado): {exc}", file=sys.stderr)

    header("POC CONCLUÍDA")
    info(f"App:     {base}")
    info(f"Swagger: {base}/swagger")
    info(f"Grupo:   {ctx['group'].get('titulo')} ({ctx['group'].get('id')})")
    info("Login:   coordenador@thesium.local / Coord@123")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
