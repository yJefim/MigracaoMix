from __future__ import annotations

import datetime as dt
from decimal import Decimal

import pytest

from app.firebird import query_builder as qb
from app.firebird.metadata import Column, Relation, Schema, describe_type
from app.firebird.sql_guard import assert_read_only
from app.firebird.values import to_display


@pytest.mark.parametrize(
    ("args", "sql", "category"),
    [
        ((8, 0, 4, 0, 0, None, None), "INTEGER", "inteiro"),
        ((7, 0, 2, 0, 0, None, None), "SMALLINT", "inteiro"),
        ((16, 0, 8, 0, 0, None, None), "BIGINT", "inteiro"),
        ((16, 1, 8, 15, -2, None, None), "NUMERIC(15,2)", "decimal"),
        ((8, 2, 4, 9, -3, None, None), "DECIMAL(9,3)", "decimal"),
        ((8, 0, 4, None, -2, None, None), "NUMERIC(9,2)", "decimal"),  # dialeto antigo sem precisão
        ((27, 0, 8, 15, -2, None, None), "NUMERIC(15,2)", "decimal"),  # NUMERIC em dialeto 1
        ((27, 0, 8, 0, 0, None, None), "DOUBLE PRECISION", "real"),
        ((12, 0, 4, 0, 0, None, None), "DATE", "data"),
        ((13, 0, 4, 0, 0, None, None), "TIME", "hora"),
        ((35, 0, 8, 0, 0, None, None), "TIMESTAMP", "data_hora"),
        ((37, 0, 60, 0, 0, 60, "WIN1252"), "VARCHAR(60) CHARACTER SET WIN1252", "texto"),
        ((14, 0, 3, 0, 0, None, None), "CHAR(3)", "texto"),
        ((14, 0, 16, 0, 0, 16, "OCTETS"), "CHAR(16) CHARACTER SET OCTETS", "binario"),
        ((261, 1, 8, 0, 0, None, "NONE"), "BLOB SUB_TYPE TEXT CHARACTER SET NONE", "texto_longo"),
        ((261, 0, 8, 0, 0, None, None), "BLOB SUB_TYPE 0", "binario"),
    ],
)
def test_descricao_de_tipos(args, sql, category):
    t = describe_type(*args)
    assert (t.sql, t.category) == (sql, category)


def _schema() -> Schema:
    col = lambda n, p: Column(n, p, "INTEGER", "inteiro", True, None, False, None)  # noqa: E731
    return Schema(
        relations={
            "CLIENTES": Relation("CLIENTES", "tabela", None, [col("ID", 0), col("NOME", 1)]),
            'Mi"sta': Relation('Mi"sta', "tabela", None, [col("a b", 0)]),
        },
        foreign_keys=[],
    )


def test_identificadores_sempre_entre_aspas():
    assert qb.quote_ident("CLIENTES") == '"CLIENTES"'
    assert qb.quote_ident('a"b') == '"a""b"'


def test_amostra_usa_somente_nomes_do_banco():
    sql = qb.build_sample(_schema(), "CLIENTES", ["NOME"], limit=10)
    assert sql == 'SELECT FIRST 10 "NOME" FROM "CLIENTES"'
    assert_read_only(sql)
    assert qb.build_sample(_schema(), 'Mi"sta') == 'SELECT FIRST 50 "a b" FROM "Mi""sta"'


@pytest.mark.parametrize("limit", [0, -5, 10_000])
def test_limite_da_amostra_e_contido(limit):
    sql = qb.build_sample(_schema(), "CLIENTES", limit=limit)
    n = int(sql.split()[2])
    assert 1 <= n <= qb.MAX_SAMPLE_ROWS


@pytest.mark.parametrize(
    ("table", "cols"),
    [("NAO_EXISTE", None), ('CLIENTES"; DELETE FROM "CLIENTES', None), ("CLIENTES", ["SENHA"])],
)
def test_nomes_desconhecidos_sao_recusados(table, cols):
    with pytest.raises(qb.UnknownIdentifierError):
        qb.build_sample(_schema(), table, cols)


@pytest.mark.parametrize(
    ("value", "expected"),
    [
        (None, None),
        (Decimal("12.3400"), "12.3400"),
        (2**60, str(2**60)),
        (dt.datetime(2026, 12, 10, 18, 30), "2026-12-10 18:30:00"),
        (dt.date(2026, 1, 2), "2026-01-02"),
        ("Ação".encode("cp1252"), "Ação"),
        (bytes([0, 1, 2, 3]), "<binário: 4 bytes>"),
        ("x" * 600, "x" * 500 + "…"),
    ],
)
def test_conversao_para_exibicao(value, expected):
    assert to_display(value) == expected


def test_casas_decimais_da_coluna():
    assert to_display(Decimal("1500.5"), scale=2) == "1500.50"
    assert to_display(12.9, scale=4) == "12.9000"
    assert to_display(None, scale=2) is None
