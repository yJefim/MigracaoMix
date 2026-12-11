"""Gerenciamento das sessões de importação.

Regras (seção 9 da especificação):
- Cada importação é uma sessão independente, com pasta temporária própria.
- Iniciar uma nova importação encerra e limpa a sessão anterior.
- Sessões sem atividade além do TTL são removidas automaticamente.
- Na inicialização do agente, pastas órfãs de execuções anteriores são removidas.

Recursos ligados à sessão (conexão Firebird, arquivos, jobs) são registrados como
"finalizadores" e executados no encerramento. As fases seguintes usam esse gancho.
"""

from __future__ import annotations

import logging
import os
import shutil
import stat
import threading
import uuid
from collections.abc import Callable
from dataclasses import dataclass, field
from datetime import datetime, timedelta, timezone
from enum import Enum
from pathlib import Path
from typing import Any

log = logging.getLogger(__name__)

# Prefixo das pastas de sessão, para que a limpeza nunca apague nada além delas.
SESSION_DIR_PREFIX = "sessao-"


def _now() -> datetime:
    return datetime.now(timezone.utc)


def remove_tree(path: Path) -> None:
    """Apaga uma pasta, inclusive arquivos somente leitura (o Windows os protege)."""

    def _retry(func, target, _exc):
        try:
            os.chmod(target, stat.S_IREAD | stat.S_IWRITE)
            func(target)
        except OSError:
            log.warning("Não foi possível remover %s", Path(target).name)

    if path.exists():
        shutil.rmtree(path, onexc=_retry) if _HAS_ONEXC else shutil.rmtree(path, onerror=_retry)


_HAS_ONEXC = "onexc" in shutil.rmtree.__code__.co_varnames


class Stage(str, Enum):
    CONEXAO = "conexao"
    EXPLORADOR = "explorador"
    TEMPLATE = "template"
    MAPEAMENTO = "mapeamento"
    PROCESSAMENTO = "processamento"
    RESULTADO = "resultado"


@dataclass
class Session:
    id: str
    temp_dir: Path
    created_at: datetime = field(default_factory=_now)
    last_activity: datetime = field(default_factory=_now)
    stage: Stage = Stage.CONEXAO
    # Recursos da sessão (conexão Firebird, verificação de integridade...).
    extras: dict[str, Any] = field(default_factory=dict, repr=False)
    _finalizers: list[Callable[[], None]] = field(default_factory=list, repr=False)

    def touch(self) -> None:
        self.last_activity = _now()

    def add_finalizer(self, fn: Callable[[], None]) -> None:
        """Registra uma ação de limpeza (fechar conexão, apagar arquivo...)."""
        self._finalizers.append(fn)

    @property
    def sistema(self) -> str:
        return self.extras.get("sistema", "outros")

    def public(self) -> dict:
        return {
            "id": self.id,
            "sistema": self.sistema,
            "created_at": self.created_at.isoformat(),
            "last_activity": self.last_activity.isoformat(),
            "stage": self.stage.value,
        }


class SessionManager:
    """Mantém no máximo uma sessão ativa por agente."""

    def __init__(self, temp_root: Path, ttl: timedelta) -> None:
        self.temp_root = temp_root
        self.ttl = ttl
        self._current: Session | None = None
        self._lock = threading.RLock()

    # ---------------------------------------------------------------- ciclo de vida
    def start(self, sistema: str | None = None) -> Session:
        """Inicia uma nova importação, encerrando a anterior."""
        with self._lock:
            if self._current is not None:
                self._close(self._current, motivo="nova importação")
            session_id = uuid.uuid4().hex
            temp_dir = self.temp_root / f"{SESSION_DIR_PREFIX}{session_id}"
            temp_dir.mkdir(parents=True, exist_ok=False)
            self._current = Session(id=session_id, temp_dir=temp_dir)
            if sistema:
                self._current.extras["sistema"] = sistema
            log.info("Sessão %s iniciada", session_id[:8])
            return self._current

    def current(self) -> Session | None:
        with self._lock:
            return self._current

    def get(self, session_id: str) -> Session | None:
        with self._lock:
            if self._current and self._current.id == session_id:
                self._current.touch()
                return self._current
            return None

    def end(self, session_id: str) -> bool:
        with self._lock:
            if self._current and self._current.id == session_id:
                self._close(self._current, motivo="encerrada pelo usuário")
                self._current = None
                return True
            return False

    def shutdown(self) -> None:
        with self._lock:
            if self._current is not None:
                self._close(self._current, motivo="agente finalizado")
                self._current = None

    # ---------------------------------------------------------------- limpeza
    def expire_idle(self) -> bool:
        """Encerra a sessão atual se estiver inativa além do TTL."""
        with self._lock:
            s = self._current
            if s and _now() - s.last_activity > self.ttl:
                self._close(s, motivo="inatividade")
                self._current = None
                return True
            return False

    def sweep_orphans(self) -> int:
        """Remove pastas de sessão deixadas por execuções anteriores."""
        if not self.temp_root.exists():
            return 0
        removed = 0
        with self._lock:
            active = self._current.temp_dir if self._current else None
            for entry in self.temp_root.iterdir():
                if entry.is_dir() and entry.name.startswith(SESSION_DIR_PREFIX) and entry != active:
                    remove_tree(entry)
                    removed += 1
        if removed:
            log.info("%d pasta(s) de sessão órfã(s) removida(s)", removed)
        return removed

    def _close(self, session: Session, motivo: str) -> None:
        for fn in reversed(session._finalizers):
            try:
                fn()
            except Exception:  # noqa: BLE001 — limpeza não pode interromper as demais
                log.exception("Falha ao executar finalizador da sessão %s", session.id[:8])
        session._finalizers.clear()
        session.extras.clear()
        remove_tree(session.temp_dir)
        log.info("Sessão %s encerrada (%s)", session.id[:8], motivo)
