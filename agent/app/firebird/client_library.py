"""Localização da biblioteca cliente do Firebird (fbclient) e checagem de arquitetura.

O processo Python e a DLL precisam ter a mesma arquitetura: um Python de 32 bits só
carrega um ``fbclient.dll`` de 32 bits. A arquitetura do *servidor* Firebird não
importa para a conexão — só a do cliente carregado pelo agente.

Recomendação do projeto: agente em Python 32 bits (x86), que roda em Windows de 32 e
de 64 bits e usa o mesmo ``fbclient.dll`` do Firebird 2.5 x86 instalado.
"""

from __future__ import annotations

import ctypes.util
import os
import platform
import struct
import sys
from dataclasses import dataclass
from pathlib import Path

PE_MACHINES = {0x14C: "x86", 0x8664: "x64", 0xAA64: "arm64"}


def python_arch() -> str:
    if struct.calcsize("P") == 4:
        return "x86"
    return "arm64" if platform.machine().lower() in {"arm64", "aarch64"} else "x64"


def dll_arch(path: Path) -> str | None:
    """Arquitetura de uma DLL Windows (cabeçalho PE). ``None`` se não for PE."""
    try:
        with open(path, "rb") as fh:
            if fh.read(2) != b"MZ":
                return None
            fh.seek(0x3C)
            (pe_offset,) = struct.unpack("<I", fh.read(4))
            fh.seek(pe_offset)
            if fh.read(4) != b"PE\0\0":
                return None
            (machine,) = struct.unpack("<H", fh.read(2))
            return PE_MACHINES.get(machine, hex(machine))
    except OSError:
        return None


def _registry_root_dirs() -> list[Path]:
    """Pastas de instalação do Firebird registradas no Windows."""
    if sys.platform != "win32":
        return []
    import winreg  # noqa: PLC0415 — só existe no Windows

    found: list[Path] = []
    keys = [
        r"SOFTWARE\Firebird Project\Firebird Server\Instances",
        r"SOFTWARE\WOW6432Node\Firebird Project\Firebird Server\Instances",
    ]
    for key in keys:
        try:
            with winreg.OpenKey(winreg.HKEY_LOCAL_MACHINE, key) as k:
                value, _ = winreg.QueryValueEx(k, "DefaultInstance")
                found.append(Path(value))
        except OSError:
            continue
    return found


def candidate_paths(configured: Path | None, vendor_dir: Path) -> list[Path]:
    """Lista ordenada de lugares onde procurar o fbclient."""
    if configured:
        return [configured]
    if sys.platform != "win32":
        # Linux/macOS: usado em desenvolvimento e nos testes automatizados.
        dirs = [Path("/usr/lib/x86_64-linux-gnu"), Path("/usr/lib64"), Path("/usr/lib"), Path("/opt/firebird/lib")]
        names = ["libfbclient.so.2", "libfbclient.so", "libfbclient.dylib"]
        found = [d / n for d in dirs for n in names]
        lib = ctypes.util.find_library("fbclient")
        return found + ([Path(lib)] if lib and Path(lib).is_absolute() else [])

    pf86 = Path(os.environ.get("ProgramFiles(x86)", r"C:\Program Files (x86)"))
    pf = Path(os.environ.get("ProgramFiles", r"C:\Program Files"))
    windir = Path(os.environ.get("WINDIR", r"C:\Windows"))
    roots = [
        *_registry_root_dirs(),
        pf86 / "Firebird" / "Firebird_2_5",
        pf / "Firebird" / "Firebird_2_5",
    ]
    paths = [vendor_dir / "fbclient.dll"]
    for root in roots:
        paths += [root / "bin" / "fbclient.dll", root / "fbclient.dll"]
    paths += [windir / "SysWOW64" / "fbclient.dll", windir / "System32" / "fbclient.dll"]
    # Remove duplicados preservando a ordem.
    seen: set[str] = set()
    return [p for p in paths if not (str(p).lower() in seen or seen.add(str(p).lower()))]


@dataclass
class ClientLibrary:
    path: Path | None
    arch: str | None
    python_arch: str
    ok: bool
    message: str

    def public(self) -> dict:
        return {
            "path": str(self.path) if self.path else None,
            "arch": self.arch,
            "python_arch": self.python_arch,
            "ok": self.ok,
            "message": self.message,
        }


def locate(configured: Path | None, vendor_dir: Path) -> ClientLibrary:
    py = python_arch()
    mismatched: list[tuple[Path, str | None]] = []
    for path in candidate_paths(configured, vendor_dir):
        if not path.is_file():
            continue
        arch = dll_arch(path) if sys.platform == "win32" else py
        if arch == py:
            return ClientLibrary(path, arch, py, True, "Biblioteca cliente do Firebird encontrada.")
        mismatched.append((path, arch))

    if mismatched:
        path, arch = mismatched[0]
        return ClientLibrary(
            path,
            arch,
            py,
            False,
            f"O fbclient encontrado é {arch}, mas o agente está rodando em Python {py}. "
            f"Use um Python {arch} para executar o agente.",
        )
    return ClientLibrary(
        None, None, py, False, "Biblioteca cliente do Firebird (fbclient) não encontrada neste computador."
    )
