#!/usr/bin/env python3
"""Atualiza a massa de temas/grupos no OrientAI (AWS ou local).

Apaga o lote de grupos/propostas/matches, restaura vagas dos professores e
cria um novo batch com temas alinhados a cada perfil — para testar o Match.

Uso (na pasta NF-infra, infra no ar):
  ./atualizar_massa.sh
  ./atualizar_massa.sh --list
  ./atualizar_massa.sh --keep          # só cria, não apaga
  ./atualizar_massa.sh --no-gerar      # não dispara o ranking
"""

from __future__ import annotations

import argparse
import json
import os
import re
import subprocess
import sys
from pathlib import Path
from typing import Any

_MARCA_LOTE = re.compile(r"\s*\[lote\]\s*", re.IGNORECASE)

RULE = "=" * 72
COORD_EMAIL = os.environ.get("POC_COORD_EMAIL", "coordenador@thesium.local")
COORD_SENHA = os.environ.get("POC_COORD_SENHA", "Coord@123")
ALUNO_SENHA = os.environ.get("POC_ALUNO_SENHA", "Aluno@123")
PROF_SENHA = os.environ.get("POC_PROF_SENHA", "Prof@123")

PROFESSORES: list[dict[str, Any]] = [
    {
        "email": "prof.ana@orientai.local",
        "nome": "Profa. Ana Souza",
        "biografia": "Doutora em IA. Pesquisa em NLP, LLMs e sistemas de recomendação acadêmica.",
        "palavras": "IA, NLP, LLM, matching",
        "vagas": 4,
        "aceita": True,
        "areas": ["Inteligência", "Nuvem"],
        "techs": ["Python", "OpenAI", "TensorFlow", "Azure"],
    },
    {
        "email": "prof.bruno@orientai.local",
        "nome": "Prof. Bruno Lima",
        "biografia": "Mestre em Engenharia de Software. Foco em Clean Architecture, testes e DevOps.",
        "palavras": "arquitetura, testes, .NET, Angular",
        "vagas": 3,
        "aceita": True,
        "areas": ["Engenharia", "Nuvem"],
        "techs": ["C#", "Angular", "Docker", "Azure"],
    },
    {
        "email": "prof.carla@orientai.local",
        "nome": "Profa. Carla Mendes",
        "biografia": "Especialista em bancos de dados, performance e analytics.",
        "palavras": "SQL, Big Data, ETL",
        "vagas": 2,
        "aceita": True,
        "areas": ["Bancos"],
        "techs": ["SQL", "PostgreSQL", "Python"],
    },
    {
        "email": "prof.diego@orientai.local",
        "nome": "Prof. Diego Rocha",
        "biografia": "Segurança da informação e redes. Poucas vagas neste período.",
        "palavras": "segurança, redes, LGPD",
        "vagas": 1,
        "aceita": True,
        "areas": ["Redes"],
        "techs": ["Docker", "Azure", "Python"],
    },
    {
        "email": "prof.elena@orientai.local",
        "nome": "Profa. Elena Dias",
        "biografia": "IHC e design de interfaces educacionais. Não está aceitando orientação neste período.",
        "palavras": "UX, acessibilidade, design",
        "vagas": 3,
        "aceita": False,
        "areas": ["Interação"],
        "techs": ["Angular", "React"],
    },
]
ROOT = Path(__file__).resolve().parent

# Cada item vira um grupo + proposta. `aluno` é o líder (um por grupo: índice único).
# `alvo` é o professor que o ranking deve favorecer (para a demo).
BATCH: list[dict[str, Any]] = [
    {
        "aluno": "aluno.ana@orientai.local",
        "alvo": "Profa. Ana Souza",
        "titulo": "Agente NLP para pareceres de TCC",
        "matricula": "2024001",
        "curso": "Ciência da Computação",
        "turma": "CC 2026.1",
        "colegas": ["aluno.henrique@orientai.local"],
        "tema": "LLM que classifica e resume pareceres de orientação",
        "resumo": "Usar modelos de linguagem para triar pareceres, extrair critérios e sugerir devolutivas.",
        "palavras": "NLP, LLM, parecer, recomendação, IA",
        "problema": "Pareceres de TCC são longos e inconsistentes; a coordenação perde tempo triando.",
        "objetivo": "Classificar pareceres e gerar rascunho de devolutiva com rastreio do critério.",
        "area": "Inteligência",
        "techs": ["Python", "OpenAI", "TensorFlow"],
    },
    {
        "aluno": "aluno.bruno@orientai.local",
        "alvo": "Prof. Bruno Lima",
        "titulo": "Pipeline .NET de qualidade para monorepo",
        "matricula": "2024002",
        "curso": "Ciência da Computação",
        "turma": "CC 2026.1",
        "tema": "Clean Architecture, testes e DevOps em API acadêmica",
        "resumo": "Padronizar arquitetura, cobertura e deploy contínuo de um ERP de TCC em C# e Angular.",
        "palavras": "arquitetura, testes, .NET, Angular, DevOps",
        "problema": "O monorepo cresce sem contratos claros entre API, Angular e pipeline.",
        "objetivo": "Entregar template de Clean Architecture com testes e Docker.",
        "area": "Engenharia",
        "techs": ["C#", "Angular", "Docker"],
    },
    {
        "aluno": "aluno.camila@orientai.local",
        "alvo": "Profa. Carla Mendes",
        "titulo": "Warehouse acadêmico e ETL noturno",
        "matricula": "2024003",
        "curso": "Ciência da Computação",
        "turma": "CC 2026.1",
        "tema": "Modelagem dimensional e pipelines de notas e frequência",
        "resumo": "Consolidar bases da IES num DW com ETL auditável e consultas de desempenho.",
        "palavras": "SQL, ETL, Big Data, warehouse, analytics",
        "problema": "Notas e frequência ficam em silos; relatórios saem manuais.",
        "objetivo": "Prototipar DW + ETL com SQL Server/PostgreSQL e Python.",
        "area": "Bancos",
        "techs": ["SQL Server", "PostgreSQL", "Python"],
    },
    {
        "aluno": "aluno.diego@orientai.local",
        "alvo": "Prof. Diego Rocha",
        "titulo": "SOC acadêmico e evidências LGPD",
        "matricula": "2024004",
        "curso": "Sistemas de Informação",
        "turma": "SI 2026.1",
        "tema": "Monitoramento de acesso e trilhas de consentimento",
        "resumo": "Montar um mini-SOC e um módulo de consentimento/anonimização para dados de alunos.",
        "palavras": "segurança, LGPD, redes, auditoria, privacidade",
        "problema": "A IES não consegue evidenciar consentimento nem detectar acesso indevido.",
        "objetivo": "Dashboard de eventos de segurança e log de base legal.",
        "area": "Redes",
        "techs": ["Docker", "Azure", "Python"],
    },
    {
        "aluno": "aluno.eduarda@orientai.local",
        "alvo": "Profa. Elena Dias",
        "titulo": "Studio de UX acessível para AVA",
        "matricula": "2024005",
        "curso": "Sistemas de Informação",
        "turma": "SI 2026.1",
        "tema": "Interfaces educacionais com teste de usabilidade e WCAG",
        "resumo": "Redesenhar fluxos do AVA com prototipação, teste com alunos e checklist de acessibilidade.",
        "palavras": "UX, acessibilidade, IHC, design, educação",
        "problema": "O AVA atual falha em leitores de tela e em jornadas de matrícula.",
        "objetivo": "Entregar protótipo Angular/React validado com 8 alunos.",
        "area": "Interação",
        "techs": ["Angular", "React"],
    },
    {
        "aluno": "aluno.gabriela@orientai.local",
        "alvo": "Profa. Ana Souza",
        "titulo": "Chatbot institucional com handoff",
        "matricula": "2024007",
        "curso": "Ciência da Computação",
        "turma": "CC 2026.1",
        "tema": "FAQ da coordenação com NLP e transferência humana",
        "resumo": "Bot que responde dúvidas de prazo/documento e escala para a secretaria quando não souber.",
        "palavras": "chatbot, NLP, atendimento, FAQ, LLM",
        "problema": "A coordenação responde as mesmas perguntas por e-mail todo semestre.",
        "objetivo": "MVP de chatbot com base FAQ e fila de handoff.",
        "area": "Inteligência",
        "techs": ["Python", "OpenAI", "Angular"],
    },
    {
        "aluno": "aluno.felipe@orientai.local",
        "alvo": "Prof. Bruno Lima",
        "titulo": "Observabilidade da API de match",
        "matricula": "2024006",
        "curso": "Ciência da Computação",
        "turma": "CC 2026.1",
        "tema": "Métricas, traces e health do ranking de orientadores",
        "resumo": "Instrumentar a API .NET e o sidecar para o coordenador ver latência do match e falhas do Qdrant.",
        "palavras": "observabilidade, .NET, Docker, DevOps, match",
        "problema": "Quando o match falha, só aparece 'Falha ao gerar' sem causa.",
        "objetivo": "Painel de latência, erros e fallback heurístico.",
        "area": "Nuvem",
        "techs": ["C#", "Docker", "Azure"],
    },
]


def header(title: str) -> None:
    print(f"\n{RULE}\n{title}\n{RULE}", flush=True)


def sem_marca_lote(texto: str) -> str:
    """O título público não carrega a etiqueta interna [lote]."""
    return _MARCA_LOTE.sub(" ", texto or "").strip()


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
    import urllib.error
    import urllib.request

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
        detail = exc.read().decode("utf-8", errors="replace")[:1200]
        raise RuntimeError(f"{method} {url} → {exc.code}: {detail or exc.reason}") from exc


def login(base: str, email: str, senha: str) -> str:
    payload = request_json(
        "POST",
        f"{base}/api/auth/login",
        body={"email": email, "senha": senha},
        timeout=20,
    )
    if not isinstance(payload, dict) or not payload.get("token"):
        fail(f"login sem token para {email}: {payload}")
    return str(payload["token"])


def find_named(items: list[dict[str, Any]], *needles: str) -> dict[str, Any]:
    for needle in needles:
        n = needle.lower()
        for item in items:
            if n in str(item.get("nome") or "").lower():
                return item
    fail(f"não achei no catálogo: {needles}")


def find_professor(profs: list[dict[str, Any]], nome: str) -> dict[str, Any]:
    for p in profs:
        if nome.lower() in str(p.get("nome") or "").lower():
            return p
    fail(f"professor não encontrado: {nome}")


def reset_via_sql() -> None:
    inventory = ROOT / "inventory.ini"
    sql_file = ROOT / "sql" / "reset-massa.sql"
    if not inventory.exists():
        fail(f"{inventory} ausente — rode a partir de NF-infra com a AWS no ar")
    if not sql_file.exists():
        fail(f"{sql_file} ausente")

    play_src = """
- name: Resetar massa de temas no SQL Server
  hosts: database
  gather_facts: false
  become: true
  tasks:
    - name: Copiar SQL
      ansible.builtin.copy:
        src: "{{ playbook_dir }}/sql/reset-massa.sql"
        dest: /tmp/orientai-reset-massa.sql
        mode: "0644"

    - name: Executar no container
      ansible.builtin.shell: |
        set +H
        set -euo pipefail
        docker cp /tmp/orientai-reset-massa.sql sqlserver-container:/tmp/orientai-reset-massa.sql
        SQLCMD=""
        for c in /opt/mssql-tools18/bin/sqlcmd /opt/mssql-tools/bin/sqlcmd; do
          if docker exec sqlserver-container test -x "$c"; then SQLCMD="$c"; break; fi
        done
        if [ -z "$SQLCMD" ]; then
          echo "sqlcmd não encontrado no container" >&2
          exit 1
        fi
        docker exec -e SQLCMDPASSWORD="{{ sql_sa_password }}" sqlserver-container \
          "$SQLCMD" -b -S localhost -U sa -C -d {{ sql_database }} \
          -i /tmp/orientai-reset-massa.sql
      args:
        executable: /bin/bash
      register: sql_out
      changed_when: true

    - name: Mostrar contagem
      ansible.builtin.debug:
        var: sql_out.stdout
""".lstrip()

    play = ROOT / "reset-massa-play.yaml"
    try:
        play.write_text(play_src, encoding="utf-8")
        info("apagando grupos, propostas, matches e restaurando vagas…")
        proc = subprocess.run(
            ["ansible-playbook", "-i", str(inventory), str(play)],
            cwd=str(ROOT),
            check=False,
        )
        if proc.returncode != 0:
            fail("reset SQL falhou (ansible). Veja o log acima.")
    finally:
        if play.exists():
            play.unlink()


def list_state(base: str, token: str) -> list[dict[str, Any]]:
    groups = request_json("GET", f"{base}/api/grupos", token=token) or []
    profs = request_json("GET", f"{base}/api/professores", token=token) or []
    header("Grupos atuais")
    if not groups:
        info("(nenhum)")
    for g in groups:
        info(f"{g.get('status'):<22}  {g.get('titulo')}  ·  {g.get('tema')}")
    header("Professores / vagas")
    for p in profs:
        aceita = "aceita" if p.get("aceitaOrientacao") else "não aceita"
        info(f"{p.get('nome'):<24}  vagas={p.get('vagasDisponiveis')}  {aceita}  ·  {', '.join(p.get('areas') or [])}")
    return groups


def preencher_professores(base: str, areas: list[dict[str, Any]], techs: list[dict[str, Any]]) -> None:
    header("Perfis dos professores")
    for prof in PROFESSORES:
        token = login(base, prof["email"], PROF_SENHA)
        request_json(
            "PUT",
            f"{base}/api/professores/me/perfil",
            token=token,
            body={
                "biografia": prof["biografia"],
                "palavrasChave": prof["palavras"],
                "vagasDisponiveis": prof["vagas"],
                "aceitaOrientacao": prof["aceita"],
                "areaIds": [find_named(areas, area)["id"] for area in prof["areas"]],
                "tecnologiaIds": [find_named(techs, tech)["id"] for tech in prof["techs"]],
            },
        )
        info(f"ok  {prof['nome']}  ·  {prof['vagas']} vaga(s)")


def preencher_aluno(base: str, item: dict[str, Any], token: str) -> str:
    perfil = request_json("GET", f"{base}/api/alunos/me", token=token)
    request_json(
        "PUT",
        f"{base}/api/alunos/me/perfil",
        token=token,
        body={
            "matricula": item["matricula"],
            "curso": item["curso"],
            "turma": item["turma"],
        },
    )
    return str(perfil["id"])


def incluir_colegas(base: str, grupo_id: str, lider_token: str, emails: list[str]) -> None:
    for email in emails:
        colega_token = login(base, email, ALUNO_SENHA)
        colega = request_json("GET", f"{base}/api/alunos/me", token=colega_token)
        request_json(
            "PUT",
            f"{base}/api/alunos/me/perfil",
            token=colega_token,
            body={"matricula": "2024008", "curso": "Sistemas de Informação", "turma": "SI 2026.1"},
        )
        request_json(
            "POST",
            f"{base}/api/grupos/{grupo_id}/membros",
            token=lider_token,
            body={"alunoId": colega["id"]},
        )
        info(f"    colega {colega.get('nome')} entrou no grupo")


def create_batch(base: str, coord_token: str) -> list[dict[str, Any]]:
    areas = request_json("GET", f"{base}/api/areas-pesquisa", token=coord_token) or []
    techs = request_json("GET", f"{base}/api/tecnologias", token=coord_token) or []
    profs = request_json("GET", f"{base}/api/professores", token=coord_token) or []
    created: list[dict[str, Any]] = []

    header("Criando temas")
    preencher_professores(base, areas, techs)
    for item in BATCH:
        titulo = sem_marca_lote(item["titulo"])
        tema = sem_marca_lote(item["tema"])
        resumo = sem_marca_lote(item["resumo"])
        problema = sem_marca_lote(item["problema"])
        objetivo = sem_marca_lote(item["objetivo"])
        palavras = sem_marca_lote(item["palavras"])
        aluno_token = login(base, item["aluno"], ALUNO_SENHA)
        aluno_id = preencher_aluno(base, item, aluno_token)
        grupo = request_json(
            "POST",
            f"{base}/api/grupos",
            token=aluno_token,
            body={
                "titulo": titulo,
                "tema": tema,
                "resumo": resumo,
                "palavrasChave": palavras,
            },
        )
        incluir_colegas(base, grupo["id"], aluno_token, item.get("colegas") or [])
        info(f"    aluno {aluno_id} ligado a {titulo}")
        area = find_named(areas, item["area"])
        tech_ids = [find_named(techs, t)["id"] for t in item["techs"]]
        alvo = find_professor(profs, item["alvo"])
        proposta = request_json(
            "POST",
            f"{base}/api/propostas",
            token=aluno_token,
            body={
                "grupoId": grupo["id"],
                "titulo": titulo,
                "problema": problema,
                "objetivo": objetivo,
                "resumo": resumo,
                "areaPrincipalId": area["id"],
                "preferenciaProfessorId": alvo["id"],
                "tecnologiaIds": tech_ids,
            },
        )
        request_json("POST", f"{base}/api/propostas/{proposta['id']}/enviar", token=aluno_token)
        created.append({**item, "grupoId": grupo["id"], "propostaId": proposta["id"], "alvoId": alvo["id"]})
        info(f"ok  {titulo}  → preferência {item['alvo']}")
    return created


def generate_matches(base: str, coord_token: str, created: list[dict[str, Any]]) -> None:
    header("Gerando ranking (embeddings + Qdrant)")
    for item in created:
        ranking = request_json(
            "POST",
            f"{base}/api/matches/grupos/{item['grupoId']}/gerar",
            token=coord_token,
            body={"topN": 5},
            timeout=180,
        ) or []
        top = ranking[0] if ranking else {}
        flag = "  ← alvo" if str(top.get("professorId")) == str(item["alvoId"]) else ""
        info(
            f"{item['titulo'][:42]:<42}  "
            f"#1 {top.get('professorNome', '—')} {top.get('score', '—')}{flag}"
        )


def parse_args() -> argparse.Namespace:
    p = argparse.ArgumentParser(description="Resetar e recriar o lote de temas do OrientAI")
    p.add_argument("--base-url", default=os.environ.get("APP_URL", ""), help="URL do ALB ou http://localhost:5000")
    p.add_argument("--list", action="store_true", help="Só lista grupos e professores")
    p.add_argument("--keep", action="store_true", help="Não apaga a massa atual")
    p.add_argument("--no-gerar", action="store_true", help="Cria temas sem disparar o match")
    return p.parse_args()


def main() -> int:
    args = parse_args()
    base = (args.base_url or "").rstrip("/")
    if not base:
        fail("passe --base-url ou APP_URL (ex.: http://thesium-alb-….amazonaws.com)")

    header(f"Massa de temas  ·  {base}")
    coord = login(base, COORD_EMAIL, COORD_SENHA)
    list_state(base, coord)
    if args.list:
        return 0

    if not args.keep:
        reset_via_sql()
        info("SQL ok — grupos zerados, vagas restauradas")

    created = create_batch(base, coord)
    if not args.no_gerar:
        generate_matches(base, coord, created)
    list_state(base, coord)
    header("Pronto")
    info(f"{len(created)} tema(s) no lote. Login: {COORD_EMAIL} / {COORD_SENHA}")
    info("No site: Ciclo TCC → Match")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
