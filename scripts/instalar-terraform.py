#!/usr/bin/env python3
"""Instala o que a máquina local precisa para o Terraform da infra.

O apply em Thesium/OrientAI/NF-infra exige Terraform >= 1.6, AWS CLI,
cliente OpenSSH e os pares ~/.ssh/pbkey-ges e ~/.ssh/pvkey-ges.
Binários novos vão para a pasta do usuário, sem root:

  Linux:   ~/.local/bin
  Windows: %LOCALAPPDATA%\\orientai-bin

Não grava credencial AWS, Ansible nem Node. O start.sh usa Ansible e
Node.js 20 só depois do apply.
"""

from __future__ import annotations

import json
import os
import platform
import shutil
import stat
import subprocess
import sys
import tempfile
import urllib.request
import zipfile
from pathlib import Path

MIN_TERRAFORM = (1, 6, 0)
TERRAFORM_FALLBACK = "1.16.6"
KEY_NAMES = ("pbkey-ges", "pvkey-ges")


def bin_dir() -> Path:
    if os.name == "nt":
        root = os.environ.get("LOCALAPPDATA") or str(Path.home() / "AppData" / "Local")
        return Path(root) / "orientai-bin"
    return Path.home() / ".local" / "bin"


def terraform_os() -> str:
    if os.name == "nt":
        return "windows"
    if sys.platform == "darwin":
        return "darwin"
    if sys.platform.startswith("linux"):
        return "linux"
    raise SystemExit(f"Sistema não suportado: {sys.platform}")


def terraform_arch() -> str:
    machine = platform.machine().lower()
    if machine in {"x86_64", "amd64"}:
        return "amd64"
    if machine in {"aarch64", "arm64"}:
        return "arm64"
    raise SystemExit(f"Arquitetura não suportada: {platform.machine()}")


def parse_version(text: str) -> tuple[int, int, int] | None:
    import re

    match = re.search(r"(\d+)\.(\d+)\.(\d+)", text)
    if not match:
        return None
    return tuple(int(part) for part in match.groups())  # type: ignore[return-value]


def command_version(argv: list[str]) -> tuple[int, int, int] | None:
    try:
        proc = subprocess.run(argv, capture_output=True, text=True, check=False)
    except FileNotFoundError:
        return None
    return parse_version((proc.stdout or "") + (proc.stderr or ""))


def terraform_version() -> tuple[int, int, int] | None:
    exe = shutil.which("terraform")
    if not exe:
        return None
    try:
        proc = subprocess.run(
            [exe, "version", "-json"],
            capture_output=True,
            text=True,
            check=False,
        )
    except FileNotFoundError:
        return None
    if proc.returncode == 0 and proc.stdout.strip():
        try:
            return parse_version(json.loads(proc.stdout)["terraform_version"])
        except (json.JSONDecodeError, KeyError, TypeError):
            pass
    return command_version([exe, "version"])


def download(url: str, dest: Path) -> None:
    print(f"  baixando {url}")
    request = urllib.request.Request(url, headers={"User-Agent": "orientai-setup"})
    with urllib.request.urlopen(request, timeout=180) as response, dest.open("wb") as handle:
        shutil.copyfileobj(response, handle)


def latest_terraform_version() -> str:
    url = "https://api.releases.hashicorp.com/v1/releases/terraform/latest"
    try:
        request = urllib.request.Request(url, headers={"User-Agent": "orientai-setup"})
        with urllib.request.urlopen(request, timeout=30) as response:
            payload = json.load(response)
        version = str(payload["version"])
        parsed = parse_version(version)
        if parsed is None or parsed < MIN_TERRAFORM:
            raise ValueError(version)
        return version
    except (OSError, ValueError, KeyError) as exc:
        print(f"  não deu para ler a versão mais nova ({exc}); usando {TERRAFORM_FALLBACK}")
        return TERRAFORM_FALLBACK


def install_terraform(destination: Path) -> None:
    version = latest_terraform_version()
    system = terraform_os()
    arch = terraform_arch()
    name = "terraform.exe" if system == "windows" else "terraform"
    url = (
        f"https://releases.hashicorp.com/terraform/{version}/"
        f"terraform_{version}_{system}_{arch}.zip"
    )
    destination.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory() as tmp:
        archive = Path(tmp) / "terraform.zip"
        download(url, archive)
        with zipfile.ZipFile(archive) as bundle:
            bundle.extract(name, destination)
    binary = destination / name
    if os.name != "nt":
        binary.chmod(binary.stat().st_mode | stat.S_IXUSR | stat.S_IXGRP | stat.S_IXOTH)
    installed = command_version([str(binary), "version"])
    if installed is None or installed < MIN_TERRAFORM:
        raise SystemExit(f"O binário em {binary} não respondeu como Terraform >= 1.6.")
    print(f"  Terraform {'.'.join(map(str, installed))} em {binary}")


def install_aws_linux(destination: Path) -> None:
    arch = "aarch64" if terraform_arch() == "arm64" else "x86_64"
    url = f"https://awscli.amazonaws.com/awscli-exe-linux-{arch}.zip"
    install_root = Path.home() / ".local" / "aws-cli"
    with tempfile.TemporaryDirectory() as tmp:
        archive = Path(tmp) / "awscli.zip"
        download(url, archive)
        with zipfile.ZipFile(archive) as bundle:
            bundle.extractall(tmp)
        subprocess.run(
            [
                "bash",
                str(Path(tmp) / "aws" / "install"),
                "-i",
                str(install_root),
                "-b",
                str(destination),
                "--update",
            ],
            check=True,
        )
    print(f"  AWS CLI em {destination / 'aws'}")


def install_aws_windows() -> None:
    winget = shutil.which("winget")
    if not winget:
        raise SystemExit(
            "winget não encontrado. Instale a AWS CLI em "
            "https://awscli.amazonaws.com/AWSCLIV2.msi e rode este script de novo."
        )
    print("  instalando AWS CLI pelo winget")
    proc = subprocess.run(
        [
            winget,
            "install",
            "--id",
            "Amazon.AWSCLI",
            "-e",
            "--accept-package-agreements",
            "--accept-source-agreements",
        ],
        check=False,
    )
    if proc.returncode not in {0, -1978335189}:
        # -1978335189: winget já considera o pacote instalado em algumas versões
        raise SystemExit(f"winget falhou ao instalar a AWS CLI (código {proc.returncode}).")
    print("  AWS CLI instalada. Feche e abra o terminal para o comando aws aparecer.")


def ensure_user_path(directory: Path) -> None:
    entry = str(directory)
    current = os.environ.get("PATH", "")
    parts = current.split(os.pathsep)
    if entry not in parts:
        os.environ["PATH"] = entry + os.pathsep + current

    if os.name == "nt":
        ensure_windows_path(directory)
        return

    line = 'export PATH="$HOME/.local/bin:$PATH"'
    marker = "# orientai: terraform no PATH"
    for name in (".bashrc", ".profile", ".zshrc"):
        if name == ".zshrc" and not str(os.environ.get("SHELL", "")).endswith("zsh"):
            continue
        path = Path.home() / name
        text = path.read_text(encoding="utf-8") if path.exists() else ""
        if marker in text or "$HOME/.local/bin" in text:
            continue
        with path.open("a", encoding="utf-8", newline="\n") as handle:
            if text and not text.endswith("\n"):
                handle.write("\n")
            handle.write(f"\n{marker}\n{line}\n")
        print(f"  PATH atualizado em {path}")


def ensure_windows_path(directory: Path) -> None:
    import winreg

    entry = str(directory)
    access = winreg.KEY_READ | winreg.KEY_SET_VALUE
    with winreg.OpenKey(winreg.HKEY_CURRENT_USER, "Environment", 0, access) as key:
        try:
            current, kind = winreg.QueryValueEx(key, "Path")
        except FileNotFoundError:
            current, kind = "", winreg.REG_EXPAND_SZ
        folders = [item for item in str(current).split(";") if item]
        if any(item.lower() == entry.lower() for item in folders):
            return
        updated = ";".join([*folders, entry])
        winreg.SetValueEx(key, "Path", 0, kind, updated)

    import ctypes

    ctypes.windll.user32.SendMessageTimeoutW(
        0xFFFF, 0x001A, 0, "Environment", 0x0002, 5000, None
    )
    print("  PATH do usuário atualizado. Feche e abra o terminal.")


def ensure_ssh_client() -> None:
    if shutil.which("ssh") and shutil.which("ssh-keygen"):
        print("  OpenSSH já está no PATH")
        return
    if os.name == "nt":
        raise SystemExit(
            "Cliente OpenSSH ausente. Em um PowerShell de administrador:\n"
            "  Add-WindowsCapability -Online -Name OpenSSH.Client~~~~0.0.1.0"
        )

    manager = None
    command: list[str] | None = None
    if shutil.which("pacman"):
        manager = "pacman"
        command = ["sudo", "-n", "pacman", "-S", "--needed", "--noconfirm", "openssh"]
    elif shutil.which("apt-get"):
        manager = "apt"
        command = ["sudo", "-n", "apt-get", "install", "-y", "openssh-client"]
    elif shutil.which("dnf"):
        manager = "dnf"
        command = ["sudo", "-n", "dnf", "install", "-y", "openssh-clients"]
    if command is None:
        raise SystemExit("OpenSSH ausente e não achei pacman, apt nem dnf.")

    print(f"  instalando OpenSSH com {manager}")
    proc = subprocess.run(command, check=False)
    if proc.returncode != 0 or not shutil.which("ssh-keygen"):
        printable = " ".join(command).replace(" -n", "", 1)
        raise SystemExit(
            "Não instalei o OpenSSH sem senha de sudo. Rode e execute este script de novo:\n"
            f"  {printable}"
        )


def ensure_key(name: str) -> None:
    folder = Path.home() / ".ssh"
    folder.mkdir(parents=True, exist_ok=True)
    if os.name != "nt":
        folder.chmod(0o700)
    private = folder / name
    public = folder / f"{name}.pub"
    if private.exists() and public.exists():
        print(f"  {private.name} já existe")
        return
    if private.exists() and not public.exists():
        with public.open("w", encoding="utf-8", newline="\n") as handle:
            subprocess.run(["ssh-keygen", "-y", "-f", str(private)], check=True, stdout=handle)
        print(f"  publiquei {public.name} a partir da chave privada que já existia")
        return
    if public.exists() and not private.exists():
        raise SystemExit(
            f"{public} existe sem a chave privada {private}. "
            "Não vou gerar outro par por cima."
        )
    subprocess.run(
        [
            "ssh-keygen",
            "-t",
            "ed25519",
            "-f",
            str(private),
            "-N",
            "",
            "-C",
            f"orientai-{name}",
        ],
        check=True,
    )
    if os.name != "nt":
        private.chmod(0o600)
        public.chmod(0o644)
    print(f"  criei {private.name} e {public.name}")


def main() -> int:
    print(f"Sistema: {'Windows' if os.name == 'nt' else terraform_os()} ({terraform_arch()})")
    tools = bin_dir()
    installed_user_binary = False

    found = terraform_version()
    if found is not None and found >= MIN_TERRAFORM:
        print(f"  Terraform {'.'.join(map(str, found))} já atende (>= 1.6)")
    else:
        if found is None:
            print("  Terraform ausente")
        else:
            print(f"  Terraform {'.'.join(map(str, found))} é anterior a 1.6")
        install_terraform(tools)
        installed_user_binary = True

    if shutil.which("aws"):
        print("  AWS CLI já está no PATH")
    elif os.name == "nt":
        install_aws_windows()
    else:
        install_aws_linux(tools)
        installed_user_binary = True

    if installed_user_binary:
        ensure_user_path(tools)

    ensure_ssh_client()
    for name in KEY_NAMES:
        ensure_key(name)

    credentials = Path.home() / ".aws" / "credentials"
    if credentials.is_file():
        print(f"  credencial AWS encontrada em {credentials}")
    else:
        print("  falta ~/.aws/credentials")
        print("  no Academy, o arquivo precisa de aws_access_key_id, aws_secret_access_key e aws_session_token")

    print("Ansible e Node.js 20 ficam de fora: o start.sh só pede os dois depois do apply.")
    print("Para subir a infra: cd Thesium/OrientAI/NF-infra && ./start.sh")
    return 0


if __name__ == "__main__":
    sys.exit(main())
