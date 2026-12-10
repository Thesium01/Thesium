"""Contrato PerfilUsuario (C#) ↔ Role.from_orientai. Sem geração de código."""

from __future__ import annotations

import re
from pathlib import Path

import pytest

from app.models.common import Role

_PERFIL_CS = (
    Path(__file__).resolve().parents[3]
    / "Thesium"
    / "OrientAI"
    / "src"
    / "OrientAI.Domain"
    / "Enums"
    / "PerfilUsuario.cs"
)

# Nome do enum C# → (valor numérico, Role). SYSTEM não entra: não é PerfilUsuario.
_PERFIL_PARA_ROLE = {
    "Aluno": (1, Role.STUDENT),
    "Professor": (2, Role.PROFESSOR),
    "Coordenador": (3, Role.COORDINATOR),
    "Admin": (4, Role.ADMIN),
}


def _parse_perfil_usuario(source: str) -> dict[str, int]:
    match = re.search(r"enum\s+PerfilUsuario\s*\{([^}]*)\}", source, re.DOTALL)
    if not match:
        raise AssertionError("enum PerfilUsuario não encontrado em PerfilUsuario.cs")
    found = re.findall(r"(\w+)\s*=\s*(\d+)", match.group(1))
    return {name: int(value) for name, value in found}


def test_mapeia_cada_valor_numerico_de_perfil_usuario():
    for name, (number, role) in _PERFIL_PARA_ROLE.items():
        assert Role.from_orientai(number) is role
        assert Role.from_orientai(str(number)) is role
        assert Role.from_orientai(name) is role
        assert Role.from_orientai(name.lower()) is role
        assert Role.from_orientai(name.upper()) is role
        assert role is not Role.SYSTEM


@pytest.mark.parametrize("perfil", ["", "0", "system", "guest"])
def test_perfil_desconhecido_levanta_value_error(perfil: str):
    with pytest.raises(ValueError) as exc:
        Role.from_orientai(perfil)
    assert repr(perfil) in str(exc.value)


def test_contrato_perfil_usuario_cs_bate_com_o_mapa_python():
    parsed = _parse_perfil_usuario(_PERFIL_CS.read_text(encoding="utf-8"))
    assert parsed == {name: number for name, (number, _role) in _PERFIL_PARA_ROLE.items()}
    for name, number in parsed.items():
        _expected_number, role = _PERFIL_PARA_ROLE[name]
        assert number == _expected_number
        assert Role.from_orientai(number) is role
        assert Role.from_orientai(name) is role
        assert role is not Role.SYSTEM
