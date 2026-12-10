from __future__ import annotations

import struct

import pytest

from app.firebird import ods
from app.firebird.client_library import dll_arch
from app.firebird.sql_guard import UnsafeSQLError, assert_read_only


def header_bytes(ods_major=11, ods_minor=2, page_size=8192, page_type=1) -> bytes:
    raw = bytearray(64)
    raw[0] = page_type
    struct.pack_into("<HH", raw, 16, page_size, ods_major | 0x8000)
    struct.pack_into("<iii", raw, 28, 100, 150, 2000)
    struct.pack_into("<H", raw, 62, ods_minor)
    return bytes(raw)


# ----------------------------------------------------------------------------- ODS
def test_cabecalho_firebird_25():
    h = ods.parse_header(header_bytes())
    assert (h.ods, h.firebird_version, h.supported) == ("11.2", "Firebird 2.5", True)
    assert h.page_size == 8192
    assert h.transaction_gap == 1900


def test_versao_pelo_major_quando_minor_desconhecido():
    assert ods.parse_header(header_bytes(ods_major=12, ods_minor=1)).firebird_version == "Firebird 3.0"
    assert ods.parse_header(header_bytes(ods_major=13, ods_minor=9)).firebird_version == "Firebird 4.0 ou superior"


def test_cabecalho_firebird_3_nao_suportado():
    h = ods.parse_header(header_bytes(ods_major=12, ods_minor=0))
    assert h.firebird_version == "Firebird 3.0"
    assert not h.supported


@pytest.mark.parametrize("raw", [b"", b"x" * 64, header_bytes(page_type=5), header_bytes(page_size=1234)])
def test_arquivo_invalido(raw):
    with pytest.raises(ods.NotAFirebirdFile):
        ods.parse_header(raw)


# ----------------------------------------------------------------------------- PE
def _pe(machine: int) -> bytes:
    raw = bytearray(0x100)
    raw[0:2] = b"MZ"
    struct.pack_into("<I", raw, 0x3C, 0x80)
    raw[0x80:0x84] = b"PE\0\0"
    struct.pack_into("<H", raw, 0x84, machine)
    return bytes(raw)


@pytest.mark.parametrize(("machine", "arch"), [(0x14C, "x86"), (0x8664, "x64")])
def test_arquitetura_da_dll(tmp_path, machine, arch):
    dll = tmp_path / "fbclient.dll"
    dll.write_bytes(_pe(machine))
    assert dll_arch(dll) == arch


def test_arquivo_que_nao_e_dll(tmp_path):
    f = tmp_path / "x.dll"
    f.write_bytes(b"nada")
    assert dll_arch(f) is None


# ----------------------------------------------------------------------------- SQL guard
@pytest.mark.parametrize(
    "sql",
    [
        'SELECT "ID", "NOME" FROM "CLIENTES"',
        "select first 10 * from clientes where nome = 'DELETE FROM X'",
        "WITH t AS (SELECT 1 AS a FROM RDB$DATABASE) SELECT a FROM t",
        "SELECT CAST(NOME AS VARCHAR(10) CHARACTER SET WIN1252) FROM CLIENTES",
        'SELECT "UPDATE_DATE" FROM "VENDAS"',
        "SELECT GEN_ID(G_TESTE, 0) FROM RDB$DATABASE",
        "SELECT 1 FROM RDB$DATABASE;",
    ],
)
def test_consultas_permitidas(sql):
    assert assert_read_only(sql) == sql


@pytest.mark.parametrize(
    "sql",
    [
        "",
        "INSERT INTO CLIENTES VALUES (1)",
        "UPDATE CLIENTES SET NOME = 'x'",
        "DELETE FROM CLIENTES",
        "DROP TABLE CLIENTES",
        "SELECT 1 FROM RDB$DATABASE; DELETE FROM CLIENTES",
        "EXECUTE BLOCK AS BEGIN END",
        "SELECT GEN_ID(G_TESTE, 1) FROM RDB$DATABASE",
        "SELECT NEXT VALUE FOR G_TESTE FROM RDB$DATABASE",
        "SELECT * FROM CLIENTES WITH LOCK",
        "SELECT RDB$SET_CONTEXT('USER_SESSION', 'a', 'b') FROM RDB$DATABASE",
        "/* comentário */ UPDATE CLIENTES SET ID = 2",
    ],
)
def test_comandos_bloqueados(sql):
    with pytest.raises(UnsafeSQLError):
        assert_read_only(sql)
