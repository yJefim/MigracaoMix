"""Fase 6: verificar dados e gerar a planilha (banco estilo SysPDV + template real)."""

from __future__ import annotations

import io
import re
from datetime import datetime

import openpyxl
import pytest
from fastapi.testclient import TestClient

import app.firebird.ods as ods
from app.extraction.processamento import nome_arquivo
from app.firebird.client_library import ClientLibrary
from app.firebird.service import FirebirdService
from app.main import create_app
from tests.fb_helpers import CLIENT, create_syspdv_db


def _tpl(library_id=None, file_name="x.xlsx"):
    from types import SimpleNamespace

    return SimpleNamespace(library_id=library_id, stored=SimpleNamespace(file_name=file_name))


@pytest.mark.parametrize(
    ("modelo", "esperado"),
    [
        ("mercadorias", "TEMPLATE MERCADORIAS.XLSX"),
        ("clientes", "TEMPLATE CLIENTES.XLSX"),
        ("contas_a_pagar", "TEMPLATE CONTAS A PAGAR.XLSX"),
        ("contas_a_receber", "TEMPLATE CONTAS A RECEBER.XLSX"),
    ],
)
def test_nome_do_arquivo_da_biblioteca(modelo, esperado):
    assert nome_arquivo(_tpl(modelo)) == esperado


def test_nome_do_arquivo_de_template_enviado():
    assert nome_arquivo(_tpl(file_name="Produtos Loja.xlsx")) == "TEMPLATE PRODUTOS LOJA.XLSX"
    assert nome_arquivo(_tpl(file_name="template mercadorias.xlsx")) == "TEMPLATE MERCADORIAS.XLSX"


pytestmark_fb = pytest.mark.skipif(not CLIENT.ok, reason="fbclient não disponível neste ambiente")


@pytest.fixture(scope="module")
def banco(tmp_path_factory):
    if not CLIENT.ok:
        pytest.skip("fbclient não disponível")
    return create_syspdv_db(tmp_path_factory.mktemp("proc") / "SYSPDV_SRV.FDB")


@pytest.fixture
def api(settings, banco, monkeypatch):
    monkeypatch.setattr(ods, "SUPPORTED_ODS_MAJOR", {10, 11, 12, 13})
    fb = FirebirdService(ClientLibrary(CLIENT.path, CLIENT.arch, CLIENT.python_arch, True, "ok"))
    with TestClient(create_app(settings, firebird=fb)) as c:
        token = c.post("/api/pair", json={"code": c.app.state.pairing.current_code}).json()["token"]
        c.headers["Authorization"] = f"Bearer {token}"
        c.post("/api/sessions", json={"sistema": "syspdv"})
        assert c.post("/api/connection", json={"database": str(banco)}).status_code == 200
        assert c.post("/api/template/library/mercadorias").status_code == 200
        assert c.post("/api/mapping/preset").status_code == 200
        yield c


def rodar(api, **body) -> dict:
    r = api.post("/api/processing", json=body)
    assert r.status_code == 202, r.text
    api.app.state.sessions.current().extras["processamento"].aguardar(30)
    return api.get("/api/processing").json()["processamento"]


def com_csosn(api):
    m = api.get("/api/mapping").json()["mapeamento"]
    m["csosn_para_cst"] = {"102": "00"}
    api.put("/api/mapping", json=m)


@pytestmark_fb
def test_verificar_dados_sem_gravar(api):
    p = rodar(api, modo="analisar")
    assert p["estado"] == "concluido" and p["resultado"] is None
    r = p["resumo"]
    assert r["linhas"] == 3
    assert r["linhas_com_erro"] == 2  # CSOSN 102 sem conversão + produto sem tributação
    assert r["colunas_template"] == 48
    cst = next(v for v in r["por_variavel"] if v["chave"] == "cst")
    assert cst["erros"] == 2
    assert {e["registro"] for e in cst["exemplos"]} == {"0001 — ARROZ TIPO 1 5KG", "0003 — PRODUTO SEM SEÇÃO"}
    assert not list((api.app.state.sessions.current().temp_dir / "saida").glob("*.xlsx")) if (
        api.app.state.sessions.current().temp_dir / "saida"
    ).exists() else True


@pytestmark_fb
def test_gerar_planilha(api):
    com_csosn(api)
    p = rodar(api, modo="gerar")
    assert p["estado"] == "concluido", p["erro"]
    res = p["resultado"]
    assert res["arquivo"] == "TEMPLATE MERCADORIAS.XLSX"
    assert res["linhas_gravadas"] == 3 and res["linhas_puladas"] == 0
    assert (res["primeira_linha"], res["ultima_linha"]) == (3, 5)
    assert res["conferencia_ok"] and res["original_intacto"]
    assert api.get("/api/sessions/current").json()["session"]["stage"] == "resultado"

    r = api.get("/api/processing/arquivo")
    assert r.status_code == 200
    assert "TEMPLATE%20MERCADORIAS.XLSX" in r.headers["content-disposition"]
    ws = openpyxl.load_workbook(io.BytesIO(r.content))["Mercadorias"]
    assert ws["A1"].value == "COLUNA"
    assert [ws[f"B{n}"].value for n in (3, 4, 5)] == ["0001", "0002", "0003"]
    assert ws["C3"].value == "ARROZ TIPO 1 5KG"
    assert ws["D3"].value == "7891000100103" and ws["D4"].value is None
    assert ws["H3"].value == pytest.approx(24.9) and ws["H3"].number_format == "0.00"
    assert ws["I3"].value == "00" and ws["J4"].value == "T"
    assert ws["M3"].value == pytest.approx(12.5) and ws["M5"].value is None
    assert ws["O5"].value == "GERAL" and ws["X3"].value == "01" and ws["X4"].value is None
    assert ws["R3"].value is None and ws["AW3"].value in (None, "")  # sem origem: nada gravado
    assert ws.max_row >= 5 and ws["B6"].value is None


@pytestmark_fb
def test_pular_linhas_com_erro(api):
    com_csosn(api)
    p = rodar(api, modo="gerar", pular_linhas_com_erro=True)
    assert p["resultado"]["linhas_gravadas"] == 2 and p["resultado"]["linhas_puladas"] == 1


@pytestmark_fb
def test_estoque_desligado_nao_e_gravado(api):
    m = api.get("/api/mapping").json()["mapeamento"]
    m["envio"] = {"estoque": False}
    api.put("/api/mapping", json=m)
    rodar(api, modo="gerar")
    ws = openpyxl.load_workbook(io.BytesIO(api.get("/api/processing/arquivo").content))["Mercadorias"]
    assert ws["M3"].value is None and ws["M4"].value is None


@pytestmark_fb
def test_valores_repetidos_em_campo_unico(api):
    m = api.get("/api/mapping").json()["mapeamento"]
    m["campos"]["cod_adicional"] = {"tipo": "fixo", "valor": "X1;X2"}
    api.put("/api/mapping", json=m)
    r = rodar(api, modo="analisar")["resumo"]
    assert r["duplicados"] == [{"chave": "cod_adicional", "cabecalho": "Cód. Adicional", "valores_repetidos": 2, "linhas": 6}]
    ar = next(v for v in r["por_variavel"] if v["chave"] == "cod_adicional")
    assert "se repete nas linhas 3, 4, 5" in ar["exemplos"][0]["mensagem"]


@pytestmark_fb
def test_mapeamento_com_pendencia_vira_erro(api):
    api.put("/api/mapping", json={"tabela_principal": "NAO_EXISTE"})
    p = rodar(api, modo="gerar")
    assert p["estado"] == "erro" and "Mapeamento com pendências" in p["erro"]
    assert api.get("/api/processing/arquivo").status_code == 404


@pytestmark_fb
def test_nova_geracao_remove_arquivo_anterior_e_nova_importacao_limpa(api):
    com_csosn(api)
    rodar(api, modo="gerar")
    job = api.app.state.sessions.current().extras["processamento"]
    primeiro = job.arquivo
    assert primeiro.is_file()
    rodar(api, modo="analisar")
    assert not primeiro.exists()
    pasta = api.app.state.sessions.current().temp_dir
    api.post("/api/sessions", json={"sistema": "syspdv"})
    assert not pasta.exists()
    assert api.get("/api/processing").json()["processamento"] is None


@pytestmark_fb
def test_exige_banco_e_template(settings):
    with TestClient(create_app(settings)) as c:
        token = c.post("/api/pair", json={"code": c.app.state.pairing.current_code}).json()["token"]
        c.headers["Authorization"] = f"Bearer {token}"
        c.post("/api/sessions")
        assert c.post("/api/processing", json={"modo": "gerar"}).status_code == 409
