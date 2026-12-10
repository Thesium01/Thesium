#!/usr/bin/env python3
"""Avalia os embeddings contra um gabarito tirado da própria base.

Cada uma das 60 propostas é comparada aos 36 professores, com a mesma nota do
ranking do OrientAI (média dos cossenos de tema, tecnologia e experiência).
O gabarito usa só os metadados da base, nunca as notas:

    2 = professor cobre a área principal da proposta com nível 4 ou 5
    1 = professor generalista (nível 3) na área principal, ou que cobre
        uma área secundária da proposta
    0 = demais professores

Configurações: nomic sem prefixo (como no artigo), nomic com os prefixos
search_query/search_document do model card, voyage-4-lite e
jina-embeddings-v5-text-small nos modos de consulta e documento.

Os vetores ficam em resultados/_cache_vetores para refazer a análise sem
chamar os provedores de novo (use --sem-chamadas).
"""

from __future__ import annotations

import argparse
import json
import math
import time
from datetime import datetime
from pathlib import Path

import numpy as np

from rodar_cenarios_embeddings import (
    OUT_DIR,
    Provedor,
    carregar,
    embed_ollama,
    embed_remoto,
    montar_textos,
)

CACHE_DIR = OUT_DIR / "_cache_vetores"
COMPONENTES = ("tema", "tecnologia", "experiencia")
BOOTSTRAP = 10_000
SEMENTE = 20261116
VOYAGE_LOTE = 24
VOYAGE_PAUSA_S = 22

CONFIGS = {
    "nomic_sem_prefixo": {"provedor": "ollama", "rotulo": "nomic-embed-text (sem prefixo, como no artigo)"},
    "nomic_com_prefixo": {"provedor": "ollama", "rotulo": "nomic-embed-text (search_query/search_document)"},
    "voyage": {"provedor": "voyage", "rotulo": "voyage-4-lite (query/document)"},
    "jina": {"provedor": "jina", "rotulo": "jina-embeddings-v5-text-small (retrieval.query/passage)"},
}

TRIO = ("P001", "P013", "P011")


def embed_espacado(provedor: Provedor, textos: list[str], papel: str, timeout: int) -> list[list[float]]:
    """Voyage sem método de pagamento aceita cerca de 3 pedidos e 10 mil tokens por minuto."""
    vetores: list[list[float]] = []
    for inicio in range(0, len(textos), VOYAGE_LOTE):
        if inicio:
            time.sleep(VOYAGE_PAUSA_S)
        vetores.extend(embed_remoto(provedor, textos[inicio : inicio + VOYAGE_LOTE], papel, timeout))
        print(f"  voyage {papel}: {len(vetores)}/{len(textos)}", flush=True)
    return vetores


def gerar_vetores(config: str, consultas: list[str], documentos: list[str], timeout: int) -> dict:
    provedor = Provedor(CONFIGS[config]["provedor"])
    if config == "nomic_com_prefixo":
        consultas = ["search_query: " + t for t in consultas]
        documentos = ["search_document: " + t for t in documentos]
    if provedor.nome == "ollama":
        vet_c = embed_ollama(provedor, consultas, "consulta", timeout)
        vet_d = embed_ollama(provedor, documentos, "documento", timeout)
    elif provedor.nome == "voyage":
        vet_c = embed_espacado(provedor, consultas, "consulta", timeout)
        vet_d = embed_espacado(provedor, documentos, "documento", timeout)
    else:
        vet_c = embed_remoto(provedor, consultas, "consulta", timeout)
        vet_d = embed_remoto(provedor, documentos, "documento", timeout)
    return {
        "modelo": provedor.modelo,
        "consultas": vet_c,
        "documentos": vet_d,
        "tokens": provedor.tokens,
        "segundos": round(provedor.segundos, 2),
        "usd": round(provedor.usd, 6),
    }


def normalizar(m: np.ndarray) -> np.ndarray:
    return m / np.linalg.norm(m, axis=1, keepdims=True)


def cossenos(dados: dict, n_prop: int, n_prof: int) -> np.ndarray:
    """Devolve matriz [componente, proposta, professor] de cossenos sem corte."""
    c = normalizar(np.asarray(dados["consultas"], dtype=float)).reshape(n_prop, 3, -1)
    d = normalizar(np.asarray(dados["documentos"], dtype=float)).reshape(n_prof, 3, -1)
    return np.einsum("pkd,qkd->kpq", c, d)


def gabarito(base: dict, propostas: list[dict], professores: list[dict]) -> np.ndarray:
    rel = np.zeros((len(propostas), len(professores)), dtype=int)
    for i, proposta in enumerate(propostas):
        principal = proposta["area_principal_id"]
        secundarias = set(proposta.get("areas_secundarias_ids") or [])
        for j, professor in enumerate(professores):
            niveis = {a["area_id"]: a.get("nivel_conhecimento", 0) for a in professor.get("areas") or []}
            if principal in niveis:
                rel[i, j] = 2 if niveis[principal] >= 4 else 1
            elif secundarias & niveis.keys():
                rel[i, j] = 1
    return rel


def auc(notas: np.ndarray, positivos: np.ndarray) -> float:
    pos = notas[positivos]
    neg = notas[~positivos]
    if len(pos) == 0 or len(neg) == 0:
        return float("nan")
    maior = (pos[:, None] > neg[None, :]).sum()
    empate = (pos[:, None] == neg[None, :]).sum()
    return float((maior + 0.5 * empate) / (len(pos) * len(neg)))


def ndcg(notas: np.ndarray, rel: np.ndarray, k: int) -> float:
    ordem = np.argsort(-notas, kind="stable")[:k]
    ganho = (2.0 ** rel[ordem] - 1) / np.log2(np.arange(2, len(ordem) + 2))
    ideal = np.sort(rel)[::-1][:k]
    ganho_ideal = (2.0 ** ideal - 1) / np.log2(np.arange(2, len(ideal) + 2))
    return float(ganho.sum() / ganho_ideal.sum()) if ganho_ideal.sum() > 0 else float("nan")


def rr(notas: np.ndarray, relevantes: np.ndarray) -> float:
    ordem = np.argsort(-notas, kind="stable")
    for pos, j in enumerate(ordem, start=1):
        if relevantes[j]:
            return 1.0 / pos
    return 0.0


def precisao(notas: np.ndarray, relevantes: np.ndarray, k: int) -> float:
    ordem = np.argsort(-notas, kind="stable")[:k]
    return float(relevantes[ordem].mean())


def cohen_d(notas: np.ndarray, positivos: np.ndarray) -> float:
    pos = notas[positivos]
    neg = notas[~positivos]
    var = ((len(pos) - 1) * pos.var(ddof=1) + (len(neg) - 1) * neg.var(ddof=1)) / (len(pos) + len(neg) - 2)
    return float((pos.mean() - neg.mean()) / math.sqrt(var)) if var > 0 else float("nan")


def metricas_por_proposta(nota: np.ndarray, rel: np.ndarray) -> dict[str, np.ndarray]:
    saida: dict[str, list[float]] = {k: [] for k in ("auc", "cohen_d", "mrr", "p_at_1", "p_at_3", "ndcg_5", "ndcg_10")}
    for i in range(nota.shape[0]):
        n = nota[i]
        mesma_area = rel[i] >= 1
        forte = rel[i] == 2
        saida["auc"].append(auc(n, mesma_area))
        saida["cohen_d"].append(cohen_d(n, mesma_area))
        saida["mrr"].append(rr(n, forte))
        saida["p_at_1"].append(precisao(n, mesma_area, 1))
        saida["p_at_3"].append(precisao(n, mesma_area, 3))
        saida["ndcg_5"].append(ndcg(n, rel[i], 5))
        saida["ndcg_10"].append(ndcg(n, rel[i], 10))
    return {k: np.asarray(v) for k, v in saida.items()}


def bootstrap_ic(valores: np.ndarray, rng: np.random.Generator) -> tuple[float, float]:
    idx = rng.integers(0, len(valores), size=(BOOTSTRAP, len(valores)))
    medias = np.nanmean(valores[idx], axis=1)
    return float(np.percentile(medias, 2.5)), float(np.percentile(medias, 97.5))


def trio_pr001(nota: np.ndarray, propostas: list[dict], professores: list[dict]) -> dict:
    i = next(k for k, p in enumerate(propostas) if p["codigo"] == "PR001")
    linha = nota[i]
    media, desvio = linha.mean(), linha.std(ddof=1)
    ordem = np.argsort(-linha, kind="stable")
    posicao = {int(j): pos for pos, j in enumerate(ordem, start=1)}
    saida = {}
    for codigo in TRIO:
        j = next(k for k, p in enumerate(professores) if p["codigo"] == codigo)
        saida[codigo] = {
            "nome": professores[j]["nome"],
            "nota": round(float(linha[j]) * 100, 2),
            "z": round(float((linha[j] - media) / desvio), 2),
            "posicao": posicao[j],
        }
    saida["_media"] = round(float(media) * 100, 2)
    saida["_desvio"] = round(float(desvio) * 100, 2)
    saida["_top3"] = [professores[int(j)]["nome"] for j in ordem[:3]]
    return saida


def tabela(linhas: list[list[str]], cabecalho: list[str], alinhamento: str) -> list[str]:
    out = ["| " + " | ".join(cabecalho) + " |", "| " + " | ".join(alinhamento.split()) + " |"]
    out += ["| " + " | ".join(l) + " |" for l in linhas]
    return out


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--configs", default=",".join(CONFIGS))
    parser.add_argument("--timeout", type=int, default=300)
    parser.add_argument("--sem-chamadas", action="store_true", help="Usa só os vetores em cache.")
    args = parser.parse_args()
    configs = [c.strip() for c in args.configs.split(",") if c.strip()]

    base = carregar()
    propostas, professores, consultas, documentos = montar_textos(base)
    rel = gabarito(base, propostas, professores)
    CACHE_DIR.mkdir(parents=True, exist_ok=True)
    rng = np.random.default_rng(SEMENTE)
    quando = datetime.now().astimezone().isoformat(timespec="seconds")

    resultados: dict[str, dict] = {}
    por_proposta: dict[str, dict[str, np.ndarray]] = {}
    for config in configs:
        cache = CACHE_DIR / f"{config}.json"
        if cache.exists():
            dados = json.loads(cache.read_text(encoding="utf-8"))
        elif args.sem_chamadas:
            raise SystemExit(f"Sem cache para {config}.")
        else:
            print(f"Gerando vetores: {config}", flush=True)
            dados = gerar_vetores(config, consultas, documentos, args.timeout)
            cache.write_text(json.dumps(dados), encoding="utf-8")
        cos = cossenos(dados, len(propostas), len(professores))
        negativos = int((cos < 0).sum())
        nota = np.clip(cos, 0.0, 1.0).mean(axis=0)
        nota_tema = np.clip(cos[0], 0.0, 1.0)
        m = metricas_por_proposta(nota, rel)
        m_tema = metricas_por_proposta(nota_tema, rel)
        por_proposta[config] = m
        resultados[config] = {
            "rotulo": CONFIGS[config]["rotulo"],
            "modelo": dados["modelo"],
            "dimensao": len(dados["consultas"][0]),
            "tokens": dados["tokens"],
            "segundos": dados["segundos"],
            "usd": dados["usd"],
            "cossenos_negativos_cortados": negativos,
            "faixa_notas": {
                "min": round(float(nota.min()) * 100, 2),
                "media": round(float(nota.mean()) * 100, 2),
                "max": round(float(nota.max()) * 100, 2),
                "media_mesma_area": round(float(nota[rel >= 1].mean()) * 100, 2),
                "media_outra_area": round(float(nota[rel == 0].mean()) * 100, 2),
            },
            "metricas": {k: {"media": float(np.nanmean(v)), "ic95": bootstrap_ic(v, rng)} for k, v in m.items()},
            "metricas_so_tema": {k: float(np.nanmean(v)) for k, v in m_tema.items()},
            "trio_pr001": trio_pr001(nota, propostas, professores),
        }

    comparacoes = {}
    for metrica in ("auc", "cohen_d", "ndcg_5", "mrr"):
        comparacoes[metrica] = {}
        for a in configs:
            for b in configs:
                if a >= b:
                    continue
                diff = por_proposta[a][metrica] - por_proposta[b][metrica]
                lo, hi = bootstrap_ic(diff, rng)
                comparacoes[metrica][f"{a} - {b}"] = {"media": float(np.nanmean(diff)), "ic95": (lo, hi)}

    registro = {
        "executado_em": quando,
        "propostas": len(propostas),
        "professores": len(professores),
        "relevantes_por_proposta": {
            "nivel_2": float((rel == 2).sum(axis=1).mean()),
            "nivel_1": float((rel == 1).sum(axis=1).mean()),
        },
        "resultados": resultados,
        "comparacoes_pareadas": comparacoes,
    }
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    (OUT_DIR / "avaliacao-gabarito-embeddings.json").write_text(
        json.dumps(registro, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
    )
    texto = markdown(registro, configs)
    (OUT_DIR / "avaliacao-gabarito-embeddings.md").write_text(texto, encoding="utf-8")
    print(texto)
    return 0


def fmt(m: dict, casas: int = 3) -> str:
    lo, hi = m["ic95"]
    return f"{m['media']:.{casas}f} [{lo:.{casas}f}; {hi:.{casas}f}]"


def markdown(r: dict, configs: list[str]) -> str:
    res = r["resultados"]
    L = [
        "# Avaliação dos embeddings contra o gabarito da base",
        "",
        f"Execução: {r['executado_em']}. {r['propostas']} propostas × {r['professores']} professores.",
        "",
        "Nota = média dos cossenos (cortados em 0–1) de tema, tecnologia e experiência, igual ao ranking do OrientAI.",
        "Gabarito tirado dos metadados da base: 2 = cobre a área principal com nível 4–5; 1 = generalista na área principal ou cobre área secundária; 0 = demais.",
        f"Em média, cada proposta tem {r['relevantes_por_proposta']['nivel_2']:.1f} professores nível 2 e {r['relevantes_por_proposta']['nivel_1']:.1f} nível 1.",
        "Intervalos entre colchetes: IC 95% por bootstrap sobre as propostas.",
        "",
        "## Faixa das notas (0–100)",
        "",
    ]
    L += tabela(
        [
            [
                res[c]["rotulo"],
                f"{res[c]['faixa_notas']['min']:.1f}",
                f"{res[c]['faixa_notas']['media']:.1f}",
                f"{res[c]['faixa_notas']['max']:.1f}",
                f"{res[c]['faixa_notas']['media_mesma_area']:.1f}",
                f"{res[c]['faixa_notas']['media_outra_area']:.1f}",
                str(res[c]["cossenos_negativos_cortados"]),
            ]
            for c in configs
        ],
        ["Configuração", "Mín", "Média", "Máx", "Média mesma área", "Média outra área", "Cossenos < 0"],
        "--- ---: ---: ---: ---: ---: ---:",
    )
    L += ["", "## Qualidade do ranking (independe da escala)", ""]
    L += tabela(
        [
            [
                res[c]["rotulo"],
                fmt(res[c]["metricas"]["auc"]),
                fmt(res[c]["metricas"]["cohen_d"], 2),
                fmt(res[c]["metricas"]["ndcg_5"]),
                fmt(res[c]["metricas"]["ndcg_10"]),
                fmt(res[c]["metricas"]["mrr"]),
                fmt(res[c]["metricas"]["p_at_1"], 2),
                fmt(res[c]["metricas"]["p_at_3"], 2),
            ]
            for c in configs
        ],
        ["Configuração", "AUC", "Separação (d de Cohen)", "NDCG@5", "NDCG@10", "MRR", "P@1", "P@3"],
        "--- ---: ---: ---: ---: ---: ---: ---:",
    )
    L += [
        "",
        "AUC: chance de um professor da mesma área ficar acima de um de outra área na mesma proposta.",
        "d de Cohen: distância entre as notas da mesma área e de outra área, medida em desvios-padrão do próprio modelo.",
        "MRR: inverso da posição do primeiro professor nível 2. P@k: fração da mesma área entre os k primeiros.",
        "",
        "## Só o componente de tema",
        "",
    ]
    L += tabela(
        [
            [res[c]["rotulo"]] + [f"{res[c]['metricas_so_tema'][k]:.3f}" for k in ("auc", "cohen_d", "ndcg_5", "mrr", "p_at_1")]
            for c in configs
        ],
        ["Configuração", "AUC", "d de Cohen", "NDCG@5", "MRR", "P@1"],
        "--- ---: ---: ---: ---: ---:",
    )
    L += ["", "## Comparações pareadas (diferença média, IC 95%)", ""]
    for metrica, pares in r["comparacoes_pareadas"].items():
        L.append(f"**{metrica}**")
        L.append("")
        for par, v in pares.items():
            lo, hi = v["ic95"]
            sinal = "significativa" if lo > 0 or hi < 0 else "não significativa"
            L.append(f"- {par}: {v['media']:+.3f} [{lo:+.3f}; {hi:+.3f}] — {sinal}")
        L.append("")
    L += ["## Trio do artigo (PR001)", ""]
    linhas = []
    for c in configs:
        t = res[c]["trio_pr001"]
        celulas = [res[c]["rotulo"]]
        for codigo in TRIO:
            celulas.append(f"{t[codigo]['nota']:.1f} (z {t[codigo]['z']:+.2f}, {t[codigo]['posicao']}º)")
        celulas.append(f"{t['P001']['z'] - t['P011']['z']:.2f}")
        celulas.append(", ".join(t["_top3"]))
        linhas.append(celulas)
    L += tabela(
        linhas,
        ["Configuração", "Helena", "Joana", "Marina", "Queda em z (Helena − Marina)", "Top 3"],
        "--- ---: ---: ---: ---: ---",
    )
    L += [
        "",
        "z = quantos desvios-padrão a nota está acima da média daquela proposta nos 36 professores do mesmo modelo.",
        "",
        "## Custo desta execução",
        "",
    ]
    L += tabela(
        [[res[c]["rotulo"], str(res[c]["dimensao"]), str(res[c]["tokens"]), f"{res[c]['segundos']:.1f}", f"{res[c]['usd']:.6f}"] for c in configs],
        ["Configuração", "Dimensão", "Tokens", "Tempo (s)", "USD"],
        "--- ---: ---: ---: ---:",
    )
    L.append("")
    return "\n".join(L)


if __name__ == "__main__":
    raise SystemExit(main())
