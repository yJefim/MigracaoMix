"""Fase 5: mapeamento de ponta a ponta contra um Firebird real (banco estilo PDV)."""

from __future__ import annotations

import pytest
from fastapi.testclient import TestClient

import app.firebird.ods as ods
from app.firebird.client_library import ClientLibrary
from app.firebird.service import FirebirdService
from app.main import create_app
from tests.fb_helpers import CLIENT, create_pdv_db

pytestmark = pytest.mark.skipif(not CLIENT.ok, reason="fbclient não disponível neste ambiente")


@pytest.fixture(scope="module")
def banco(tmp_path_factory):
    return create_pdv_db(tmp_path_factory.mktemp("pdv") / "PDV.FDB")


def _conectar(c, banco):
    c.post("/api/sessions")
    r = c.post(
        "/api/connection",
        json={"database": str(banco), "user": "SYSDBA", "password": "masterkey", "charset": "WIN1252"},
    )
    assert r.status_code == 200, r.text


@pytest.fixture
def api(settings, banco, monkeypatch):
    monkeypatch.setattr(ods, "SUPPORTED_ODS_MAJOR", {10, 11, 12, 13})
    fb = FirebirdService(ClientLibrary(CLIENT.path, CLIENT.arch, CLIENT.python_arch, True, "ok"))
    with TestClient(create_app(settings, firebird=fb)) as c:
        token = c.post("/api/pair", json={"code": c.app.state.pairing.current_code}).json()["token"]
        c.headers["Authorization"] = f"Bearer {token}"
        _conectar(c, banco)
        assert c.post("/api/template/library/mercadorias").status_code == 200
        yield c


def campo(tabela, coluna):
    return {"tipo": "campo", "tabela": tabela, "coluna": coluna}


JUNCAO_SECAO = {
    "tabela": "SECAO",
    "condicoes": [{"tabela_origem": "PRODUTO", "coluna_origem": "SEC_COD", "coluna_destino": "SEC_COD"}],
}

CAMPOS = {
    "codigo": campo("PRODUTO", "PRO_COD"),
    "descricao": campo("PRODUTO", "PRO_DESCRICAO"),
    "gtin_ean": campo("PRODUTO", "PRO_CODBARRA"),
    "embalagem": campo("PRODUTO", "PRO_UNIDADE"),
    "ncm": campo("PRODUTO", "PRO_NCM"),
    "preco": campo("PRODUTO", "PRO_PRVENDA"),
    "custo_unitario": campo("PRODUTO", "PRO_PRCUSTO"),
    "cst": campo("PRODUTO", "PRO_CSOSN"),
    "solicitar_balanca": campo("PRODUTO", "PRO_BALANCA"),
    "secao": campo("SECAO", "SEC_DESCRICAO"),
}


def mapear(api, **extra):
    body = {"tabela_principal": "PRODUTO", "juncoes": [JUNCAO_SECAO], "campos": CAMPOS, **extra}
    r = api.put("/api/mapping", json=body)
    assert r.status_code == 200, r.text
    return r.json()


def previa(api, limite=20):
    r = api.post(f"/api/mapping/previa?limite={limite}")
    assert r.status_code == 200, r.text
    d = r.json()
    chaves = [v["chave"] for v in d["variaveis"]]
    return d, [{k: cel for k, cel in zip(chaves, linha)} for linha in d["linhas"]]


# ----------------------------------------------------------------------------- pré-requisitos
def test_exige_banco_e_template(settings):
    with TestClient(create_app(settings)) as c:
        token = c.post("/api/pair", json={"code": c.app.state.pairing.current_code}).json()["token"]
        c.headers["Authorization"] = f"Bearer {token}"
        c.post("/api/sessions")
        r = c.put("/api/mapping", json={})
        assert r.status_code == 409
        assert "conecte um banco e escolha o template" in r.json()["detail"]


# ----------------------------------------------------------------------------- sugestões
def test_sugestoes_de_relacionamento_e_campos(api):
    api.put("/api/mapping", json={"tabela_principal": "PRODUTO"})
    s = api.post("/api/mapping/sugestoes").json()
    juncoes = {(j["tabela"], j["motivo"]) for j in s["juncoes"]}
    assert ("SECAO", "mesmo nome de coluna (confirme)") in juncoes
    assert ("ESTOQUE", "chave estrangeira declarada") in juncoes

    api.put("/api/mapping", json={"tabela_principal": "PRODUTO", "juncoes": [JUNCAO_SECAO]})
    campos = {x["variavel"]: (x["tabela"], x["coluna"]) for x in api.post("/api/mapping/sugestoes").json()["campos"]}
    esperado = {k: (v["tabela"], v["coluna"]) for k, v in CAMPOS.items()}
    for chave, origem in esperado.items():
        assert campos.get(chave) == origem, chave
    # A mesma informação de balança serve para solicitar e exportar.
    assert campos["exportar_balanca"] == ("PRODUTO", "PRO_BALANCA")


# ----------------------------------------------------------------------------- validação
def test_validacao_sem_duplicacao(api):
    mapear(api)
    d = api.post("/api/mapping/validar").json()
    assert [p for p in d["problemas"] if p["nivel"] == "erro"] == []
    assert d["contagens"]["linhas"] == 5
    assert d["contagens"]["registros_principal"] == 5
    assert d["contagens"]["registros_multiplicados"] == 0


def test_estoque_por_loja_multiplica_e_condicao_fixa_resolve(api):
    estoque = {
        "tabela": "ESTOQUE",
        "condicoes": [{"tabela_origem": "PRODUTO", "coluna_origem": "PRO_COD", "coluna_destino": "PRO_COD"}],
    }
    campos = {**CAMPOS, "estoque": campo("ESTOQUE", "QTD")}
    mapear(api, juncoes=[JUNCAO_SECAO, estoque], campos=campos)
    d = api.post("/api/mapping/validar").json()
    assert d["contagens"]["linhas"] == 7
    assert d["contagens"]["registros_multiplicados"] == 2
    assert d["multiplicacao"] == [{"tabela": "ESTOQUE", "registros": 2, "maximo": 2}]
    assert any("ESTOQUE traz até 2 registros para o mesmo produto (2 afetados)" in p["mensagem"] for p in d["problemas"])

    estoque["condicoes_fixas"] = [{"coluna": "LOJA", "valor": "1"}]
    mapear(api, juncoes=[JUNCAO_SECAO, estoque], campos=campos)
    d = api.post("/api/mapping/validar").json()
    assert d["contagens"]["linhas"] == 5 and d["contagens"]["registros_multiplicados"] == 0


def test_filtro_somente_ativos(api):
    mapear(api, filtros=[{"tabela": "PRODUTO", "coluna": "PRO_ATIVO", "operador": "=", "valor": "S"}])
    assert api.post("/api/mapping/validar").json()["contagens"]["linhas"] == 4


def test_valor_de_filtro_e_parametro_nao_sql(api):
    mapear(api, filtros=[{"tabela": "PRODUTO", "coluna": "PRO_DESCRICAO", "valor": "x' OR '1'='1"}])
    assert api.post("/api/mapping/validar").json()["contagens"]["linhas"] == 0


def test_valor_de_filtro_maior_que_o_campo(api):
    mapear(api, filtros=[{"tabela": "PRODUTO", "coluna": "PRO_ATIVO", "valor": "SIM"}])
    r = api.post("/api/mapping/validar")
    assert r.status_code == 400
    assert "maior do que o campo" in r.json()["detail"]


def test_obrigatoria_sem_campo(api):
    campos = {k: v for k, v in CAMPOS.items() if k not in ("descricao", "ncm")}
    d = mapear(api, campos=campos)
    erros = {p["variavel"] for p in d["problemas"] if p["nivel"] == "erro"}
    assert {"descricao", "ncm"} <= erros
    # Com padrão definido (embalagem UN, seção GERAL, código numerado), não é erro.
    assert not ({"embalagem", "secao", "codigo"} & erros)
    assert api.post("/api/mapping/previa").status_code == 422


@pytest.mark.parametrize(
    ("body", "trecho"),
    [
        ({"tabela_principal": "NAO_EXISTE"}, "Tabela principal não encontrada"),
        ({"tabela_principal": "PRODUTO", "campos": {"descricao": campo("PRODUTO", "SENHA")}}, "coluna não encontrada"),
        ({"tabela_principal": "PRODUTO", "campos": {"secao": campo("SECAO", "SEC_DESCRICAO")}}, "não está na consulta"),
    ],
)
def test_erros_estruturais(api, body, trecho):
    d = api.put("/api/mapping", json=body).json()
    assert any(trecho in p["mensagem"] for p in d["problemas"])


# ----------------------------------------------------------------------------- prévia
def test_previa_aplica_as_regras_de_mercadorias(api):
    mapear(api, csosn_para_cst={"102": "00", "500": "60", "900": "90"})
    d, linhas = previa(api)
    assert len(linhas) == 5
    arroz, banana, acucar = linhas[0], linhas[1], linhas[2]
    assert arroz["preco"]["valor"] == "12,90"
    assert arroz["cst"]["valor"] == "00" and arroz["cst"]["ajustes"] == ["CSOSN 102 convertido para CST 00"]
    assert arroz["solicitar_balanca"]["valor"] == "F" and banana["solicitar_balanca"]["valor"] == "T"
    assert arroz["exportar_balanca"]["valor"] == "F"  # sem campo na origem → F
    assert arroz["secao"]["valor"] == "MERCEARIA" and banana["secao"]["valor"] == "HORTIFRUTI"
    assert banana["ncm"]["valor"] == "08039000"
    assert banana["preco"]["valor"] == "5,00"
    assert acucar["descricao"]["valor"] == "AÇÚCAR 1KG"
    assert acucar["embalagem"]["valor"] == "UN"  # vazio → UN
    assert acucar["secao"]["valor"] == "GERAL"  # sem seção → GERAL
    assert acucar["preco"]["valor"] == "3,46"
    assert acucar["cst"]["valor"] == "60"
    assert linhas[4]["cst"]["valor"] == "60"  # CST normal mantido
    assert d["resumo"]["ncm"]["ajustes"] == 2
    assert all(not c["erros"] for linha in linhas for c in linha.values())


def test_csosn_sem_conversao_aparece_como_erro(api):
    mapear(api)
    _, linhas = previa(api)
    assert linhas[0]["cst"]["erros"] == ["cst: CSOSN 102 sem conversão para CST definida."]


def test_csosn_encontrados(api):
    mapear(api)
    d = api.get("/api/mapping/csosn").json()
    assert d["mapeado"] and d["campo"] == "PRODUTO.PRO_CSOSN"
    assert d["encontrados"] == [
        {"csosn": "102", "quantidade": 2},
        {"csosn": "500", "quantidade": 1},
        {"csosn": "900", "quantidade": 1},
    ]
    assert d["sugestao"]["500"] == "60"


def test_estoque_opcional(api):
    estoque = {
        "tabela": "ESTOQUE",
        "condicoes": [{"tabela_origem": "PRODUTO", "coluna_origem": "PRO_COD", "coluna_destino": "PRO_COD"}],
        "condicoes_fixas": [{"coluna": "LOJA", "valor": "1"}],
    }
    campos = {**CAMPOS, "estoque": campo("ESTOQUE", "QTD")}
    mapear(api, juncoes=[JUNCAO_SECAO, estoque], campos=campos)
    _, linhas = previa(api)
    assert linhas[0]["estoque"]["valor"] == "10,50"
    mapear(api, juncoes=[JUNCAO_SECAO, estoque], campos=campos, envio={"estoque": False})
    _, linhas = previa(api)
    assert linhas[0]["estoque"]["valor"] is None


def test_codigo_sem_campo_e_numerado(api):
    campos = {k: v for k, v in CAMPOS.items() if k != "codigo"}
    mapear(api, campos=campos)
    _, linhas = previa(api)
    assert [l["codigo"]["valor"] for l in linhas] == ["1", "2", "3", "4", "5"]


def test_valor_fixo(api):
    mapear(api, campos={**CAMPOS, "marca": {"tipo": "fixo", "valor": "NENHUMA"}})
    _, linhas = previa(api)
    assert {l["marca"]["valor"] for l in linhas} == {"NENHUMA"}


def test_valores_distintos(api):
    mapear(api)
    d = api.get("/api/mapping/valores", params={"tabela": "PRODUTO", "coluna": "PRO_CSOSN"}).json()
    assert d["valores"][0] == {"valor": "102", "quantidade": 2}
    assert api.get("/api/mapping/valores", params={"tabela": "PRODUTO", "coluna": "X"}).status_code == 422


# ----------------------------------------------------------------------------- salvos
def test_salvar_carregar_e_excluir(api, banco):
    mapear(api, csosn_para_cst={"102": "00"})
    salvo = api.post("/api/mapping/salvos", json={"nome": "SysPDV — Mercadorias"}).json()
    assert salvo["id"] == "syspdv-mercadorias" and salvo["template"] == "mercadorias"
    assert [s["id"] for s in api.get("/api/mapping/salvos").json()["salvos"]] == ["syspdv-mercadorias"]

    # Nova importação, mesmo banco: o mapeamento salvo é reaproveitado.
    _conectar(api, banco)
    api.post("/api/template/library/mercadorias")
    assert api.get("/api/mapping").json()["mapeamento"]["tabela_principal"] is None
    d = api.post("/api/mapping/salvos/syspdv-mercadorias/carregar").json()
    assert d["mapeamento"]["tabela_principal"] == "PRODUTO"
    assert d["mapeamento"]["csosn_para_cst"] == {"102": "00"}

    arquivo = api.app.state.settings.data_dir / "mapeamentos" / "syspdv-mercadorias.json"
    conteudo = arquivo.read_text(encoding="utf-8")
    assert "masterkey" not in conteudo and "PDV.FDB" not in conteudo and "ARROZ" not in conteudo

    assert api.delete("/api/mapping/salvos/syspdv-mercadorias").json() == {"excluido": True}
    assert api.post("/api/mapping/salvos/syspdv-mercadorias/carregar").status_code == 404


@pytest.mark.parametrize("ident", ["../../segredo", "..", "A B"])
def test_identificador_de_salvo_invalido(api, ident):
    assert api.delete(f"/api/mapping/salvos/{ident}").status_code in (404, 405)


def test_desconectar_descarta_mapeamento(api):
    mapear(api)
    api.delete("/api/connection")
    api.post(
        "/api/connection",
        json={"database": str(api.app.state.sessions.current().temp_dir), "user": "x", "password": "y"},
    )
    assert api.get("/api/mapping").json()["mapeamento"]["tabela_principal"] is None


def test_previa_mostra_todas_as_colunas_na_ordem_do_template(api):
    mapear(api)
    d, linhas = previa(api)
    colunas = [v["coluna"] for v in d["variaveis"]]
    assert len(colunas) == 48 and colunas[0] == "B" and colunas[-1] == "AW"
    assert colunas.index("Z") < colunas.index("AA") < colunas.index("AW")
    marca = next(v for v in d["variaveis"] if v["chave"] == "marca")
    assert marca["preenchida"] is False
    assert {l["marca"]["valor"] for l in linhas} == {None}  # coluna presente, em branco
    assert next(v for v in d["variaveis"] if v["chave"] == "preco")["preenchida"] is True
