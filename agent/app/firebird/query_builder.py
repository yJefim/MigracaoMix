"""Montagem de consultas de leitura a partir de nomes validados nos metadados.

Regra: nenhum nome de tabela ou coluna vindo da interface entra no SQL sem antes ser
encontrado no ``Schema`` lido do próprio banco. Os nomes são sempre colocados entre
aspas duplas (preserva maiúsculas/minúsculas e impede injeção), e valores entram
somente como parâmetros (``?``).
"""

from __future__ import annotations

from collections.abc import Sequence

from app.firebird.metadata import Schema

MAX_SAMPLE_ROWS = 200


class UnknownIdentifierError(ValueError):
    pass


def quote_ident(name: str) -> str:
    """Identificador entre aspas duplas, com aspas internas duplicadas."""
    return '"' + name.replace('"', '""') + '"'


def _relation(schema: Schema, table: str):
    rel = schema.get(table)
    if rel is None:
        raise UnknownIdentifierError(f"Tabela ou view não encontrada: {table}")
    return rel


def resolve_columns(schema: Schema, table: str, columns: Sequence[str] | None) -> list[str]:
    rel = _relation(schema, table)
    if not columns:
        return [c.name for c in rel.columns]
    unknown = [c for c in columns if rel.column(c) is None]
    if unknown:
        raise UnknownIdentifierError(f"Coluna(s) não encontrada(s) em {table}: {', '.join(unknown)}")
    return list(columns)


def build_sample(schema: Schema, table: str, columns: Sequence[str] | None = None, limit: int = 50) -> str:
    """``SELECT FIRST n`` das colunas pedidas (ou todas)."""
    cols = resolve_columns(schema, table, columns)
    limit = max(1, min(int(limit), MAX_SAMPLE_ROWS))
    col_sql = ", ".join(quote_ident(c) for c in cols)
    return f"SELECT FIRST {limit} {col_sql} FROM {quote_ident(_relation(schema, table).name)}"


def build_count(schema: Schema, table: str) -> str:
    return f"SELECT COUNT(*) FROM {quote_ident(_relation(schema, table).name)}"
