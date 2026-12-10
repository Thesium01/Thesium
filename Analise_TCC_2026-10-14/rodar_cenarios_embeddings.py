#!/usr/bin/env python3
"""Roda os cenários da matriz Thesium nos embeddings Ollama, Voyage e Jina.

A massa vem de base_dados/Base_Thesium.json. Os cenários de conteúdo usam o
mesmo recorte do ranking (tema, tecnologia, experiência). Os de cadastro
(vagas, turmas, convites) são conferidos na base e não chamam modelo.

Cada chamada HTTP entra no registro: tokens, tempo e USD de lista.
"""

from __future__ import annotations

import argparse
import json
import math
import os
import time
import urllib.error
import urllib.request
from collections import defaultdict
from datetime import datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parent
BASE_PATH = ROOT / "base_dados" / "Base_Thesium.json"
CENARIOS_PATH = ROOT / "05_Matriz_de_cenarios.csv"
OUT_DIR = ROOT / "resultados"

# Cenários cujo texto entra no embedding. O restante é cadastro.
CENARIOS_TEXTO = {
    "S01", "S02", "S03", "S04", "S05", "S06", "S07", "S08", "S09",
    "S10", "S11", "S12", "S13", "S14", "S15", "S16", "S17", "S18", "S19",
}

PRECO_PADRAO = {
    "ollama": 0.0,
    "voyage": 0.02,
    "jina": 0.05,
}
MODELO_PADRAO = {
    "ollama": "nomic-embed-text",
    "voyage": "voyage-4-lite",
    "jina": "jina-embeddings-v5-text-small",
}


def juntar(*partes: str) -> str:
    return " ".join(p.strip() for p in partes if p and p.strip())


def estimar_tokens(textos: list[str]) -> int:
    return max(1, math.ceil(sum(len(t) for t in textos) / 4))


def cosseno(a: list[float], b: list[float]) -> float:
    if not a or not b or len(a) != len(b):
        return 0.0
    dot = sum(x * y for x, y in zip(a, b))
    na = math.sqrt(sum(x * x for x in a))
    nb = math.sqrt(sum(y * y for y in b))
    if na == 0.0 or nb == 0.0:
        return 0.0
    return max(0.0, min(1.0, dot / (na * nb)))


def ler_tokens(payload: dict) -> int | None:
    usage = payload.get("usage") or {}
    for chave in ("total_tokens", "prompt_tokens"):
        if isinstance(usage.get(chave), int):
            return usage[chave]
    if isinstance(payload.get("prompt_eval_count"), int):
        return payload["prompt_eval_count"]
    return None


def post_json(url: str, body: dict, api_key: str | None, timeout: int) -> tuple[dict, float]:
    data = json.dumps(body).encode("utf-8")
    headers = {"Content-Type": "application/json"}
    if api_key:
        headers["Authorization"] = f"Bearer {api_key}"
    request = urllib.request.Request(url, data=data, headers=headers, method="POST")
    inicio = time.perf_counter()
    espera = 20
    for tentativa in range(6):
        try:
            with urllib.request.urlopen(request, timeout=timeout) as response:
                payload = json.loads(response.read().decode("utf-8"))
            return payload, time.perf_counter() - inicio
        except urllib.error.HTTPError as exc:
            if exc.code != 429 or tentativa == 5:
                raise
            time.sleep(espera)
            espera = min(espera * 2, 60)


class Provedor:
    def __init__(self, nome: str) -> None:
        self.nome = nome
        self.modelo = os.environ.get(f"{nome.upper()}_EMBED_MODEL", MODELO_PADRAO[nome])
        self.preco = float(os.environ.get(f"{nome.upper()}_USD_PER_MILLION", PRECO_PADRAO[nome]))
        self.chamadas: list[dict] = []
        self.erro: str | None = None
        self.vetores: dict[str, list[list[float]]] = {}

    @property
    def tokens(self) -> int:
        return sum(c["tokens"] for c in self.chamadas)

    @property
    def segundos(self) -> float:
        return sum(c["segundos"] for c in self.chamadas)

    @property
    def usd(self) -> float:
        cobrados = sum(c["tokens"] for c in self.chamadas if c["papel"] != "nao-executado")
        return cobrados / 1_000_000 * self.preco


def fatiar(textos: list[str], tamanho: int) -> list[list[str]]:
    return [textos[i : i + tamanho] for i in range(0, len(textos), tamanho)]


def embed_ollama(provedor: Provedor, textos: list[str], papel: str, timeout: int) -> list[list[float]]:
    base = os.environ.get("OLLAMA_BASE_URL", "http://127.0.0.1:11434").rstrip("/")
    if base.endswith("/v1"):
        base = base[:-3]
    vetores: list[list[float]] = []
    for lote in fatiar(textos, 32):
        payload, segundos = post_json(
            f"{base}/api/embed",
            {"model": provedor.modelo, "input": lote},
            None,
            timeout,
        )
        linhas = payload.get("embeddings") or []
        if len(linhas) != len(lote):
            raise RuntimeError(f"Ollama devolveu {len(linhas)} vetores para {len(lote)} textos")
        tokens = ler_tokens(payload)
        origem = "resposta" if tokens is not None else "estimado"
        provedor.chamadas.append(
            {
                "papel": papel,
                "textos": len(lote),
                "tokens": tokens if tokens is not None else estimar_tokens(lote),
                "origem_tokens": origem,
                "segundos": round(segundos, 4),
            }
        )
        vetores.extend(linhas)
    return vetores


def embed_remoto(
    provedor: Provedor,
    textos: list[str],
    papel: str,
    timeout: int,
) -> list[list[float]]:
    if provedor.nome == "voyage":
        url = os.environ.get("VOYAGE_BASE_URL", "https://api.voyageai.com/v1").rstrip("/") + "/embeddings"
        chave = os.environ.get("VOYAGE_API_KEY", "").strip()
        extra = {"input_type": "query" if papel == "consulta" else "document"}
        env_ausente = "VOYAGE_API_KEY"
    else:
        url = os.environ.get("JINA_BASE_URL", "https://api.jina.ai/v1").rstrip("/") + "/embeddings"
        chave = os.environ.get("JINA_API_KEY", "").strip()
        extra = {"task": "retrieval.query" if papel == "consulta" else "retrieval.passage"}
        env_ausente = "JINA_API_KEY"
    if not chave:
        raise RuntimeError(f"chave ausente ({env_ausente})")

    vetores: list[list[float] | None] = [None] * len(textos)
    offset = 0
    for lote in fatiar(textos, 64):
        payload, segundos = post_json(
            url,
            {"model": provedor.modelo, "input": lote, **extra},
            chave,
            timeout,
        )
        data = payload.get("data") or []
        if len(data) != len(lote):
            raise RuntimeError(f"{provedor.nome} devolveu {len(data)} vetores para {len(lote)} textos")
        for i, item in enumerate(data):
            indice = item.get("index", i)
            vetores[offset + indice] = item["embedding"]
        tokens = ler_tokens(payload)
        provedor.chamadas.append(
            {
                "papel": papel,
                "textos": len(lote),
                "tokens": tokens if tokens is not None else estimar_tokens(lote),
                "origem_tokens": "resposta" if tokens is not None else "estimado",
                "segundos": round(segundos, 4),
            }
        )
        offset += len(lote)
    if any(v is None for v in vetores):
        raise RuntimeError(f"{provedor.nome} deixou vetor sem índice")
    return vetores  # type: ignore[return-value]


def textos_proposta(proposta: dict, area: str, tecnologias: list[str]) -> list[str]:
    chaves = " ".join(proposta.get("palavras_chave") or [])
    tema = juntar(proposta.get("titulo", ""), proposta.get("tema", ""), proposta.get("resumo", ""), chaves, proposta.get("objetivo", ""), area)
    tec = ", ".join(tecnologias) or tema
    exp = juntar(proposta.get("tema", ""), proposta.get("resumo", ""), proposta.get("objetivo", ""), chaves)
    return [tema, tec, exp]


def textos_professor(professor: dict, areas: list[str], tecnologias: list[str]) -> list[str]:
    chaves = " ".join(professor.get("palavras_chave") or [])
    tema = juntar(professor.get("nome", ""), ", ".join(areas), chaves, professor.get("biografia", ""))
    tec = ", ".join(tecnologias) or tema
    exp = juntar(professor.get("biografia", ""), chaves, ", ".join(areas), ", ".join(tecnologias))
    return [tema, tec, exp]


def carregar() -> dict:
    with BASE_PATH.open(encoding="utf-8") as handle:
        return json.load(handle)


def indice_nome(itens: list[dict]) -> dict[str, str]:
    return {item["id"]: item.get("nome") or item.get("codigo", "") for item in itens}


def montar_textos(base: dict) -> tuple[list[dict], list[dict], list[str], list[str]]:
    areas = indice_nome(base["catalogos"]["areas"])
    tecnologias = indice_nome(base["catalogos"]["tecnologias"])
    propostas = []
    blocos_consulta: list[str] = []
    for proposta in base["propostas"]:
        nomes_tec = [tecnologias[i] for i in proposta.get("tecnologia_ids") or [] if i in tecnologias]
        area = areas.get(proposta.get("area_principal_id", ""), "")
        textos = textos_proposta(proposta, area, nomes_tec)
        propostas.append(proposta)
        blocos_consulta.extend(textos)

    professores = []
    blocos_doc: list[str] = []
    for professor in base["professores"]:
        nomes_area = [areas[a["area_id"]] for a in professor.get("areas") or [] if a.get("area_id") in areas]
        nomes_tec = [tecnologias[t["tecnologia_id"]] for t in professor.get("tecnologias") or [] if t.get("tecnologia_id") in tecnologias]
        textos = textos_professor(professor, nomes_area, nomes_tec)
        professores.append(professor)
        blocos_doc.extend(textos)
    return propostas, professores, blocos_consulta, blocos_doc


def ranquear(consulta: list[list[float]], documentos: list[list[list[float]]]) -> list[tuple[int, float]]:
    notas = []
    for i, doc in enumerate(documentos):
        parcial = [cosseno(consulta[k], doc[k]) for k in range(3)]
        notas.append((i, sum(parcial) / 3))
    notas.sort(key=lambda item: item[1], reverse=True)
    return notas


def conferir_cadastro(base: dict) -> list[dict]:
    professores = base["professores"]
    alunos = base["alunos"]
    grupos = {g["id"]: g for g in base["grupos"]}
    membros = base["membros"]
    convites = base["convites"]
    propostas = base["propostas"]
    turmas = {t["id"]: t for t in base["catalogos"]["turmas"]}
    areas = {a["id"] for a in base["catalogos"]["areas"]}
    tecnologias = {t["id"] for t in base["catalogos"]["tecnologias"]}
    membros_par = {(m["grupo_id"], m["aluno_id"]) for m in membros}

    tamanhos = defaultdict(int)
    for grupo in grupos.values():
        tamanhos[grupo["quantidade_membros"]] += 1
    cursos_ok = all(turmas[a["turma_id"]]["curso_id"] == a["curso_id"] for a in alunos)
    inter = [
        g["codigo"]
        for g in grupos.values()
        if "S26" in g.get("cenario_ids", [])
    ]
    zero = [p["codigo"] for p in professores if p.get("vagas_disponiveis") == 0]
    sem_aceite = [p["codigo"] for p in professores if not p.get("aceita_orientacao")]
    inativos_prof = [p["codigo"] for p in professores if not p.get("usuario_ativo")]
    cargas = sorted({p.get("carga_atual") for p in professores})
    inativos_aluno = [a["codigo"] for a in alunos if not a.get("usuario_ativo")]
    convite_ok = all(
        (c["grupo_id"], c["aluno_id"]) not in membros_par and c["status"] in {"Pendente", "Recusado"}
        for c in convites
    )
    titulo_ok = all(grupos[p["grupo_id"]]["titulo"] == p["titulo"] and grupos[p["grupo_id"]]["resumo"] == p["resumo"] for p in propostas)
    catalogo_ok = all(
        p["area_principal_id"] in areas and all(t in tecnologias for t in p.get("tecnologia_ids") or [])
        for p in propostas
    )
    return [
        {"id": "S20", "resultado": f"{len(zero)} professor(es) com zero vagas: {', '.join(zero) or 'nenhum'}"},
        {"id": "S21", "resultado": f"{len(sem_aceite)} sem aceite: {', '.join(sem_aceite) or 'nenhum'}"},
        {"id": "S22", "resultado": f"{len(inativos_prof)} inativo(s): {', '.join(inativos_prof) or 'nenhum'}"},
        {"id": "S23", "resultado": f"cargas distintas registradas: {', '.join(str(c) for c in cargas)}"},
        {"id": "S24", "resultado": "individual/dupla/trio/quarteto = " + ", ".join(f"{k}:{tamanhos[k]}" for k in (1, 2, 3, 4))},
        {"id": "S25", "resultado": "turma pertence ao curso" if cursos_ok else "há turma fora do curso"},
        {"id": "S26", "resultado": f"{len(inter)} grupo(s) interdisciplinares marcados"},
        {"id": "S27", "resultado": f"{len(convites)} convites fora da equipe confirmada" if convite_ok else "convite misturado com membro"},
        {"id": "S28", "resultado": f"alunos inativos: {', '.join(inativos_aluno) or 'nenhum'}"},
        {"id": "S29", "resultado": "título e resumo iguais no grupo e na proposta" if titulo_ok else "divergência de título ou resumo"},
        {"id": "S30", "resultado": "áreas e tecnologias apontam para o catálogo" if catalogo_ok else "referência fora do catálogo"},
    ]


def ler_matriz() -> list[dict]:
    linhas = []
    with CENARIOS_PATH.open(encoding="utf-8-sig") as handle:
        cabecalho = handle.readline().strip().split(";")
        for bruta in handle:
            if not bruta.strip():
                continue
            colunas = bruta.rstrip("\n").split(";")
            linhas.append(dict(zip(cabecalho, colunas)))
    return linhas


def markdown(
    quando: str,
    provedores: list[Provedor],
    matriz: list[dict],
    rankings: dict[str, dict[str, list[tuple[str, float]]]],
    cadastro: list[dict],
    propostas: list[dict],
    professores: list[dict],
) -> str:
    por_id = {c["cenario_id"]: c for c in matriz}
    linhas = [
        "# Cenários da base nos embeddings",
        "",
        f"Execução: {quando}",
        "",
        "A base não traz orientador esperado. A tabela mostra quem ficou em primeiro em cada modelo, não um gabarito.",
        "Tokens, tempo e dólares cobrem as chamadas desta execução. Cenário repetido não gera chamada nova.",
        "Ollama custa 0 por token. Voyage e Jina usam a tarifa de lista; crédito grátis e imposto ficam de fora.",
        "A tarifa da Jina (0,05 USD/1M) é a de catálogo de outubro de 2026.",
        "",
        "## Uso dos modelos",
        "",
        "| Provedor | Modelo | Chamadas | Textos | Tokens | Origem | Tempo (s) | USD / 1M | USD desta execução |",
        "| --- | --- | ---: | ---: | ---: | --- | ---: | ---: | ---: |",
    ]
    for provedor in provedores:
        textos = sum(c["textos"] for c in provedor.chamadas)
        origens = ", ".join(sorted({c["origem_tokens"] for c in provedor.chamadas})) or "—"
        erro = f" ({provedor.erro})" if provedor.erro else ""
        linhas.append(
            f"| {provedor.nome} | {provedor.modelo}{erro} | {len(provedor.chamadas)} | {textos} | {provedor.tokens} | {origens} | {provedor.segundos:.2f} | {provedor.preco:.4f} | {provedor.usd:.6f} |"
        )
    if any(p.erro for p in provedores):
        linhas.append("")
        linhas.append("Linha com erro não foi cobrada. O token estimado só mede o tamanho do texto que seria enviado.")

    linhas += ["", "## Cenários de conteúdo", ""]
    for codigo in sorted(CENARIOS_TEXTO):
        meta = por_id.get(codigo, {})
        titulo = meta.get("cenario_a_criar", codigo)
        linhas.append(f"### {codigo} — {titulo}")
        linhas.append("")
        linhas.append(meta.get("criterio_de_consistencia", ""))
        linhas.append("")
        marcadas = [p for p in propostas if codigo in p.get("cenario_ids", [])]
        profs = [p for p in professores if codigo in p.get("cenario_ids", [])]
        if not marcadas and not profs:
            linhas.append("A base não marca registros neste cenário. Nenhuma chamada extra foi feita.")
            linhas.append("")
            continue
        if marcadas:
            linhas.append(f"Propostas marcadas: {len(marcadas)}.")
            linhas.append("")
            cab = "| Proposta | Título | " + " | ".join(p.nome for p in provedores) + " |"
            linhas.append(cab)
            linhas.append("| --- | --- | " + " | ".join("---" for _ in provedores) + " |")
            for proposta in marcadas:
                celulas = []
                for provedor in provedores:
                    topo = rankings.get(provedor.nome, {}).get(proposta["codigo"])
                    if not topo:
                        celulas.append("—")
                    else:
                        nome, nota = topo[0]
                        celulas.append(f"{nome} ({nota:.0f})")
                linhas.append(f"| {proposta['codigo']} | {proposta['titulo']} | " + " | ".join(celulas) + " |")
            linhas.append("")
        if profs and not marcadas:
            linhas.append(
                "Perfis incluídos no embedding dos documentos: "
                + ", ".join(f"{p['codigo']} {p['nome']}" for p in profs)
                + "."
            )
            linhas.append("")
    linhas += ["## Cenários de cadastro", "", "Estes itens não chamam modelo. Tokens e dólares permanecem os da tabela de uso.", ""]
    linhas.append("| Cenário | O que a base mostra |")
    linhas.append("| --- | --- |")
    for item in cadastro:
        meta = por_id.get(item["id"], {})
        linhas.append(f"| {item['id']} {meta.get('cenario_a_criar', '')} | {item['resultado']} |")
    linhas.append("")
    return "\n".join(linhas)


def medir_par(provedor: Provedor, consulta: list[str], documento: list[str], timeout: int) -> dict:
    antes = len(provedor.chamadas)
    try:
        if provedor.nome == "ollama":
            vetor_consulta = embed_ollama(provedor, consulta, "consulta", timeout)
            vetor_documento = embed_ollama(provedor, documento, "documento", timeout)
        else:
            vetor_consulta = embed_remoto(provedor, consulta, "consulta", timeout)
            vetor_documento = embed_remoto(provedor, documento, "documento", timeout)
    except (urllib.error.URLError, TimeoutError, RuntimeError, json.JSONDecodeError, KeyError) as exc:
        provedor.erro = str(exc)
        return {"erro": str(exc), "nota": None, "tokens": 0, "segundos": 0.0, "usd": 0.0, "dimensao": 0, "origem": "—"}

    novas = provedor.chamadas[antes:]
    tokens = sum(c["tokens"] for c in novas)
    segundos = sum(c["segundos"] for c in novas)
    origens = ", ".join(sorted({c["origem_tokens"] for c in novas}))
    nota = sum(cosseno(vetor_consulta[k], vetor_documento[k]) for k in range(3)) / 3 * 100
    return {
        "erro": None,
        "nota": nota,
        "tokens": tokens,
        "segundos": segundos,
        "usd": tokens / 1_000_000 * provedor.preco,
        "dimensao": len(vetor_consulta[0]) if vetor_consulta and vetor_consulta[0] else 0,
        "origem": origens,
    }


def escolher_pares(propostas: list[dict], professores: list[dict]) -> list[dict]:
    por_codigo_prof = {p["codigo"]: p for p in professores}
    proposta = next(p for p in propostas if p["codigo"] == "PR001")
    return [
        {
            "id": "melhor",
            "titulo": "Melhor cenário",
            "regra": "Professor altamente aderente. O modelo com a nota mais alta é o mais preciso.",
            "proposta": proposta,
            "professor": por_codigo_prof["P001"],
            "porque": "PR001 é recuperação semântica de orientadores. P001 Helena Duarte é a especialista central de PLN e recuperação de informação.",
        },
        {
            "id": "medio",
            "titulo": "Cenário médio",
            "regra": "Professor mediamente aderente. O modelo cuja nota fica mais perto da média dos três é o mais preciso.",
            "proposta": proposta,
            "professor": por_codigo_prof["P013"],
            "porque": "P013 Joana Peixoto cobre a mesma família (IA e PLN), mas em classificação e mineração de opinião, não em busca.",
        },
        {
            "id": "pior",
            "titulo": "Pior cenário",
            "regra": "Professor praticamente nada aderente. O modelo com a nota mais baixa é o mais preciso.",
            "proposta": proposta,
            "professor": por_codigo_prof["P011"],
            "porque": "P011 Marina Seixas atua em jogos, interação imersiva e renderização, fora da recuperação textual da proposta.",
        },
    ]


def ranking_aderencia(medicoes: dict[str, dict[str, dict]], provedores: list[str]) -> dict[str, list[str]]:
    def ok(cenario: str) -> list[str]:
        return [nome for nome in provedores if medicoes[cenario][nome]["erro"] is None]

    ordem: dict[str, list[str]] = {}
    bons = ok("melhor")
    ordem["melhor"] = sorted(bons, key=lambda nome: medicoes["melhor"][nome]["nota"], reverse=True)
    medios = ok("medio")
    if medios:
        media = sum(medicoes["medio"][nome]["nota"] for nome in medios) / len(medios)
        ordem["medio"] = sorted(medios, key=lambda nome: abs(medicoes["medio"][nome]["nota"] - media))
        ordem["media_notas"] = [f"{media:.2f}"]
    else:
        ordem["medio"] = []
        ordem["media_notas"] = []
    ruins = ok("pior")
    ordem["pior"] = sorted(ruins, key=lambda nome: medicoes["pior"][nome]["nota"])
    pontos = {nome: 0 for nome in provedores}
    for cenario in ("melhor", "medio", "pior"):
        for posicao, nome in enumerate(ordem[cenario]):
            pontos[nome] += max(0, len(ordem[cenario]) - posicao)
    ordem["final"] = sorted((n for n in provedores if pontos[n] > 0), key=lambda nome: (-pontos[nome], nome))
    ordem["pontos"] = [f"{nome}:{pontos[nome]}" for nome in ordem["final"]]
    return ordem


def markdown_aderencia(
    quando: str,
    pares: list[dict],
    medicoes: dict[str, dict[str, dict]],
    ordem: dict[str, list[str]],
    provedores: list[Provedor],
) -> str:
    nomes = [p.nome for p in provedores]
    linhas = [
        "# Comparação de embeddings nos três cenários de aderência",
        "",
        f"Execução: {quando}",
        "",
        "A proposta é a mesma nos três cenários: PR001, recuperação semântica de orientadores de TCC.",
        "A nota é a média dos cossenos de tema, tecnologia e experiência, em escala de 0 a 100, no mesmo recorte do ranking do OrientAI.",
        "Tokens e tempo são os da chamada daquele par. O custo é a tarifa de lista (Ollama 0, Voyage 0,02 e Jina 0,05 USD por 1 milhão de tokens). Crédito grátis e imposto não entram.",
        "A base não declara um gabarito numérico. A precisão aqui segue a regra pedida: mais alto no melhor caso, mais perto da média no caso médio, mais baixo no pior caso.",
        "",
        "## Fonte dos cenários",
        "",
        "A massa está em `Analise_TCC_2026-10-14/base_dados/Base_Thesium.json` (versão 1.0, 15 de outubro de 2026): 36 professores, 150 alunos, 60 grupos e 60 propostas fictícias, em 12 famílias de TI. O índice da pasta é `00_LEIA_PRIMEIRO.md`.",
        "",
        "O tema sai do catálogo `04_Catalogo_de_temas.csv`, linha T001. A matriz `05_Matriz_de_cenarios.csv` tem 30 cenários (S01–S30) para compor a massa. Esta comparação não executa os 30. Ela fixa a proposta T001/PR001 e escolhe três professores já gravados na base, cada um representando um grau de aderência:",
        "",
        "- Melhor cenário: S01, proposta e professor na mesma especialidade. Helena Duarte está marcada como especialista central dessa família.",
        "- Cenário médio: S05, mesma área com subáreas distintas. Joana Peixoto está marcada como especialista de área próxima.",
        "- Pior cenário: contraste de família, no espírito de S12 (tema fora da especialidade coberta). Marina Seixas é especialista central de Jogos, XR e gráfica. S12 não está marcado neste registro; a distância vem da área gravada na base.",
        "",
        "A proposta e o grupo G001 trazem os cenários S01, S02, S07, S24, S25, S29 e S30. Os três professores trazem S01, S05, S19 e S10. S24, S25, S29 e S30 são de cadastro (equipe, turma, título e catálogo) e não entram nesta nota.",
        "",
        "## Tema usado",
        "",
        "T001 / PR001 / G001. Família IA, PLN e recomendação. Âmbito educação. Domínio Educação. Público: coordenação acadêmica.",
        "",
        "Título: Recuperação semântica de orientadores de TCC.",
        "",
        "Problema: comparar propostas a perfis de um corpo docente fixo, no recorte de uma instituição fictícia.",
        "",
        "Objetivo: desenvolver e avaliar um protótipo de recomendação textual para a coordenação, usando esse corpo docente.",
        "",
        "Metodologia: embeddings e baseline lexical, com relevância anotada depois por especialistas. Dados previstos: propostas e perfis docentes fictícios em português.",
        "",
        "Palavras-chave: IA PLN e recomendação, Educação, PLN, recuperação de informação. Tecnologias: Python, PyTorch e PostgreSQL. Artefato: protótipo de recomendação textual.",
        "",
        "O catálogo descreve a expertise docente esperada como PLN e recuperação de informação, e pede um perfil próximo para diferenciar: docente full-stack sem experiência em avaliação de recuperação. Na base, esse papel de contraste próximo ficou com a especialista de área vizinha, não com um perfil full-stack.",
        "",
        "## Erros",
        "",
    ]
    erros = [(p.nome, p.erro) for p in provedores if p.erro]
    if erros:
        for nome, erro in erros:
            linhas.append(f"- {nome}: {erro}")
    else:
        linhas.append("Nenhum provedor falhou.")
    linhas.append("")

    for par in pares:
        cid = par["id"]
        professor = par["professor"]
        linhas += [
            f"## {par['titulo']}",
            "",
            par["porque"],
            "",
            par["regra"],
            "",
            f"Professor {professor['codigo']}, {professor['nome']}, {professor['categoria_perfil']}.",
            f"Áreas: {', '.join(par.get('areas') or []) or 'não informada'}.",
            f"Especialidades: {', '.join(professor.get('especialidades') or [])}.",
            f"Métodos: {', '.join(professor.get('metodos_dominados') or [])}.",
            f"Disciplinas: {', '.join(professor.get('disciplinas') or [])}.",
            f"Tecnologias: {', '.join(par.get('tecnologias') or [])}.",
            f"Domínios: {', '.join(professor.get('dominios_aplicacao') or [])}.",
            "Limite declarado: " + (professor.get("limites_atuacao") or "não informado").rstrip("."),
            f"Biografia: {professor.get('biografia') or ''}",
            "",
            "| Modelo | Professor | Nota | Tokens | Origem | Tempo (s) | USD | Dimensão | Erro |",
            "| --- | --- | ---: | ---: | --- | ---: | ---: | ---: | --- |",
        ]
        for provedor in provedores:
            item = medicoes[cid][provedor.nome]
            nota = "—" if item["nota"] is None else f"{item['nota']:.2f}"
            linhas.append(
                f"| {provedor.modelo} ({provedor.nome}) | {par['professor']['nome']} | {nota} | {item['tokens']} | {item['origem']} | {item['segundos']:.2f} | {item['usd']:.6f} | {item['dimensao']} | {item['erro'] or '—'} |"
            )
        linhas.append("")
        if ordem.get(cid):
            linhas.append("Ranking deste cenário, do mais preciso ao menos preciso: " + " > ".join(ordem[cid]) + ".")
            linhas.append("")

    if ordem.get("media_notas"):
        linhas += ["A média das notas no cenário médio foi " + ordem["media_notas"][0] + ".", ""]
    linhas += [
        "## Ranking final do modelo",
        "",
        "Cada primeiro lugar vale 3 pontos, o segundo vale 2 e o terceiro vale 1. Quem falhou não pontua.",
        "",
    ]
    if ordem.get("final"):
        for posicao, nome in enumerate(ordem["final"], start=1):
            pontos = next(p.split(":", 1)[1] for p in ordem["pontos"] if p.startswith(nome + ":"))
            linhas.append(f"{posicao}. {nome} — {pontos} pontos")
    else:
        linhas.append("Sem modelos suficientes para um ranking.")
    linhas.append("")
    return "\n".join(linhas)


def rodar_aderencia(nomes: list[str], timeout: int) -> int:
    base = carregar()
    propostas, professores, _, _ = montar_textos(base)
    areas = indice_nome(base["catalogos"]["areas"])
    tecnologias = indice_nome(base["catalogos"]["tecnologias"])
    pares = escolher_pares(propostas, professores)
    provedores = [Provedor(nome) for nome in nomes]
    medicoes: dict[str, dict[str, dict]] = {}
    quando = datetime.now().astimezone().isoformat(timespec="seconds")

    for par in pares:
        proposta = par["proposta"]
        professor = par["professor"]
        area = areas.get(proposta.get("area_principal_id", ""), "")
        tec_prop = [tecnologias[i] for i in proposta.get("tecnologia_ids") or [] if i in tecnologias]
        nomes_area = [areas[a["area_id"]] for a in professor.get("areas") or [] if a.get("area_id") in areas]
        tec_prof = [tecnologias[t["tecnologia_id"]] for t in professor.get("tecnologias") or [] if t.get("tecnologia_id") in tecnologias]
        par["areas"] = nomes_area
        par["tecnologias"] = tec_prof
        consulta = textos_proposta(proposta, area, tec_prop)
        documento = textos_professor(professor, nomes_area, tec_prof)
        medicoes[par["id"]] = {}
        for provedor in provedores:
            medicoes[par["id"]][provedor.nome] = medir_par(provedor, consulta, documento, timeout)

    ordem = ranking_aderencia(medicoes, nomes)
    texto = markdown_aderencia(quando, pares, medicoes, ordem, provedores)
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    destino = OUT_DIR / "comparacao-aderencia-embeddings.md"
    destino.write_text(texto, encoding="utf-8")
    (OUT_DIR / "comparacao-aderencia-embeddings.json").write_text(
        json.dumps({"executado_em": quando, "medicoes": medicoes, "ordem": ordem}, ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8",
    )
    print(texto)
    print(f"Registro: {destino}")
    return 0


def main() -> int:
    parser = argparse.ArgumentParser(description="Roda os cenários da base Thesium nos embeddings.")
    parser.add_argument("--providers", default="ollama,voyage,jina", help="Lista separada por vírgula.")
    parser.add_argument("--timeout", type=int, default=180)
    parser.add_argument("--top", type=int, default=5)
    parser.add_argument("--aderencia", action="store_true", help="Mede só os três pares melhor, médio e pior.")
    args = parser.parse_args()
    nomes = [p.strip().lower() for p in args.providers.split(",") if p.strip()]
    desconhecidos = [p for p in nomes if p not in PRECO_PADRAO]
    if desconhecidos:
        raise SystemExit(f"Provedor desconhecido: {', '.join(desconhecidos)}. Use ollama, voyage, jina.")
    if args.aderencia:
        return rodar_aderencia(nomes, args.timeout)

    base = carregar()
    matriz = ler_matriz()
    propostas, professores, consultas, documentos = montar_textos(base)
    quando = datetime.now().astimezone().isoformat(timespec="seconds")
    provedores = [Provedor(nome) for nome in nomes]
    rankings: dict[str, dict[str, list[tuple[str, float]]]] = {}

    for provedor in provedores:
        try:
            if provedor.nome == "ollama":
                vet_c = embed_ollama(provedor, consultas, "consulta", args.timeout)
                vet_d = embed_ollama(provedor, documentos, "documento", args.timeout)
            else:
                vet_c = embed_remoto(provedor, consultas, "consulta", args.timeout)
                vet_d = embed_remoto(provedor, documentos, "documento", args.timeout)
        except (urllib.error.URLError, TimeoutError, RuntimeError, json.JSONDecodeError, KeyError) as exc:
            provedor.erro = str(exc)
            if not provedor.chamadas:
                provedor.chamadas.append(
                    {
                        "papel": "nao-executado",
                        "textos": len(consultas) + len(documentos),
                        "tokens": estimar_tokens(consultas) + estimar_tokens(documentos),
                        "origem_tokens": "estimado",
                        "segundos": 0.0,
                    }
                )
            continue

        docs = [vet_d[i * 3 : i * 3 + 3] for i in range(len(professores))]
        por_proposta: dict[str, list[tuple[str, float]]] = {}
        for i, proposta in enumerate(propostas):
            consulta = vet_c[i * 3 : i * 3 + 3]
            ordem = ranquear(consulta, docs)[: args.top]
            por_proposta[proposta["codigo"]] = [
                (professores[indice]["nome"], nota * 100) for indice, nota in ordem
            ]
        rankings[provedor.nome] = por_proposta

    cadastro = conferir_cadastro(base)
    texto = markdown(quando, provedores, matriz, rankings, cadastro, propostas, professores)
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    selo = datetime.now().strftime("%Y%m%d-%H%M%S")
    md_path = OUT_DIR / f"cenarios-{selo}.md"
    json_path = OUT_DIR / f"cenarios-{selo}.json"
    md_path.write_text(texto, encoding="utf-8")
    (OUT_DIR / "ultima.md").write_text(texto, encoding="utf-8")
    registro = {
        "executado_em": quando,
        "base": str(BASE_PATH),
        "propostas": len(propostas),
        "professores": len(professores),
        "provedores": [
            {
                "nome": p.nome,
                "modelo": p.modelo,
                "erro": p.erro,
                "tokens": p.tokens,
                "segundos": round(p.segundos, 4),
                "usd_por_milhao": p.preco,
                "usd": round(p.usd, 6),
                "chamadas": p.chamadas,
            }
            for p in provedores
        ],
        "rankings": rankings,
        "cadastro": cadastro,
    }
    json_path.write_text(json.dumps(registro, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    (OUT_DIR / "ultima.json").write_text(json_path.read_text(encoding="utf-8"), encoding="utf-8")
    print(texto)
    print(f"Registro: {md_path}")
    print(f"Registro: {json_path}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
