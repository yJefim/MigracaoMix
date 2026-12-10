"""Testes com um Firebird de verdade.

Rodam quando a biblioteca cliente está disponível (no Linux: ``libfbclient`` com o
engine embedded). O banco de teste é criado em pasta temporária e apagado ao final;
nenhum banco real de cliente é usado aqui.

Para testar contra um banco real em modo leitura, defina:
    MIGRACAO_TEST_FDB=C:\\caminho\\banco.fdb
    MIGRACAO_TEST_FDB_PASSWORD=...
"""

from __future__ import annotations

import os
from pathlib import Path

import pytest

from app.core.config import Settings
from app.firebird.client_library import locate
from app.firebird.driver import ConnectionParams, FdbDriver, FirebirdError
from app.firebird.sql_guard import UnsafeSQLError

CLIENT = locate(None, Settings().firebird_vendor_dir)
pytestmark = pytest.mark.skipif(not CLIENT.ok, reason="fbclient não disponível neste ambiente")


@pytest.fixture(scope="module")
def banco_teste(tmp_path_factory) -> Path:
    import fdb

    path = tmp_path_factory.mktemp("fb") / "teste.fdb"
    con = fdb.create_database(
        f"CREATE DATABASE '{path}' USER 'SYSDBA' PASSWORD 'masterkey' DEFAULT CHARACTER SET WIN1252",
        fb_library_name=str(CLIENT.path),
        charset="WIN1252",
    )
    cur = con.cursor()
    cur.execute("CREATE TABLE CLIENTES (ID INTEGER NOT NULL PRIMARY KEY, NOME VARCHAR(60))")
    cur.execute("CREATE GENERATOR G_TESTE")
    con.commit()
    cur.executemany("INSERT INTO CLIENTES VALUES (?, ?)", [(i, f"Cliente {i} ação") for i in range(1, 2501)])
    con.commit()
    con.close()
    return path


@pytest.fixture
def conexao(banco_teste):
    conn = FdbDriver(CLIENT.path).connect(
        ConnectionParams(database=banco_teste, user="SYSDBA", password="masterkey", charset="WIN1252")
    )
    yield conn
    conn.close()


def test_informacoes_da_conexao(conexao):
    info = conexao.info
    assert info.database_charset == "WIN1252"
    assert info.user_tables == 1
    assert info.no_gc and info.read_only_transaction


def test_leitura_com_acentuacao(conexao):
    cols, rows = conexao.select('SELECT "ID", "NOME" FROM "CLIENTES" WHERE "ID" = ?', [1])
    assert cols == ["ID", "NOME"]
    assert rows == [(1, "Cliente 1 ação")]


def test_leitura_em_lotes(conexao):
    total = sum(len(b) for b in conexao.iter_select('SELECT "ID" FROM "CLIENTES"', batch_size=1000))
    assert total == 2500


def test_transacao_rejeita_escrita_no_proprio_firebird(conexao):
    """Mesmo contornando o sql_guard, o Firebird recusa a escrita (transação read-only)."""
    raw = conexao._con.cursor()
    with pytest.raises(Exception, match="read-only"):
        raw.execute("UPDATE CLIENTES SET NOME = 'x' WHERE ID = 1")
    conexao._con.rollback()
    _, rows = conexao.select('SELECT "NOME" FROM "CLIENTES" WHERE "ID" = 1')
    assert rows == [("Cliente 1 ação",)]


def test_guard_bloqueia_antes_do_firebird(conexao):
    with pytest.raises(UnsafeSQLError):
        conexao.select("DELETE FROM CLIENTES")
    with pytest.raises(UnsafeSQLError):
        conexao.select("SELECT GEN_ID(G_TESTE, 1) FROM RDB$DATABASE")


def test_transacao_encerrada_apos_consulta(conexao):
    conexao.select('SELECT COUNT(*) FROM "CLIENTES"')
    assert not conexao._con.main_transaction.active


def test_arquivo_inexistente(tmp_path):
    with pytest.raises(FirebirdError):
        FdbDriver(CLIENT.path).connect(
            ConnectionParams(database=tmp_path / "nao.fdb", user="SYSDBA", password="x")
        )


@pytest.mark.skipif(not os.environ.get("MIGRACAO_TEST_FDB"), reason="banco real não informado")
def test_banco_real_somente_leitura():
    path = Path(os.environ["MIGRACAO_TEST_FDB"])
    conn = FdbDriver(CLIENT.path).connect(
        ConnectionParams(
            database=path,
            user=os.environ.get("MIGRACAO_TEST_FDB_USER", "SYSDBA"),
            password=os.environ.get("MIGRACAO_TEST_FDB_PASSWORD", "masterkey"),
            charset=os.environ.get("MIGRACAO_TEST_FDB_CHARSET") or None,
        )
    )
    try:
        assert conn.info.user_tables > 0
    finally:
        conn.close()
