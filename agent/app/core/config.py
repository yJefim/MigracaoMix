"""Configuração do agente local.

Valores podem ser sobrescritos por variáveis de ambiente com prefixo ``MIGRACAO_``
(ex.: ``MIGRACAO_PORT=9000``) ou por um arquivo ``.env`` na pasta do agente.
"""

from __future__ import annotations

import ipaddress
import os
import sys
import tempfile
from functools import lru_cache
from pathlib import Path

from pydantic import field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

APP_NAME = "Migração Mix — Agente Local"
APP_VERSION = "1.0.0"


EMPACOTADO = bool(getattr(sys, "frozen", False))  # rodando como MigracaoMix.exe (PyInstaller)


def _frontend_dist() -> Path:
    """Build da interface: dentro do .exe ou, em desenvolvimento, em frontend/dist."""
    if EMPACOTADO:
        return Path(getattr(sys, "_MEIPASS", Path(sys.executable).parent)) / "frontend_dist"
    return Path(__file__).resolve().parents[3] / "frontend" / "dist"


def _vendor_firebird() -> Path:
    """fbclient.dll opcional: ao lado do .exe (pasta firebird) ou em agent/vendor/firebird."""
    if EMPACOTADO:
        return Path(sys.executable).parent / "firebird"
    return Path(__file__).resolve().parents[2] / "vendor" / "firebird"


def _pasta_dados() -> Path:
    """Configurações do usuário (mapeamentos salvos). Nunca dados extraídos."""
    base = os.environ.get("APPDATA")
    return Path(base) / "MigracaoMix" if base else Path.home() / ".migracaomix"


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_prefix="MIGRACAO_", env_file=None if EMPACOTADO else ".env", extra="ignore"
    )

    host: str = "127.0.0.1"
    port: int = 8765

    # Origens do navegador autorizadas a falar com o agente.
    allowed_origins: list[str] = [
        "http://127.0.0.1:8765",
        "http://localhost:8765",
        "http://127.0.0.1:5173",
        "http://localhost:5173",
    ]

    # Sessões
    session_ttl_minutes: int = 60
    cleanup_interval_seconds: int = 60
    temp_root: Path = Path(tempfile.gettempdir()) / "migracaomix"

    # Configurações persistentes (mapeamentos salvos)
    data_dir: Path = _pasta_dados()

    # Pareamento
    pairing_max_attempts: int = 5
    token_ttl_hours: int = 12

    # Firebird
    firebird_client_library: Path | None = None  # caminho explícito do fbclient.dll
    firebird_vendor_dir: Path = _vendor_firebird()
    open_browser: bool = True

    # Build do frontend servido pelo próprio agente (modo principal de acesso).
    frontend_dist: Path | None = _frontend_dist()

    @field_validator("host")
    @classmethod
    def _somente_loopback(cls, value: str) -> str:
        """O agente nunca pode escutar fora da interface local."""
        if value == "localhost":
            return "127.0.0.1"
        try:
            if not ipaddress.ip_address(value).is_loopback:
                raise ValueError
        except ValueError as exc:
            raise ValueError("O agente só pode escutar em endereço local (127.0.0.1).") from exc
        return value


@lru_cache
def get_settings() -> Settings:
    return Settings()
