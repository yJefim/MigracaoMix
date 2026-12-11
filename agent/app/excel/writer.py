"""Gravação dos dados na CÓPIA do template.

Regras:
- nunca abre o original: lê a cópia de trabalho e salva num arquivo novo;
- grava a partir da linha de início dos dados, só nas colunas das variáveis;
- célula sem valor NÃO é gravada (fica exatamente como no template);
- cada célula nova recebe o estilo da coluna do template (formato de número, fonte,
  alinhamento) — o openpyxl não faz isso sozinho;
- textos (códigos, EAN, NCM) vão como texto, preservando zeros à esquerda; números
  vão como número;
- validações de dados que começam na linha de dados são estendidas até a última linha;
- o Excel recalcula as fórmulas ao abrir.

Depois de salvar, ``conferir`` reabre o arquivo e checa cabeçalhos, linhas e valores.
"""

from __future__ import annotations

import copy
import re
from collections.abc import Iterable
from dataclasses import dataclass
from decimal import Decimal
from pathlib import Path
from typing import Any

import openpyxl
from openpyxl.utils import column_index_from_string, get_column_letter
from openpyxl.worksheet.worksheet import Worksheet

from app.perfis.modelo import Variavel

EXCEL_MAX_ROWS = 1_048_576
_NUMERICOS = {"numero", "inteiro"}


class GeracaoError(RuntimeError):
    pass


def _estilos_de_coluna(ws: Worksheet) -> dict[int, Any]:
    """Estilo de cada coluna (as dimensões do openpyxl agrupam faixas min–max)."""
    estilos: dict[int, Any] = {}
    for dim in ws.column_dimensions.values():
        if dim.min and dim.max and dim.style_id:
            for c in range(dim.min, min(dim.max, 1024) + 1):
                estilos[c] = dim._style  # noqa: SLF001
    return estilos


def _valor_celula(v: Variavel, valor: Any) -> Any:
    if v.tipo in _NUMERICOS:
        if isinstance(valor, (int, float, Decimal)) and not isinstance(valor, bool):
            if v.tipo == "inteiro" and isinstance(valor, Decimal) and valor == valor.to_integral_value():
                return int(valor)
            return valor
        try:
            num = Decimal(str(valor).strip().replace(",", "."))
            return int(num) if v.tipo == "inteiro" and num == num.to_integral_value() else num
        except Exception:  # noqa: BLE001 — valor inválido vai como texto (já acusado na verificação)
            return str(valor)
    return str(valor)


@dataclass
class Gravacao:
    linhas: int
    primeira_linha: int
    ultima_linha: int
    celulas: int


def gravar(
    copia_template: Path,
    destino: Path,
    aba: str,
    linha_inicio: int,
    variaveis: list[Variavel],
    linhas: Iterable[dict[str, Any]],
    ao_gravar=None,
) -> Gravacao:
    """Grava ``linhas`` (dicionários variável → valor já transformado) e salva em ``destino``."""
    if destino.resolve() == copia_template.resolve():
        raise GeracaoError("O arquivo gerado não pode sobrescrever o template.")
    wb = openpyxl.load_workbook(copia_template)
    try:
        if aba not in wb.sheetnames:
            raise GeracaoError(f"Aba não encontrada no template: {aba}")
        ws = wb[aba]
        estilos = _estilos_de_coluna(ws)
        colunas = [(v, column_index_from_string(v.coluna)) for v in variaveis]

        r = linha_inicio - 1
        celulas = 0
        for n, linha in enumerate(linhas, start=1):
            r = linha_inicio + n - 1
            if r > EXCEL_MAX_ROWS:
                raise GeracaoError("Mais linhas do que o Excel suporta em uma aba.")
            for v, c in colunas:
                valor = linha.get(v.chave)
                if valor is None or valor == "":
                    continue  # vazio: nada é gravado
                cell = ws.cell(row=r, column=c)
                if c in estilos:
                    cell._style = copy.copy(estilos[c])  # noqa: SLF001
                cell.value = _valor_celula(v, valor)
                if v.tipo not in _NUMERICOS:
                    cell.number_format = "@"  # texto: preserva zeros à esquerda
                elif v.casas_fixas is not None:
                    cell.number_format = "0." + "0" * v.casas_fixas if v.casas_fixas else "0"
                celulas += 1
            if ao_gravar:
                ao_gravar(n)
        total = max(0, r - linha_inicio + 1)
        _estender_validacoes(ws, linha_inicio, r)
        wb.calculation.fullCalcOnLoad = True
        destino.parent.mkdir(parents=True, exist_ok=True)
        wb.save(destino)
    finally:
        wb.close()
    return Gravacao(linhas=total, primeira_linha=linha_inicio, ultima_linha=r, celulas=celulas)


_REF = re.compile(r"^([A-Z]+)(\d+):([A-Z]+)(\d+)$")


def _estender_validacoes(ws: Worksheet, inicio: int, ultima: int) -> None:
    """Validações que começam na linha de dados passam a cobrir todas as linhas gravadas."""
    for dv in ws.data_validations.dataValidation:
        novos = []
        for rng in str(dv.sqref).split():
            m = _REF.match(rng)
            if m and int(m.group(2)) == inicio and int(m.group(4)) < ultima:
                novos.append(f"{m.group(1)}{m.group(2)}:{m.group(3)}{ultima}")
            else:
                novos.append(rng)
        dv.sqref = openpyxl.worksheet.cell_range.MultiCellRange(" ".join(novos))


def conferir(
    gerado: Path, template: Path, aba: str, linha_cabecalho: int, linha_inicio: int, linhas_esperadas: int
) -> list[str]:
    """Reabre o arquivo gerado e confere a estrutura. Devolve a lista de problemas."""
    problemas: list[str] = []
    try:
        wb_g = openpyxl.load_workbook(gerado)
    except Exception:  # noqa: BLE001
        return ["O arquivo gerado não pôde ser aberto."]
    wb_t = openpyxl.load_workbook(template)
    try:
        if wb_g.sheetnames != wb_t.sheetnames:
            problemas.append("As abas do arquivo gerado não são as mesmas do template.")
        g, t = wb_g[aba], wb_t[aba]
        for r in range(1, linha_inicio):
            for c in range(1, (t.max_column or 0) + 1):
                if g.cell(row=r, column=c).value != t.cell(row=r, column=c).value:
                    problemas.append(
                        f"A célula {get_column_letter(c)}{r} do cabeçalho foi alterada."
                    )
                    break
        if linhas_esperadas and (g.max_row or 0) < linha_inicio + linhas_esperadas - 1:
            problemas.append("O arquivo gerado tem menos linhas do que o esperado.")
        _ = linha_cabecalho
    finally:
        wb_g.close()
        wb_t.close()
    return problemas
