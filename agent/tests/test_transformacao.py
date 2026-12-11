"""Regras de Mercadorias definidas pelo usuário, aplicadas valor a valor."""

from __future__ import annotations

from decimal import Decimal

import pytest

from app.perfis.modelo import carregar_perfis
from app.perfis.transformacao import (
    SUGESTAO_CSOSN_CST,
    Contexto,
    Sequencia,
    aplicar,
    encontrar_csosn,
)

P = carregar_perfis()["mercadorias"]


def ap(chave, valor, ctx=None):
    return aplicar(P.variavel(chave), valor, ctx or Contexto())


def test_obrigatorias():
    assert [v.chave for v in P.variaveis if v.obrigatorio] == [
        "codigo", "descricao", "embalagem", "ncm", "preco", "cst",
        "solicitar_balanca", "exportar_balanca", "secao",
    ]
    inicio_opcionais = [v.coluna for v in P.variaveis].index("R")
    assert not any(v.obrigatorio for v in P.variaveis[inicio_opcionais:])


# ----------------------------------------------------------------------------- código
def test_codigo_vazio_gera_sequencia_a_partir_de_1():
    ctx = Contexto()
    assert [ap("codigo", None, ctx).valor for _ in range(3)] == ["1", "2", "3"]


def test_sequencia_pula_codigos_existentes():
    ctx = Contexto(sequencias={"codigo": Sequencia(usados=["1", "2", 4])})
    assert [ap("codigo", "", ctx).valor for _ in range(3)] == ["3", "5", "6"]


def test_codigo_existente_e_mantido():
    r = ap("codigo", "  00123 ")
    assert (r.valor, r.ajustes, r.problemas) == ("00123", [], [])


# ----------------------------------------------------------------------------- padrões
@pytest.mark.parametrize(
    ("chave", "padrao"),
    [("embalagem", "UN"), ("secao", "GERAL"), ("solicitar_balanca", "F"), ("exportar_balanca", "F")],
)
def test_vazio_recebe_padrao(chave, padrao):
    r = ap(chave, None)
    assert r.valor == padrao and not r.problemas and r.ajustes


def test_embalagem_da_origem_e_mantida():
    assert ap("embalagem", "KG").valor == "KG"


# ----------------------------------------------------------------------------- balança
@pytest.mark.parametrize(
    ("origem", "esperado"),
    [("S", "T"), ("N", "F"), ("Sim", "T"), ("Não", "F"), (1, "T"), (0, "F"), (True, "T"), (False, "F"), ("T", "T")],
)
def test_balanca_vira_t_ou_f(origem, esperado):
    r = ap("solicitar_balanca", origem)
    assert r.valor == esperado and not r.problemas


def test_balanca_com_valor_desconhecido_acusa_erro():
    assert ap("exportar_balanca", "talvez").problemas[0].nivel == "erro"


# ----------------------------------------------------------------------------- NCM
@pytest.mark.parametrize(
    ("origem", "esperado"),
    [("10063021", "10063021"), ("1063021", "01063021"), (2071400, "02071400"), (Decimal("4011000"), "04011000")],
)
def test_ncm_completa_zeros_a_esquerda(origem, esperado):
    r = ap("ncm", origem)
    assert r.valor == esperado and not r.problemas


def test_ncm_vazio_e_erro():
    assert [p.nivel for p in ap("ncm", "").problemas] == ["erro"]


def test_ncm_com_mais_de_8_digitos_e_erro():
    assert ap("ncm", "100630211").problemas[0].nivel == "erro"


# ----------------------------------------------------------------------------- preço/custo
@pytest.mark.parametrize(
    ("origem", "esperado"),
    [(12, "12.00"), ("12.9", "12.90"), (Decimal("7.5"), "7.50"), (3.456, "3.46"), ("10,5", "10.50"), (0.005, "0.01")],
)
def test_preco_sempre_com_duas_casas(origem, esperado):
    r = ap("preco", origem)
    assert str(r.valor) == esperado and not r.problemas


def test_preco_vazio_e_erro_custo_vazio_nao():
    assert ap("preco", None).problemas[0].nivel == "erro"
    assert ap("custo_unitario", None).problemas == []
    assert str(ap("custo_unitario", 4).valor) == "4.00"


# ----------------------------------------------------------------------------- CST/CSOSN
def test_cst_normal_e_mantido_com_dois_digitos():
    assert ap("cst", "60").valor == "60"
    assert ap("cst", 0).valor == "00"


def test_csosn_sem_conversao_e_erro():
    r = ap("cst", "102")
    assert r.problemas[0].mensagem == "cst: CSOSN 102 sem conversão para CST definida."


def test_csosn_convertido_pela_escolha_do_usuario():
    ctx = Contexto(csosn_para_cst={"102": "00", "500": "60", "900": "90"})
    assert [ap("cst", c, ctx).valor for c in ("102", "500", 900)] == ["00", "60", "90"]
    assert ap("cst", "102", ctx).ajustes == ["CSOSN 102 convertido para CST 00"]


def test_encontrar_csosn_nos_dados():
    valores = ["102", "102", "500", "00", "60", None, 900, "900", "102"]
    assert encontrar_csosn(valores) == {"102": 3, "500": 1, "900": 2}
    assert set(SUGESTAO_CSOSN_CST) == {"101", "102", "103", "201", "202", "203", "300", "400", "500", "900"}


# ----------------------------------------------------------------------------- estoque
def test_estoque_enviado_por_padrao_com_duas_casas():
    assert str(ap("estoque", Decimal("10.5")).valor) == "10.50"
    assert str(ap("estoque", Decimal("3.456")).valor) == "3.46"
    assert str(ap("estoque", "2.345").valor) == "2.35"  # arredondamento comercial


def test_estoque_nao_enviado_quando_desmarcado():
    r = ap("estoque", Decimal("10.5"), Contexto(envio={"estoque": False}))
    assert r.valor is None and not r.problemas


# ----------------------------------------------------------------------------- opcionais
@pytest.mark.parametrize("chave", ["gtin_ean", "cest", "referencia", "grupo", "subgrupo", "marca", "anvisa", "tipo_linha"])
def test_opcionais_podem_ficar_vazios(chave):
    r = ap(chave, None)
    assert r.valor in (None, "") and not r.problemas


@pytest.mark.parametrize(
    ("origem", "esperado"),
    [
        ("7891000100103", "7891000100103"),  # 13 dígitos: mantém
        ("17891000100100", "17891000100100"),  # 14 dígitos: mantém
        ("78910001", "78910001"),  # 8 dígitos: mantém
        ("789-1000.100103", "7891000100103"),  # símbolos removidos
        (" 7891 0001 ", "78910001"),  # espaços removidos
        ("SEM GTIN", None),  # nada sobra: vazio
        ("12345", "00012345"),  # 5 dígitos → 8
        ("A1234567B", "01234567"),  # letras removidas, 7 dígitos → 8
        ("123456789", "0000123456789"),  # 9 dígitos → 13
        ("789100010010", "0789100010010"),  # 12 dígitos (UPC) → 13
        (7891000100103, "7891000100103"),  # número
    ],
)
def test_ean_so_numeros_e_completa_padrao(origem, esperado):
    r = ap("gtin_ean", origem)
    assert r.valor == esperado and not r.problemas


def test_ean_ajustes_explicados():
    assert ap("gtin_ean", "789-1000.100103").ajustes == ["gtin/ean '789-1000.100103': caracteres removidos → 7891000100103"]
    assert ap("gtin_ean", "12345").ajustes == ["gtin/ean 12345 completado com zeros para 00012345"]


def test_ean_com_mais_de_14_digitos_e_erro():
    r = ap("gtin_ean", "789100010010312")
    assert r.valor == "789100010010312" and r.problemas[0].nivel == "erro"
