"""Gravação na cópia do template de Mercadorias (template real)."""

from __future__ import annotations

import shutil
from decimal import Decimal

import openpyxl
import pytest

from app.excel.storage import sha256_file
from app.excel.writer import GeracaoError, conferir, gravar
from app.perfis.modelo import carregar_perfis
from tests.test_template import MERC

P = carregar_perfis()["mercadorias"]


@pytest.fixture
def copia(tmp_path):
    destino = tmp_path / "template_trabalho.xlsx"
    shutil.copyfile(MERC, destino)
    return destino


LINHAS = [
    {"codigo": "0001", "descricao": "ARROZ 5KG", "gtin_ean": "0789100010010", "embalagem": "UN", "ncm": "01063021",
     "preco": Decimal("24.90"), "cst": "00", "solicitar_balanca": "F", "exportar_balanca": "F",
     "custo_unitario": Decimal("18.35"), "estoque": Decimal("12.50"), "secao": "MERCEARIA", "dias_validade": "30",
     "marca": None, "tipo_linha": ""},
    {"codigo": "0002", "descricao": "SABÃO EM PÓ", "embalagem": "UN", "ncm": "03402209", "preco": Decimal("9.50"),
     "cst": "60", "solicitar_balanca": "T", "exportar_balanca": "T", "secao": "GERAL"},
]


def test_grava_a_partir_da_linha_3_sem_tocar_no_cabecalho(copia, tmp_path):
    antes = sha256_file(MERC)
    saida = tmp_path / "saida" / "Migracao.xlsx"
    g = gravar(copia, saida, "Mercadorias", 3, P.variaveis, LINHAS)
    assert (g.linhas, g.primeira_linha, g.ultima_linha) == (2, 3, 4)
    assert sha256_file(MERC) == antes  # original intacto

    ws = openpyxl.load_workbook(saida)["Mercadorias"]
    assert ws["A1"].value == "COLUNA" and ws["B1"].value == "codigo"
    assert ws["A3"].value.startswith("Inseriar apartir")  # instrução do template mantida
    assert [ws[f"{c}3"].value for c in "BCDEF"] == ["0001", "ARROZ 5KG", "0789100010010", "UN", "01063021"]
    assert ws["C4"].value == "SABÃO EM PÓ"


def test_tipos_e_formatos(copia, tmp_path):
    saida = tmp_path / "s.xlsx"
    gravar(copia, saida, "Mercadorias", 3, P.variaveis, LINHAS)
    ws = openpyxl.load_workbook(saida)["Mercadorias"]
    # códigos como texto
    assert ws["D3"].number_format == "@" and isinstance(ws["D3"].value, str)
    # preço, custo e estoque como número com 2 casas
    assert ws["H3"].value == pytest.approx(24.90) and ws["H3"].number_format == "0.00"
    assert ws["L3"].value == pytest.approx(18.35) and ws["M3"].value == pytest.approx(12.5)
    assert ws["M3"].number_format == "0.00"
    assert ws["W3"].value == 30 and isinstance(ws["W3"].value, int)  # dias de validade inteiro


def test_vazio_nao_e_gravado(copia, tmp_path):
    saida = tmp_path / "s.xlsx"
    gravar(copia, saida, "Mercadorias", 3, P.variaveis, LINHAS)
    ws = openpyxl.load_workbook(saida)["Mercadorias"]
    assert ws["R3"].value is None  # marca None
    assert ws["D4"].value is None  # sem EAN
    assert ws["AW3"].value in (None, "")  # tipo da linha "": nada gravado (template tinha célula vazia)
    assert ws["M4"].value is None


def test_validacao_de_lista_e_estendida(copia, tmp_path):
    muitas = [{"descricao": f"P{i}", "tipo_linha": "Principal"} for i in range(1200)]
    saida = tmp_path / "s.xlsx"
    gravar(copia, saida, "Mercadorias", 3, P.variaveis, muitas)
    ws = openpyxl.load_workbook(saida)["Mercadorias"]
    assert [str(d.sqref) for d in ws.data_validations.dataValidation] == ["AW3:AW1202"]


def test_estilo_da_coluna_aplicado(copia, tmp_path):
    saida = tmp_path / "s.xlsx"
    gravar(copia, saida, "Mercadorias", 3, P.variaveis, LINHAS)
    wb_t = openpyxl.load_workbook(MERC)
    ws_t, ws = wb_t["Mercadorias"], openpyxl.load_workbook(saida)["Mercadorias"]
    # A célula nova recebe o estilo da coluna do template (texto em C, 0.00 em H).
    assert ws["C3"].number_format == "@" and ws["H3"].number_format == "0.00"
    assert ws["C3"].font.name == ws_t["C1"].font.name or ws_t.column_dimensions["C"].style_id
    assert ws.column_dimensions["C"].width == ws_t.column_dimensions["C"].width


def test_nao_sobrescreve_template(copia):
    with pytest.raises(GeracaoError):
        gravar(copia, copia, "Mercadorias", 3, P.variaveis, LINHAS)


def test_conferencia(copia, tmp_path):
    saida = tmp_path / "s.xlsx"
    gravar(copia, saida, "Mercadorias", 3, P.variaveis, LINHAS)
    assert conferir(saida, copia, "Mercadorias", 1, 3, 2) == []
    wb = openpyxl.load_workbook(saida)
    wb["Mercadorias"]["B1"] = "alterado"
    wb.save(saida)
    assert conferir(saida, copia, "Mercadorias", 1, 3, 2) == ["A célula B1 do cabeçalho foi alterada."]
