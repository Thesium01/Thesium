"""Impede que segredos de dev voltem a ser commitados."""

from __future__ import annotations

from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
SKIP = {".git", "venv", "node_modules", "bin", "obj", "dist", ".angular"}
FRAGMENTS = ("Super" + "Secret", "Sql@" + "2026")
SUFFIXES = {".json", ".yml", ".yaml", ".md", ".sh", ".cs", ".j2", ".ts", ".py", ".example", ".ps1"}


def test_repositorio_nao_versiona_segredos_de_dev() -> None:
    hits: list[str] = []
    for path in ROOT.rglob("*"):
        if not path.is_file() or path.suffix not in SUFFIXES:
            continue
        if any(part in SKIP for part in path.parts):
            continue
        text = path.read_text(encoding="utf-8", errors="ignore")
        for fragment in FRAGMENTS:
            if fragment in text:
                hits.append(f"{path.relative_to(ROOT)}:{fragment}")
    assert hits == []
