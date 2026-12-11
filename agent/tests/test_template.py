"""Fase 4: templates Excel (com os 4 templates reais de importação)."""

from __future__ import annotations

import io
import os
import shutil
import stat
import zipfile
from decimal import Decimal
from pathlib import Path

import pytest

from app.excel.inspector import inspect_workbook, package_features
from app.excel.storage import TemplateFileError, sha256_file, store_upload, validate_xlsx
from app.perfis.modelo import carregar_perfis, reconhecer, validar_valor, variaveis_genericas

FIX = Path(__file__).parent / "fixtures" / "templates"
MERC = FIX / "TEMPLATE_MERCADORIAS.xlsx"


# ----------------------------------------------------------------------------- layout
@pytest.mark.parametrize(
    ("arquivo", "aba", "desc", "obrig", "exemplo", "inicio", "colunas", "obrigatorias"),
    [
        ("TEMPLATE_MERCADORIAS.xlsx", "Mercadorias", 2, None, None, 3, 48, 0),
        ("TEMPLATE_CLIENTES.xlsx", "Clientes e Fornecedores", 2, 3, None, 4, 26, 13),
        ("TEMPLATE_CONTAS_A_PAGAR.xlsx", "Contas a Pagar", 2, 3, 4, 5, 22, 4),
        ("TEMPLATE_CONTAS_A_RECEBER.xlsx", "Contas a Receber", 2, 3, 4, 5, 22, 5),
    ],
)
def test_layout_dos_templates_reais(arquivo, aba, desc, obrig, exemplo, inicio, colunas, obrigatorias):
    info = inspect_workbook(FIX / arquivo)
    s = info.sheets[0]
    assert s.name == aba
    lay = s.layout
    assert (lay.pattern, lay.header_row, lay.description_row) == ("padrao_mix", 1, desc)
    assert (lay.required_row, lay.example_row, lay.data_start_row) == (obrig, exemplo, inicio)
    assert lay.label_column == 1
    assert len(s.columns) == colunas
    assert s.columns[0].letter == "B"  # coluna A é só de rótulos
    assert sum(1 for c in s.columns if c.required) == obrigatorias
    assert s.existing_data_rows == 0
    assert info.unsupported_features == []


def test_detalhes_de_mercadorias():
    s = inspect_workbook(MERC).sheets[0]
    d = {c.letter: c for c in s.columns}
    assert d["D"].header == "gtin/ean"
    assert "8,13 ou 14" in d["D"].description
    assert d["AW"].header == "Tipo da linha"
    assert s.data_validations == [{"type": "list", "formula": '"Principal,Variação"', "range": "AW3:AW1000"}]


def test_exemplo_lido_em_contas_a_pagar():
    s = inspect_workbook(FIX / "TEMPLATE_CONTAS_A_PAGAR.xlsx").sheets[0]
    assert s.columns[2].example == "CONTA DE ÁGUA"


# ----------------------------------------------------------------------------- recursos
def _com_parte(tmp_path, nome: str, conteudo: bytes = b"x") -> Path:
    destino = tmp_path / "com_parte.xlsx"
    shutil.copyfile(MERC, destino)
    with zipfile.ZipFile(destino, "a") as zf:
        zf.writestr(nome, conteudo, compress_type=zipfile.ZIP_DEFLATED)
    return destino


@pytest.mark.parametrize(
    ("parte", "recurso"),
    [("xl/media/image1.png", "imagens"), ("xl/charts/chart1.xml", "gráficos"), ("xl/pivotTables/p1.xml", "tabelas dinâmicas")],
)
def test_recursos_nao_preservados_sao_detectados(tmp_path, parte, recurso):
    found, _ = package_features(_com_parte(tmp_path, parte))
    assert recurso in found


# ----------------------------------------------------------------------------- upload
def test_original_fica_somente_leitura_e_intacto(tmp_path):
    stored = store_upload(MERC, "TEMPLATE_MERCADORIAS.xlsx", tmp_path)
    assert stored.original.read_bytes() == MERC.read_bytes()
    assert stored.sha256 == sha256_file(MERC)
    assert not os.stat(stored.original).st_mode & stat.S_IWRITE
    assert stored.working != stored.original
    inspect_workbook(stored.working)
    assert stored.verify_original()


@pytest.mark.parametrize(
    ("nome", "conteudo", "msg"),
    [
        ("planilha.xls", None, ".xlsx"),
        ("vazia.xlsx", b"", "vazio"),
        ("texto.xlsx", b"isto nao e uma planilha", "não é uma planilha"),
    ],
)
def test_arquivos_invalidos(tmp_path, nome, conteudo, msg):
    f = tmp_path / "entrada"
    f.write_bytes(MERC.read_bytes() if conteudo is None else conteudo)
    with pytest.raises(TemplateFileError, match=msg):
        validate_xlsx(f, nome)


def test_macros_recusadas(tmp_path):
    with pytest.raises(TemplateFileError, match="macros"):
        validate_xlsx(_com_parte(tmp_path, "xl/vbaProject.bin"), "x.xlsx")


def test_zip_bomb_recusado(tmp_path):
    bomba = _com_parte(tmp_path, "xl/enorme.xml", b"0" * (30 * 1024 * 1024))
    with pytest.raises(TemplateFileError, match="compressão suspeita"):
        validate_xlsx(bomba, "x.xlsx")


# ----------------------------------------------------------------------------- variáveis
def test_perfil_mercadorias():
    perfil = carregar_perfis()["mercadorias"]
    assert len(perfil.variaveis) == 48
    assert perfil.linha_inicio_dados == 3
    chaves = [v.chave for v in perfil.variaveis]
    assert len(set(chaves)) == 48
    ar, aq = perfil.variavel("cod_adicional"), perfil.variavel("cod_adicional_referencia")
    assert (aq.coluna, ar.coluna) == ("AQ", "AR")
    assert ar.regras.unico and not aq.regras.unico


def test_reconhecimento_exato_e_somente_do_template_certo():
    rec = reconhecer(inspect_workbook(MERC).sheets[0])
    assert rec and rec.perfil_id == "mercadorias" and rec.exato
    assert reconhecer(inspect_workbook(FIX / "TEMPLATE_CLIENTES.xlsx").sheets[0]) is None


def test_reconhece_com_pequena_diferenca(tmp_path):
    import openpyxl

    f = tmp_path / "alterado.xlsx"
    wb = openpyxl.load_workbook(MERC)
    wb.active["AU1"] = "registro anvisa"
    wb.save(f)
    rec = reconhecer(inspect_workbook(f).sheets[0])
    assert rec and not rec.exato
    assert rec.diferencas == ["Coluna AU: esperado 'anvisa', encontrado 'registro anvisa'"]


def test_variaveis_genericas_de_clientes():
    s = inspect_workbook(FIX / "TEMPLATE_CLIENTES.xlsx").sheets[0]
    vs = variaveis_genericas(s)
    assert len(vs) == len(s.columns) == len({v.chave for v in vs})
    assert vs[0].chave == "codigo" and vs[0].obrigatorio is True


P = carregar_perfis()["mercadorias"]


@pytest.mark.parametrize(
    ("chave", "valor", "esperado"),
    [
        ("descricao", "ARROZ 5KG", []),
        ("descricao", "  ", ["erro"]),
        ("ncm", "", ["erro"]),
        ("gtin_ean", "7891000100103", []),
        ("gtin_ean", "78910001", []),
        ("gtin_ean", "789100010010", ["erro"]),  # 12 dígitos
        ("gtin_ean", "78910A0100103", ["erro", "erro"] if False else None),
        ("ncm", "10063021", []),
        ("ncm", "1006302", ["erro"]),
        ("cest", "0300100", []),
        ("embalagem", "UN", []),
        ("embalagem", "PACOTE1", ["erro"]),
        ("preco", Decimal("12.90"), []),
        ("preco", "12.905", ["aviso"]),
        ("preco", -1, ["erro"]),
        ("preco", "abc", ["erro"]),
        ("estoque", "10.125", []),
        ("dias_validade", "30", []),
        ("dias_validade", "30.5", ["erro"]),
        ("solicitar_balanca", "T", []),
        ("solicitar_balanca", "S", ["erro"]),
        ("tipo_linha", "Variação", []),
        ("tipo_linha", "variacao", ["erro"]),
        ("cnpj_cpf_fornecedor", "12345678000195", []),
        ("cnpj_cpf_fornecedor", "12.345.678/0001-95", ["erro", "erro"]),
        ("cod_adicional", "111;222", []),
        ("cod_adicional_referencia", "111;2A2", []),
        ("marca", None, []),
    ],
)
def test_validacao_de_valores(chave, valor, esperado):
    problemas = validar_valor(P.variavel(chave), valor)
    if esperado is None:
        assert problemas and problemas[0].nivel == "erro"
    else:
        assert [p.nivel for p in problemas] == esperado
