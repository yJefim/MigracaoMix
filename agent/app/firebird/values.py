"""Conversão de valores do Firebird para JSON exibível na interface.

Usado só para visualização (amostras). A extração para o Excel (Fase 6) preserva os
tipos originais e não passa por aqui.
"""

from __future__ import annotations

import datetime as dt
from decimal import Decimal
from typing import Any

MAX_TEXT = 500
JS_SAFE_INT = 2**53 - 1


def to_display(
    value: Any, text_limit: int = MAX_TEXT, fallback_encoding: str = "cp1252", scale: int | None = None
) -> Any:
    """``scale``: casas decimais da coluna, para exibir 1500.50 e não 1500.5."""
    if scale and isinstance(value, (Decimal, int, float)) and not isinstance(value, bool):
        return format(Decimal(str(value)).quantize(Decimal(1).scaleb(-scale)), "f")
    if value is None or isinstance(value, bool):
        return value
    if isinstance(value, int):
        return value if abs(value) <= JS_SAFE_INT else str(value)
    if isinstance(value, float):
        return value
    if isinstance(value, Decimal):
        return format(value, "f")
    if isinstance(value, dt.datetime):
        return value.isoformat(sep=" ")
    if isinstance(value, (dt.date, dt.time)):
        return value.isoformat()
    if isinstance(value, (bytes, bytearray, memoryview)):
        raw = bytes(value)
        if _looks_binary(raw):
            return f"<binário: {len(raw)} bytes>"
        try:
            text = raw.decode("utf-8")
        except UnicodeDecodeError:
            text = raw.decode(fallback_encoding, errors="replace")
        return _truncate(text, text_limit)
    if isinstance(value, str):
        return _truncate(value, text_limit)
    return _truncate(str(value), text_limit)


def _looks_binary(raw: bytes) -> bool:
    sample = raw[:256]
    return any(b < 9 or 13 < b < 32 for b in sample)


def _truncate(text: str, limit: int) -> str:
    return text if len(text) <= limit else text[:limit] + "…"
