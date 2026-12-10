"""Verificação de integridade do arquivo .FDB (SHA-256 antes e depois).

Uso opcional: calcula o hash antes de conectar e de novo depois de desconectar. Se os
valores forem iguais, o arquivo não foi alterado durante a sessão.

Só faz sentido quando NENHUM outro sistema está usando o banco: se um ERP estiver
gravando no arquivo, o hash muda por causa dele, não do agente.

O cálculo roda em segundo plano e informa o progresso.
"""

from __future__ import annotations

import hashlib
import logging
import threading
from enum import Enum
from pathlib import Path

log = logging.getLogger(__name__)
CHUNK = 4 * 1024 * 1024


class IntegrityState(str, Enum):
    IDLE = "inativa"
    BASELINE_RUNNING = "calculando_inicial"
    BASELINE_READY = "inicial_pronto"
    FINAL_RUNNING = "calculando_final"
    UNCHANGED = "inalterado"
    CHANGED = "alterado"
    CANCELLED = "cancelada"
    ERROR = "erro"


class IntegrityCheck:
    def __init__(self, path: Path) -> None:
        self.path = path
        self.state = IntegrityState.IDLE
        self.progress = 0.0
        self.baseline: str | None = None
        self.final: str | None = None
        self.error: str | None = None
        self._cancel = threading.Event()
        self._thread: threading.Thread | None = None

    @property
    def running(self) -> bool:
        return self.state in (IntegrityState.BASELINE_RUNNING, IntegrityState.FINAL_RUNNING)

    def start_baseline(self) -> None:
        self._start(IntegrityState.BASELINE_RUNNING)

    def start_final(self) -> None:
        if self.baseline:
            self._start(IntegrityState.FINAL_RUNNING)

    def cancel(self) -> None:
        self._cancel.set()

    def wait(self, timeout: float | None = None) -> None:
        if self._thread:
            self._thread.join(timeout)

    def _start(self, state: IntegrityState) -> None:
        if self.running:
            return
        self.state, self.progress, self.error = state, 0.0, None
        self._cancel.clear()
        self._thread = threading.Thread(target=self._run, args=(state,), daemon=True, name="integridade-fdb")
        self._thread.start()

    def _run(self, state: IntegrityState) -> None:
        try:
            digest = self._hash()
        except _Cancelled:
            self.state = IntegrityState.CANCELLED
            return
        except OSError as exc:
            self.state, self.error = IntegrityState.ERROR, f"Não foi possível ler o arquivo: {exc.strerror}"
            return
        if state is IntegrityState.BASELINE_RUNNING:
            self.baseline, self.state = digest, IntegrityState.BASELINE_READY
        else:
            self.final = digest
            self.state = IntegrityState.UNCHANGED if digest == self.baseline else IntegrityState.CHANGED
            if self.state is IntegrityState.CHANGED:
                log.warning("Integridade: o arquivo %s mudou durante a sessão", self.path.name)

    def _hash(self) -> str:
        total = max(self.path.stat().st_size, 1)
        done = 0
        h = hashlib.sha256()
        with open(self.path, "rb") as fh:
            while chunk := fh.read(CHUNK):
                if self._cancel.is_set():
                    raise _Cancelled
                h.update(chunk)
                done += len(chunk)
                self.progress = done / total
        self.progress = 1.0
        return h.hexdigest()

    def public(self) -> dict:
        return {
            "state": self.state.value,
            "progress": round(self.progress, 4),
            "baseline": self.baseline,
            "final": self.final,
            "error": self.error,
        }


class _Cancelled(Exception):
    pass
