"""Logging com redação de dados sensíveis.

Nenhuma senha, token, código de pareamento ou cabeçalho de autorização pode chegar
aos logs. O filtro age sobre a mensagem já formatada, então protege inclusive logs de
bibliotecas de terceiros (uvicorn, fdb etc.).
"""

from __future__ import annotations

import logging
import re

REDACTED = "***"

_PATTERNS: list[re.Pattern[str]] = [
    # Authorization: Bearer xxx
    re.compile(r"(?i)(bearer\s+)([A-Za-z0-9._~+/=-]+)"),
    # chave=valor / chave: valor / "chave": "valor"
    re.compile(
        r"""(?ix)
        (["']?(?:password|passwd|senha|pwd|token|secret|pairing_code|code|authorization)["']?
        \s*[:=]\s*["']?)
        ([^"'\s,;&}]+)
        """
    ),
]


def redact(text: str) -> str:
    """Remove valores sensíveis de um texto."""
    for pattern in _PATTERNS:
        text = pattern.sub(lambda m: f"{m.group(1)}{REDACTED}", text)
    return text


class RedactingFilter(logging.Filter):
    def filter(self, record: logging.LogRecord) -> bool:
        message = record.getMessage()
        cleaned = redact(message)
        if cleaned != message:
            record.msg = cleaned
            record.args = None
        return True


def configure_logging(level: int = logging.INFO) -> None:
    handler = logging.StreamHandler()
    handler.setFormatter(logging.Formatter("%(asctime)s %(levelname)s %(name)s: %(message)s"))
    handler.addFilter(RedactingFilter())

    root = logging.getLogger()
    root.handlers.clear()
    root.addHandler(handler)
    root.setLevel(level)

    for name in ("uvicorn", "uvicorn.error", "uvicorn.access"):
        lg = logging.getLogger(name)
        lg.handlers.clear()
        lg.propagate = True
