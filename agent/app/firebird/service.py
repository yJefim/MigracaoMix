"""Serviço de conexão Firebird ligado à sessão de importação.

Cada sessão tem no máximo uma conexão. A senha é usada só no momento de conectar e
não fica guardada. Desconectar, trocar de banco ou encerrar a sessão fecha a conexão.
"""

from __future__ import annotations

import json
import logging
import subprocess
import sys
from collections.abc import Callable
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path

from app.firebird import ods
from app.firebird.client_library import ClientLibrary, locate
from app.firebird.driver import ConnectionParams, FdbDriver, FirebirdDriver, FirebirdError, ReadOnlyConnection
from app.firebird.integrity import IntegrityCheck
from app.sessions.manager import Session, Stage

log = logging.getLogger(__name__)

ALLOWED_SUFFIXES = {".fdb", ".gdb"}
EXTRA_CONNECTION = "firebird"
EXTRA_INTEGRITY = "integrity"


class ConnectionInputError(ValueError):
    """Dados informados pelo usuário inválidos (caminho, extensão...)."""


class ConnectionConflict(RuntimeError):
    """Operação incompatível com o estado atual (ex.: verificação em andamento)."""


@dataclass
class ActiveConnection:
    conn: ReadOnlyConnection
    database: Path
    user: str
    charset: str | None
    host: str | None
    connected_at: datetime

    def public(self) -> dict:
        st = self.database.stat() if self.database.exists() else None
        return {
            "database": str(self.database),
            "file_name": self.database.name,
            "file_size": st.st_size if st else None,
            "user": self.user,
            "charset": self.charset,
            "host": self.host,
            "connected_at": self.connected_at.isoformat(),
            "info": self.conn.info.public(),
        }


def validate_database_path(raw: str) -> Path:
    if not raw or not raw.strip():
        raise ConnectionInputError("Informe o caminho do arquivo do banco.")
    path = Path(raw.strip().strip('"'))
    if not path.is_absolute():
        raise ConnectionInputError("Informe o caminho completo do arquivo.")
    if path.suffix.lower() not in ALLOWED_SUFFIXES:
        raise ConnectionInputError("Selecione um arquivo .FDB ou .GDB.")
    if not path.is_file():
        raise ConnectionInputError("Arquivo não encontrado.")
    return path


def inspect_file(path: Path) -> dict:
    """Informações do arquivo lidas sem abrir o banco."""
    try:
        header = ods.read_header(path)
    except ods.NotAFirebirdFile as exc:
        raise ConnectionInputError(str(exc)) from None
    except OSError as exc:
        raise ConnectionInputError(f"Não foi possível ler o arquivo: {exc.strerror}") from None
    return {
        "database": str(path),
        "file_name": path.name,
        "file_size": path.stat().st_size,
        "header": header.public(),
    }


class FirebirdService:
    def __init__(
        self,
        client_library: ClientLibrary,
        driver_factory: Callable[[Path], FirebirdDriver] = FdbDriver,
    ) -> None:
        self.client = client_library
        self._driver_factory = driver_factory
        self._driver: FirebirdDriver | None = None

    @classmethod
    def from_settings(cls, configured: Path | None, vendor_dir: Path) -> FirebirdService:
        client = locate(configured, vendor_dir)
        if client.ok:
            log.info("fbclient: %s (%s)", client.path, client.arch)
        else:
            log.warning("fbclient: %s", client.message)
        return cls(client)

    @property
    def driver(self) -> FirebirdDriver:
        if not self.client.ok or not self.client.path:
            raise FirebirdError(self.client.message)
        if self._driver is None:
            self._driver = self._driver_factory(self.client.path)
        return self._driver

    # ------------------------------------------------------------------ arquivo
    @staticmethod
    def pick_file(timeout: int = 600) -> str:
        """Abre o diálogo nativo do sistema e devolve o caminho escolhido ("" se cancelado)."""
        if getattr(sys, "frozen", False):
            cmd = [sys.executable, "--escolher-arquivo"]
            cwd = None
        else:
            cmd = [sys.executable, "-m", "app.tools.pick_file"]
            cwd = str(Path(__file__).resolve().parents[2])
        try:
            out = subprocess.run(cmd, cwd=cwd, capture_output=True, text=True, timeout=timeout, check=False)
            data = json.loads(out.stdout.strip().splitlines()[-1])
        except (subprocess.TimeoutExpired, json.JSONDecodeError, IndexError):
            raise ConnectionConflict("Não foi possível abrir o seletor de arquivos.") from None
        if "error" in data:
            raise ConnectionConflict("Seletor de arquivos indisponível. Informe o caminho manualmente.")
        return data.get("path", "")

    # ------------------------------------------------------------------ conexão
    def _params(self, database: str, user: str, password: str, charset: str | None, host: str | None, port: int | None):
        path = validate_database_path(database)
        header = inspect_file(path)["header"]
        if not header["supported"]:
            raise ConnectionInputError(
                f"Este arquivo é do {header['firebird_version']} (ODS {header['ods']}). "
                "A versão atual do agente suporta bancos do Firebird 2.5 ou anteriores."
            )
        if not user:
            raise ConnectionInputError("Informe o usuário.")
        return ConnectionParams(
            database=path,
            user=user,
            password=password,
            charset=(charset or "").strip().upper() or None,
            host=(host or "").strip() or None,
            port=port,
        )

    def test(self, **kwargs) -> dict:
        """Abre uma conexão, lê as informações e fecha imediatamente."""
        params = self._params(**kwargs)
        conn = self.driver.connect(params)
        try:
            return conn.info.public()
        finally:
            conn.close()

    def connect(self, session: Session, **kwargs) -> dict:
        integrity: IntegrityCheck | None = session.extras.get(EXTRA_INTEGRITY)
        if integrity and integrity.running:
            raise ConnectionConflict("Aguarde o fim da verificação de integridade antes de conectar.")

        params = self._params(**kwargs)
        self.disconnect(session)  # trocar de banco fecha o anterior
        conn = self.driver.connect(params)
        active = ActiveConnection(
            conn=conn,
            database=params.database,
            user=params.user,
            charset=params.charset,
            host=params.host,
            connected_at=datetime.now(timezone.utc),
        )
        session.extras[EXTRA_CONNECTION] = active
        session.stage = Stage.EXPLORADOR
        if not session.extras.get("_fb_finalizer"):
            session.add_finalizer(lambda: self._cleanup(session))
            session.extras["_fb_finalizer"] = True
        log.info("Conectado a %s (sessão %s)", params.database.name, session.id[:8])
        return active.public()

    def disconnect(self, session: Session) -> bool:
        active: ActiveConnection | None = session.extras.pop(EXTRA_CONNECTION, None)
        if not active:
            return False
        active.conn.close()
        session.stage = Stage.CONEXAO
        log.info("Desconectado de %s", active.database.name)
        integrity: IntegrityCheck | None = session.extras.get(EXTRA_INTEGRITY)
        if integrity and integrity.path == active.database and integrity.baseline:
            integrity.start_final()
        return True

    def active(self, session: Session) -> ActiveConnection | None:
        return session.extras.get(EXTRA_CONNECTION)

    # ------------------------------------------------------------------ integridade
    def start_integrity(self, session: Session, database: str) -> dict:
        path = validate_database_path(database)
        if self.active(session):
            raise ConnectionConflict("Desconecte o banco antes de iniciar a verificação de integridade.")
        current: IntegrityCheck | None = session.extras.get(EXTRA_INTEGRITY)
        if current and current.running:
            raise ConnectionConflict("Já existe uma verificação em andamento.")
        check = IntegrityCheck(path)
        session.extras[EXTRA_INTEGRITY] = check
        if not session.extras.get("_fb_finalizer"):
            session.add_finalizer(lambda: self._cleanup(session))
            session.extras["_fb_finalizer"] = True
        check.start_baseline()
        return check.public()

    def integrity(self, session: Session) -> dict | None:
        check: IntegrityCheck | None = session.extras.get(EXTRA_INTEGRITY)
        if not check:
            return None
        return {"database": str(check.path), **check.public()}

    def _cleanup(self, session: Session) -> None:
        active: ActiveConnection | None = session.extras.pop(EXTRA_CONNECTION, None)
        if active:
            active.conn.close()
        check: IntegrityCheck | None = session.extras.pop(EXTRA_INTEGRITY, None)
        if check:
            check.cancel()
