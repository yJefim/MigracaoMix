"""Explorador (Fase 3) contra um Firebird de verdade, de ponta a ponta pela API."""

from __future__ import annotations

from urllib.parse import quote

import pytest
from fastapi.testclient import TestClient

import app.firebird.ods as ods
from app.firebird.client_library import ClientLibrary
from app.firebird.service import FirebirdService
from app.main import create_app
from tests.fb_helpers import CLIENT, TOTAL_CLIENTES, create_test_db

pytestmark = pytest.mark.skipif(not CLIENT.ok, reason="fbclient não disponível neste ambiente")


@pytest.fixture(scope="module")
def banco(tmp_path_factory):
    return create_test_db(tmp_path_factory.mktemp("fb") / "explorador.fdb")


@pytest.fixture
def api(settings, banco, monkeypatch):
    # O ambiente de teste usa Firebird 3 (ODS 12); no uso real só ODS ≤ 11 é aceito.
    monkeypatch.setattr(ods, "SUPPORTED_ODS_MAJOR", {10, 11, 12, 13})
    fb = FirebirdService(ClientLibrary(CLIENT.path, CLIENT.arch, CLIENT.python_arch, True, "ok"))
    with TestClient(create_app(settings, firebird=fb)) as c:
        token = c.post("/api/pair", json={"code": c.app.state.pairing.current_code}).json()["token"]
        c.headers["Authorization"] = f"Bearer {token}"
        c.post("/api/sessions")
        r = c.post(
            "/api/connection",
            json={"database": str(banco), "user": "SYSDBA", "password": "masterkey", "charset": "WIN1252"},
        )
        assert r.status_code == 200, r.text
        yield c


def rel(name: str) -> str:
    return f"/api/schema/relations/{quote(name, safe='')}"


def test_exige_conexao(settings):
    with TestClient(create_app(settings)) as c:
        token = c.post("/api/pair", json={"code": c.app.state.pairing.current_code}).json()["token"]
        c.headers["Authorization"] = f"Bearer {token}"
        c.post("/api/sessions")
        assert c.get("/api/schema/relations").status_code == 409


def test_lista_tabelas_e_views(api):
    data = api.get("/api/schema/relations").json()
    by_name = {r["name"]: r for r in data["relations"]}
    assert set(by_name) == {"CLIENTES", "PRODUTOS", "VENDAS", "VENDAS_ITENS", "Tabela Mista", "V_VENDAS"}
    assert by_name["V_VENDAS"]["kind"] == "view"
    assert by_name["CLIENTES"]["description"] == "Cadastro de clientes"
    assert by_name["CLIENTES"]["referenced_by"] == 1
    assert by_name["VENDAS_ITENS"]["foreign_keys"] == 2
    assert by_name["Tabela Mista"]["has_primary_key"] is False
    assert data["foreign_keys"] == 3


def test_colunas_e_tipos(api):
    d = api.get(rel("CLIENTES")).json()
    cols = {c["name"]: c for c in d["columns"]}
    assert [c["name"] for c in d["columns"]] == ["ID", "NOME", "LIMITE", "NASCIMENTO", "OBS", "ATIVO"]
    assert cols["ID"]["type"] == "INTEGER" and cols["ID"]["primary_key"] and not cols["ID"]["nullable"]
    assert cols["NOME"]["type"] == "VARCHAR(60) CHARACTER SET WIN1252"
    assert cols["LIMITE"]["type"] == "NUMERIC(15,2)" and cols["LIMITE"]["category"] == "decimal"
    assert cols["LIMITE"]["description"] == "Limite de credito"
    assert cols["LIMITE"]["scale"] == 2
    assert cols["NASCIMENTO"]["category"] == "data"
    assert cols["OBS"]["category"] == "texto_longo"
    assert cols["ATIVO"]["type"].startswith("CHAR(1)")


def test_chaves_compostas_e_estrangeiras(api):
    d = api.get(rel("VENDAS_ITENS")).json()
    assert d["primary_key"] == ["VENDA_ID", "ITEM"]
    fks = {fk["name"]: fk for fk in d["foreign_keys"]}
    assert fks["FK_ITENS_VENDA"]["ref_table"] == "VENDAS"
    assert fks["FK_ITENS_VENDA"]["on_delete"] == "CASCADE"
    produto = next(fk for fk in d["foreign_keys"] if fk["ref_table"] == "PRODUTOS")
    assert produto["columns"] == ["PRODUTO"] and produto["ref_columns"] == ["CODIGO"]
    cols = {c["name"]: c for c in d["columns"]}
    assert cols["QTD"]["type"] == "DOUBLE PRECISION"
    assert cols["ITEM"]["type"] == "SMALLINT"


def test_referenciado_por_indices_e_unicos(api):
    vendas = api.get(rel("VENDAS")).json()
    assert [fk["table"] for fk in vendas["referenced_by"]] == ["VENDAS_ITENS"]
    assert any(i["name"] == "IX_VENDAS_DATA" and i["columns"] == ["DATA"] for i in vendas["indexes"])
    produtos = api.get(rel("PRODUTOS")).json()
    assert produtos["unique_keys"] == [["DESCRICAO"]]


def test_amostra_com_tipos_e_acentos(api):
    d = api.get(rel("CLIENTES") + "/sample?limit=5").json()
    assert d["columns"] == ["ID", "NOME", "LIMITE", "NASCIMENTO", "OBS", "ATIVO"]
    assert len(d["rows"]) == 5
    first = d["rows"][0]
    assert first[1] == "Cliente 1 ação"
    assert first[2] == "1500.50"
    assert first[3] == "1990-01-01"
    assert first[4].endswith("…")  # texto longo truncado na visualização
    assert d["sql"].startswith('SELECT FIRST 5 "ID"')


def test_amostra_de_tabela_com_nome_entre_aspas(api):
    d = api.get(rel("Tabela Mista") + "/sample").json()
    assert d["columns"] == ["Coluna", 'Outra "Aspas"']
    assert d["rows"] == [[1, "x"]]


def test_amostra_de_view(api):
    d = api.get(rel("V_VENDAS") + "/sample").json()
    assert d["rows"] == [[1, "Cliente 1 ação", "25.80"]]


def test_contagem(api):
    assert api.get(rel("CLIENTES") + "/count").json()["count"] == TOTAL_CLIENTES


@pytest.mark.parametrize("name", ["NAO_EXISTE", "CLIENTES; DROP TABLE CLIENTES", "RDB$RELATIONS"])
def test_tabela_desconhecida_ou_de_sistema(api, name):
    assert api.get(rel(name)).status_code == 404
    assert api.get(rel(name) + "/sample").status_code == 404


def test_limite_da_amostra(api):
    assert api.get(rel("CLIENTES") + "/sample?limit=5000").status_code == 422


def test_relacionamentos(api):
    fks = api.get("/api/schema/relationships").json()["foreign_keys"]
    assert {(f["table"], f["ref_table"]) for f in fks} == {
        ("VENDAS", "CLIENTES"),
        ("VENDAS_ITENS", "VENDAS"),
        ("VENDAS_ITENS", "PRODUTOS"),
    }


def test_selecao_de_tabelas(api):
    r = api.put("/api/schema/selection", json={"tables": ["VENDAS", "CLIENTES", "VENDAS"]})
    assert r.json()["tables"] == ["VENDAS", "CLIENTES"]
    assert api.put("/api/schema/selection", json={"tables": ["X"]}).status_code == 422
    # Desconectar descarta a seleção (não misturar bancos).
    api.delete("/api/connection")
    assert api.get("/api/schema/selection").json()["tables"] == []


def test_atualizar_estrutura(api):
    assert api.get("/api/schema/relations?refresh=true").status_code == 200
