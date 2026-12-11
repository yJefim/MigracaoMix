"""Pareamento entre a interface e o agente local.

Fluxo:
1. Ao iniciar, o agente gera um código de pareamento e o mostra no console.
2. O usuário digita o código na interface (``POST /api/pair``).
3. O agente devolve um token de acesso, que a interface envia em
   ``Authorization: Bearer <token>`` em todas as chamadas.

Acesso automático: quando a interface é servida pelo próprio agente em
127.0.0.1/localhost, o token é colocado na página (``issue_token``) e o código não é
pedido. O código continua valendo só para interfaces hospedadas fora do agente.

Depois de um pareamento bem-sucedido o código é trocado. Após um número máximo de
tentativas erradas, o código também é trocado, para impedir tentativa e erro.
"""

from __future__ import annotations

import hmac
import secrets
import threading
from collections.abc import Callable
from dataclasses import dataclass, field
from datetime import datetime, timedelta, timezone

# Sem caracteres ambíguos (0/O, 1/I/L).
_ALPHABET = "ABCDEFGHJKMNPQRSTUVWXYZ23456789"
CODE_LENGTH = 8


def _now() -> datetime:
    return datetime.now(timezone.utc)


def _new_code() -> str:
    return "".join(secrets.choice(_ALPHABET) for _ in range(CODE_LENGTH))


@dataclass
class PairingManager:
    max_attempts: int = 5
    token_ttl: timedelta = timedelta(hours=12)
    on_new_code: Callable[[str], None] | None = None

    _code: str = field(default_factory=_new_code, init=False)
    _failures: int = field(default=0, init=False)
    _tokens: dict[str, datetime] = field(default_factory=dict, init=False)
    _lock: threading.Lock = field(default_factory=threading.Lock, init=False)

    @property
    def current_code(self) -> str:
        return self._code

    def _rotate_code(self) -> None:
        self._code = _new_code()
        self._failures = 0
        if self.on_new_code:
            self.on_new_code(self._code)

    def pair(self, code: str) -> str | None:
        """Valida o código e devolve um token novo, ou ``None`` se inválido."""
        normalized = (code or "").strip().upper().replace("-", "").replace(" ", "")
        with self._lock:
            if hmac.compare_digest(normalized.encode(), self._code.encode()):
                token = secrets.token_urlsafe(32)
                self._tokens[token] = _now() + self.token_ttl
                self._rotate_code()
                return token
            self._failures += 1
            if self._failures >= self.max_attempts:
                self._rotate_code()
            return None

    def issue_token(self) -> str:
        """Emite um token sem código (acesso automático pela página do próprio agente)."""
        token = secrets.token_urlsafe(32)
        with self._lock:
            self._tokens[token] = _now() + self.token_ttl
        return token

    def validate(self, token: str | None) -> bool:
        if not token:
            return False
        with self._lock:
            self._purge_expired()
            for known in self._tokens:
                if hmac.compare_digest(known.encode(), token.encode()):
                    return True
        return False

    def revoke(self, token: str) -> None:
        with self._lock:
            self._tokens.pop(token, None)

    def _purge_expired(self) -> None:
        now = _now()
        for tok in [t for t, exp in self._tokens.items() if exp <= now]:
            del self._tokens[tok]
