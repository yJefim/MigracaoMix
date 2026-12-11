"""Sistema SysPDV: nova importação, conexão só com o arquivo e mapeamento padrão."""

from __future__ import annotations

import pytest
from fastapi.testclient import TestClient

import app.firebird.ods as ods
from app.firebird.client_library import ClientLibrary
from app.firebird.metadata import Column, Relation, Schema
from app.firebird.service import FirebirdService
from app.main import create_app
from app.perfis.modelo import carregar_perfis
from app.sistemas.modelo import carregar_sistemas
from app.sistemas.preset import aplicar_preset
from tests.fb_helpers import CLIENT, create_syspdv_db

MERC = carregar_perfis()["mercadorias"].variaveis
PRESET = carregar_sistemas()["syspdv"].preset("mercadorias")


# ----------------------------------------------------------------------------- catálogo
def test_sistemas_sem_credenciais(client, auth):
    d = client.get("/api/sistemas", headers=auth).json()["sistemas"]
    assert [s["id"] for s in d] == ["syspdv", "gdoor", "easyassist", "outros"]
    assert [s["disponivel"] for s in d] == [True, False, False, True]
    syspdv = d[0]
    assert syspdv["conexao_simplificada"] is True
    assert syspdv["templates_com_mapeamento"] == ["mercadorias"]
    assert "masterkey" not in str(d) and "SYSDBA" not in str(d)


@pytest.mark.parametrize(("sistema", "status"), [("syspdv", 201), ("outros", 201), ("gdoor", 422), ("x", 422)])
def test_nova_importacao_por_sistema(client, auth, sistema, status):
    r = client.post("/api/sessions", json={"sistema": sistema}, headers=auth)
    assert r.status_code == status
    if status == 201:
        assert r.json()["sistema"] == sistema


def test_sem_sistema_e_outros(client, auth):
    assert client.post("/api/sessions", headers=auth).json()["sistema"] == "outros"


def test_preset_tem_os_campos_combinados():
    assert PRESET.tabela_principal == "PRODUTO"
    assert PRESET.nomes_tabelas() == [
        "PRODUTO", "PRODUTOAUX", "ESTOQUE", "SECAO", "GRUPO", "SUBGRUPO",
        "TRIBUTACAO", "IMPOSTOS_FEDERAIS_PRODUTOS", "IMPOSTOS_FEDERAIS",
    ]
    assert PRESET.campos["preco"] == "PRODUTO.PROPRCVDAVAR"
    assert PRESET.campos["cst"] == "TRIBUTACAO.TRBTABBCFE"
    assert PRESET.campos["exportar_balanca"] == PRESET.campos["solicitar_balanca"] == "PRODUTO.PROENVBAL"
    chaves = {v.chave for v in MERC}
    assert set(PRESET.campos) <= chaves


# ----------------------------------------------------------------------------- preset (sem banco)
def _col(n):
    return Column(n, 0, "INTEGER", "inteiro", True, None, False, None)


def test_preset_avisa_quando_nao_consegue_ligar():
    schema = Schema(
        relations={
            "PRODUTO": Relation("PRODUTO", "tabela", None, [_col("PROCOD"), _col("PRODES")], primary_key=("PROCOD",)),
            # TRIBUTACAO sem coluna em comum com PRODUTO
            "TRIBUTACAO": Relation("TRIBUTACAO", "tabela", None, [_col("CODTRIB"), _col("TRBTABBCFE")], primary_key=("CODTRIB",)),
        },
        foreign_keys=[],
    )
    m, rel = aplicar_preset(schema, PRESET, MERC)
    assert [j.tabela for j in m.juncoes] == []
    msgs = " | ".join(r["mensagem"] for r in rel)
    assert "Não foi possível ligar TRIBUTACAO" in msgs
    assert "Tabela PRODUTOAUX não existe" in msgs
    assert m.campos["descricao"].coluna == "PRODES"
    assert "cst" not in m.campos


# ----------------------------------------------------------------------------- com Firebird
requer_fb = pytest.mark.skipif(not CLIENT.ok, reason="fbclient não disponível neste ambiente")


@pytest.fixture(scope="module")
def banco(tmp_path_factory):
    if not CLIENT.ok:
        pytest.skip("fbclient não disponível")
    return create_syspdv_db(tmp_path_factory.mktemp("syspdv") / "SYSPDV_SRV.FDB")


@pytest.fixture
def api(settings, monkeypatch):
    monkeypatch.setattr(ods, "SUPPORTED_ODS_MAJOR", {10, 11, 12, 13})
    fb = FirebirdService(ClientLibrary(CLIENT.path, CLIENT.arch, CLIENT.python_arch, True, "ok"))
    with TestClient(create_app(settings, firebird=fb)) as c:
        token = c.post("/api/pair", json={"code": c.app.state.pairing.current_code}).json()["token"]
        c.headers["Authorization"] = f"Bearer {token}"
        yield c


@requer_fb
def test_conexao_syspdv_so_com_o_arquivo(api, banco):
    api.post("/api/sessions", json={"sistema": "syspdv"})
    r = api.post("/api/connection", json={"database": str(banco)})
    assert r.status_code == 200, r.text
    d = r.json()
    assert d["user"] == "SYSDBA"
    assert d["info"]["connection_charset"] == "WIN1252"  # charset padrão do banco
    assert "masterkey" not in r.text


@requer_fb
def test_banco_com_charset_none_usa_win1252(api, tmp_path):
    banco_none = create_syspdv_db(tmp_path / "NONE.FDB", default_charset="")
    api.post("/api/sessions", json={"sistema": "syspdv"})
    d = api.post("/api/connection", json={"database": str(banco_none)}).json()
    assert d["info"]["database_charset"] == "NONE"
    assert d["info"]["connection_charset"] == "WIN1252"


@requer_fb
def test_outros_exige_senha(api, banco):
    api.post("/api/sessions", json={"sistema": "outros"})
    r = api.post("/api/connection", json={"database": str(banco)})
    assert r.status_code == 422 and r.json()["detail"] == "Informe a senha."


@pytest.fixture
def syspdv(api, banco):
    api.post("/api/sessions", json={"sistema": "syspdv"})
    assert api.post("/api/connection", json={"database": str(banco)}).status_code == 200
    assert api.post("/api/template/library/mercadorias").status_code == 200
    return api


@requer_fb
def test_estado_informa_preset(syspdv):
    d = syspdv.get("/api/mapping").json()
    assert d["sistema"] == "syspdv"
    assert d["preset"]["sistema"] == "SysPDV" and d["preset"]["aplicado"] is False
    assert "CLIENTE" not in d["preset"]["tabelas"]
    assert len(d["preset"]["tabelas"]) == 9


@requer_fb
def test_aplicar_mapeamento_padrao(syspdv):
    d = syspdv.post("/api/mapping/preset").json()
    m = d["mapeamento"]
    assert m["tabela_principal"] == "PRODUTO"
    j = {x["tabela"]: x for x in m["juncoes"]}
    assert j["PRODUTOAUX"]["modo"] == "primeiro"
    assert [(c["coluna_origem"], c["coluna_destino"]) for c in j["PRODUTOAUX"]["condicoes"]] == [("PROCOD", "PROCOD")]
    # Chaves compostas ligam por todas as colunas
    assert [c["coluna_destino"] for c in j["GRUPO"]["condicoes"]] == ["SECCOD", "GRPCOD"]
    assert [c["coluna_destino"] for c in j["SUBGRUPO"]["condicoes"]] == ["SECCOD", "GRPCOD", "SGRCOD"]
    assert j["TRIBUTACAO"]["condicoes"][0]["coluna_destino"] == "TRBID"
    assert j["IMPOSTOS_FEDERAIS"]["condicoes"] == [
        {"tabela_origem": "IMPOSTOS_FEDERAIS_PRODUTOS", "coluna_origem": "IMPFEDCOD", "coluna_destino": "IMPFEDCOD"}
    ]
    assert j["IMPOSTOS_FEDERAIS_PRODUTOS"]["modo"] == j["IMPOSTOS_FEDERAIS"]["modo"] == "primeiro"
    assert len(m["campos"]) == 16
    assert not [p for p in d["problemas"] if p["nivel"] == "erro"]
    assert all(r["nivel"] == "ok" for r in d["relatorio"])
    assert syspdv.get("/api/mapping").json()["preset"]["aplicado"] is True


@requer_fb
def test_validacao_e_previa_do_syspdv(syspdv):
    syspdv.post("/api/mapping/preset")
    v = syspdv.post("/api/mapping/validar").json()
    assert v["contagens"]["linhas"] == 3
    assert v["contagens"]["registros_multiplicados"] == 0  # 2 EANs no produto 0001, mas só o primeiro

    m = syspdv.get("/api/mapping").json()["mapeamento"]
    m["csosn_para_cst"] = {"102": "00"}
    syspdv.put("/api/mapping", json=m)
    d = syspdv.post("/api/mapping/previa").json()
    chaves = [x["chave"] for x in d["variaveis"]]
    linhas = [{k: c["valor"] for k, c in zip(chaves, linha)} for linha in d["linhas"]]
    arroz, sabao, sem_secao = linhas
    assert arroz["codigo"] == "0001" and arroz["descricao"] == "ARROZ TIPO 1 5KG"
    assert arroz["gtin_ean"] == "7891000100103"  # primeiro código de barras
    assert arroz["preco"] == "24,90" and arroz["custo_unitario"] == "18,35"
    assert arroz["cst"] == "00"  # CSOSN 102 convertido
    assert arroz["solicitar_balanca"] == "F" and sabao["solicitar_balanca"] == "T"
    assert sabao["exportar_balanca"] == "T"
    assert arroz["secao"] == "MERCEARIA" and arroz["grupo"] == "GRÃOS" and arroz["subgrupo"] == "ARROZ"
    assert sabao["grupo"] == "SABÕES" and sabao["subgrupo"] == "EM PÓ"  # chave composta certa
    assert arroz["cst_pis_cofins"] == "01" and sabao["cst_pis_cofins"] is None  # só se tiver
    assert arroz["estoque"] == "12,50" and sem_secao["estoque"] is None
    assert sabao["embalagem"] == "UN" and sabao["ncm"] == "03402209"
    assert sem_secao["secao"] == "GERAL" and sem_secao["gtin_ean"] == "78910001"
    assert sabao["gtin_ean"] is None


@requer_fb
def test_filtro_em_tabela_de_primeiro_registro_e_recusado(syspdv):
    syspdv.post("/api/mapping/preset")
    m = syspdv.get("/api/mapping").json()["mapeamento"]
    m["filtros"] = [{"tabela": "PRODUTOAUX", "coluna": "PROCODAUX", "operador": "IS NOT NULL", "valor": None}]
    d = syspdv.put("/api/mapping", json=m).json()
    assert any("não aceitam filtro" in p["mensagem"] for p in d["problemas"])


@requer_fb
def test_preset_preserva_opcoes(syspdv):
    syspdv.put("/api/mapping", json={"envio": {"estoque": False}, "csosn_para_cst": {"102": "00"}})
    m = syspdv.post("/api/mapping/preset").json()["mapeamento"]
    assert m["envio"] == {"estoque": False} and m["csosn_para_cst"] == {"102": "00"}


@requer_fb
def test_outros_nao_tem_preset(api, banco):
    api.post("/api/sessions", json={"sistema": "outros"})
    api.post("/api/connection", json={"database": str(banco), "password": "masterkey"})
    api.post("/api/template/library/mercadorias")
    assert api.get("/api/mapping").json()["preset"] is None
    assert api.post("/api/mapping/preset").status_code == 404


def test_nome_alternativo_e_trbid_fixo():
    """IMPOSTOS_FEDERAIS_PRODUTO (singular) e TRIBUTACAO ligada por TRBID mesmo sem ser a chave primária."""
    def rel(nome, cols, pk):
        return Relation(nome, "tabela", None, [_col(c) for c in cols], primary_key=tuple(pk))

    schema = Schema(
        relations={
            "PRODUTO": rel("PRODUTO", ["PROCOD", "PRODES", "TRBID"], ["PROCOD"]),
            "TRIBUTACAO": rel("TRIBUTACAO", ["TRBCOD", "TRBID", "TRBTABBCFE"], ["TRBCOD"]),
            "IMPOSTOS_FEDERAIS_PRODUTO": rel("IMPOSTOS_FEDERAIS_PRODUTO", ["IMPFEDCOD", "PROCOD"], ["IMPFEDCOD", "PROCOD"]),
            "IMPOSTOS_FEDERAIS": rel("IMPOSTOS_FEDERAIS", ["IMPFEDCOD", "IMPFEDSTSAI"], ["IMPFEDCOD"]),
        },
        foreign_keys=[],
    )
    m, _ = aplicar_preset(schema, PRESET, MERC)
    j = {x.tabela: x for x in m.juncoes}
    assert [(c.coluna_origem, c.coluna_destino) for c in j["TRIBUTACAO"].condicoes] == [("TRBID", "TRBID")]
    assert [(c.tabela_origem, c.coluna_origem) for c in j["IMPOSTOS_FEDERAIS_PRODUTO"].condicoes] == [("PRODUTO", "PROCOD")]
    assert j["IMPOSTOS_FEDERAIS"].condicoes[0].tabela_origem == "IMPOSTOS_FEDERAIS_PRODUTO"
    assert m.campos["cst"].tabela == "TRIBUTACAO"
    assert m.campos["cst_pis_cofins"].tabela == "IMPOSTOS_FEDERAIS"


def test_grupo_sem_chave_primaria_liga_por_grpcod():
    def rel(nome, cols, pk=()):
        return Relation(nome, "tabela", None, [_col(c) for c in cols], primary_key=tuple(pk))

    schema = Schema(
        relations={
            "PRODUTO": rel("PRODUTO", ["PROCOD", "SECCOD", "GRPCOD"], ["PROCOD"]),
            "GRUPO": rel("GRUPO", ["GRPCOD", "GRPDES"]),  # sem chave primária declarada
        },
        foreign_keys=[],
    )
    m, _ = aplicar_preset(schema, PRESET, MERC)
    assert [c.coluna_destino for c in m.juncoes[0].condicoes] == ["GRPCOD"]


@requer_fb
def test_pis_e_cofins_nao_duplicam_o_produto(syspdv):
    """Produto 0001 tem 2 registros em IMPOSTOS_FEDERAIS_PRODUTOS (PIS e COFINS)."""
    syspdv.post("/api/mapping/preset")
    v = syspdv.post("/api/mapping/validar").json()
    assert v["contagens"]["linhas"] == 3 and v["contagens"]["registros_multiplicados"] == 0

    # Com "todos os registros", a validação aponta a tabela culpada e o processamento recusa.
    m = syspdv.get("/api/mapping").json()["mapeamento"]
    for j in m["juncoes"]:
        if j["tabela"].startswith("IMPOSTOS_FEDERAIS"):
            j["modo"] = "todos"
    syspdv.put("/api/mapping", json=m)
    v = syspdv.post("/api/mapping/validar").json()
    assert {"tabela": "IMPOSTOS_FEDERAIS_PRODUTOS", "registros": 1, "maximo": 2} in v["multiplicacao"]
    assert any("IMPOSTOS_FEDERAIS_PRODUTOS traz até 2 registros" in p["mensagem"] for p in v["problemas"])
    syspdv.post("/api/processing", json={"modo": "gerar"})
    job = syspdv.app.state.sessions.current().extras["processamento"]
    job.aguardar(30)
    p = syspdv.get("/api/processing").json()["processamento"]
    assert p["estado"] == "erro" and "IMPOSTOS_FEDERAIS_PRODUTOS traz até 2" in p["erro"]
    assert syspdv.get("/api/processing/arquivo").status_code == 404


@requer_fb
def test_dependente_de_primeiro_tambem_precisa_ser_primeiro(syspdv):
    syspdv.post("/api/mapping/preset")
    m = syspdv.get("/api/mapping").json()["mapeamento"]
    for j in m["juncoes"]:
        if j["tabela"] == "IMPOSTOS_FEDERAIS":
            j["modo"] = "todos"
    d = syspdv.put("/api/mapping", json=m).json()
    assert any("IMPOSTOS_FEDERAIS também precisa usar" in p["mensagem"] for p in d["problemas"])
