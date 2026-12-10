"""Última barreira antes de qualquer SQL chegar ao Firebird.

O agente nunca aceita SQL livre do usuário: os comandos vêm do query builder interno.
Mesmo assim, todo comando passa por aqui e só é liberado se for uma consulta de
leitura. Além dos comandos óbvios (INSERT, UPDATE...), bloqueia construções que
*modificam o banco mesmo dentro de um SELECT*:

- ``GEN_ID(gerador, n)`` com n ≠ 0 e ``NEXT VALUE FOR`` incrementam geradores;
- ``EXECUTE BLOCK`` / ``EXECUTE PROCEDURE`` executam código arbitrário;
- ``WITH LOCK`` grava bloqueios de registro.

Procedures selecionáveis (``SELECT * FROM PROC``) também podem gravar; por isso o
query builder só referencia tabelas e views lidas dos metadados.
"""

from __future__ import annotations

import re


class UnsafeSQLError(ValueError):
    pass


_FORBIDDEN = re.compile(
    r"""\b(
        insert|update|delete|merge|upsert|
        alter|create|recreate|drop|declare|
        grant|revoke|commit|rollback|savepoint|release|
        execute|exec|
        post_event|
        rdb\$set_context
    )\b""",
    re.IGNORECASE | re.VERBOSE,
)
_NEXT_VALUE = re.compile(r"\bnext\s+value\s+for\b", re.IGNORECASE)
_WITH_LOCK = re.compile(r"\bwith\s+lock\b", re.IGNORECASE)
_GEN_ID = re.compile(r"\bgen_id\s*\(\s*[^,]+,\s*([^)]+)\)", re.IGNORECASE)


def _strip_literals_and_comments(sql: str) -> str:
    """Remove strings, identificadores entre aspas e comentários antes da análise."""
    sql = re.sub(r"/\*.*?\*/", " ", sql, flags=re.DOTALL)
    sql = re.sub(r"--[^\n]*", " ", sql)
    sql = re.sub(r"'(?:''|[^'])*'", "''", sql)
    sql = re.sub(r'"(?:""|[^"])*"', '""', sql)
    return sql


def assert_read_only(sql: str) -> str:
    """Valida o comando e o devolve inalterado; levanta ``UnsafeSQLError`` se inseguro."""
    if not sql or not sql.strip():
        raise UnsafeSQLError("Comando vazio.")

    code = _strip_literals_and_comments(sql).strip()
    if code.endswith(";"):
        code = code[:-1].rstrip()
    if ";" in code:
        raise UnsafeSQLError("Mais de um comando na mesma instrução.")

    first = code.split(None, 1)[0].upper()
    if first not in {"SELECT", "WITH"}:
        raise UnsafeSQLError("Somente consultas SELECT são permitidas.")

    if m := _FORBIDDEN.search(code):
        raise UnsafeSQLError(f"Palavra-chave não permitida em consulta de leitura: {m.group(1).upper()}.")
    if _NEXT_VALUE.search(code):
        raise UnsafeSQLError("NEXT VALUE FOR altera geradores e não é permitido.")
    if _WITH_LOCK.search(code):
        raise UnsafeSQLError("WITH LOCK grava bloqueios e não é permitido.")
    for m in _GEN_ID.finditer(code):
        if m.group(1).strip() != "0":
            raise UnsafeSQLError("GEN_ID com incremento altera geradores e não é permitido.")
    return sql
