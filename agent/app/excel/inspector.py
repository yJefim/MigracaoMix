"""Leitura da estrutura de um template Excel (.xlsx) sem modificá-lo.

Detecta, por aba:
- linha de cabeçalhos, linha de descrições, linha "OBRIGATÓRIO" e linha "EXEMPLO";
- a primeira linha onde os dados devem ser inseridos;
- colunas (letra, cabeçalho, descrição, obrigatoriedade, exemplo);
- recursos da planilha (validações, mesclagens, formatação condicional, fórmulas).

Também examina o pacote .xlsx (é um ZIP) para encontrar recursos que o openpyxl NÃO
preserva ao salvar — imagens, gráficos, macros, tabelas dinâmicas, validações
estendidas — e avisar o usuário antes do mapeamento.

Padrão dos templates de importação conhecidos ("padrão Mix"):
    linha com "COLUNA" na coluna A  → cabeçalhos (B em diante)
    linha seguinte                  → descrições/regras
    linha com "OBRIGATÓRIO" em A    → SIM/NÃO por coluna (opcional)
    linha com "EXEMPLO" em A        → exemplo (opcional)
    linha com "Inserir a partir desta linha…" em A → primeira linha de dados
A coluna A é só de rótulos e nunca recebe dados.
"""

from __future__ import annotations

import re
import unicodedata
import zipfile
from dataclasses import asdict, dataclass, field
from pathlib import Path

import openpyxl
from openpyxl.utils import get_column_letter
from openpyxl.worksheet.worksheet import Worksheet

MAX_SCAN_ROWS = 30

# Recursos do pacote que o openpyxl descarta ou altera ao salvar.
_UNSUPPORTED_PARTS = [
    (re.compile(r"^xl/media/"), "imagens"),
    (re.compile(r"^xl/charts/"), "gráficos"),
    (re.compile(r"^xl/drawings/(?!_rels/)"), "desenhos/formas"),
    (re.compile(r"^xl/vbaProject\.bin$"), "macros (VBA)"),
    (re.compile(r"^xl/pivotTables/"), "tabelas dinâmicas"),
    (re.compile(r"^xl/slicers/"), "segmentações de dados"),
    (re.compile(r"^xl/activeX/"), "controles ActiveX"),
    (re.compile(r"^xl/ctrlProps/"), "controles de formulário"),
    (re.compile(r"^xl/externalLinks/"), "vínculos externos"),
]


def normalize(text: str | None) -> str:
    """Minúsculas, sem acentos e sem espaços extras (para comparar rótulos)."""
    if text is None:
        return ""
    text = unicodedata.normalize("NFD", str(text))
    text = "".join(ch for ch in text if unicodedata.category(ch) != "Mn")
    return re.sub(r"\s+", " ", text).strip().lower()


def _is_insert_marker(value) -> bool:
    v = normalize(value)
    return v.startswith("ins") and ("apartir" in v.replace(" ", "") or "a partir" in v)


@dataclass
class TemplateColumn:
    index: int
    letter: str
    header: str
    description: str | None = None
    required: bool | None = None  # None = o template não informa
    example: str | None = None


@dataclass
class SheetLayout:
    header_row: int
    description_row: int | None
    required_row: int | None
    example_row: int | None
    marker_row: int | None
    data_start_row: int
    label_column: int | None  # coluna só de rótulos (A no padrão Mix)
    pattern: str  # "padrao_mix" ou "generico"


@dataclass
class SheetInfo:
    name: str
    max_row: int
    max_column: int
    layout: SheetLayout
    columns: list[TemplateColumn]
    existing_data_rows: int
    data_validations: list[dict] = field(default_factory=list)
    merged_ranges: list[str] = field(default_factory=list)
    conditional_formats: int = 0
    formulas: int = 0
    tables: list[str] = field(default_factory=list)

    @property
    def header_signature(self) -> list[str]:
        return [normalize(c.header) for c in self.columns]

    def public(self) -> dict:
        data = asdict(self)
        data["columns"] = [asdict(c) for c in self.columns]
        return data


@dataclass
class WorkbookInfo:
    sheets: list[SheetInfo]
    unsupported_features: list[str]
    warnings: list[str]

    def sheet(self, name: str) -> SheetInfo | None:
        return next((s for s in self.sheets if s.name == name), None)


# --------------------------------------------------------------------------- pacote
def package_features(path: Path) -> tuple[list[str], list[str]]:
    """Recursos do .xlsx que não seriam preservados + avisos gerais."""
    found: list[str] = []
    warnings: list[str] = []
    with zipfile.ZipFile(path) as zf:
        names = zf.namelist()
        for pattern, label in _UNSUPPORTED_PARTS:
            if any(pattern.search(n) for n in names) and label not in found:
                found.append(label)
        for n in names:
            if n.startswith("xl/worksheets/sheet") and n.endswith(".xml"):
                xml = zf.read(n)
                if b"x14:dataValidation" in xml and "validações estendidas (listas de outra aba)" not in found:
                    found.append("validações estendidas (listas de outra aba)")
                if b"x14:conditionalFormatting" in xml and "formatação condicional estendida" not in found:
                    found.append("formatação condicional estendida")
                if b"<legacyDrawing" in xml and "comentários com formatação" not in found:
                    warnings.append("Comentários de célula perdem a formatação visual (o texto é mantido).")
    return found, warnings


# --------------------------------------------------------------------------- layout
def _row_values(ws: Worksheet, row: int, max_col: int) -> list:
    return [ws.cell(row=row, column=c).value for c in range(1, max_col + 1)]


def detect_layout(ws: Worksheet) -> SheetLayout:
    max_col = ws.max_column or 1
    last = min(ws.max_row or 1, MAX_SCAN_ROWS)

    labels = {r: normalize(ws.cell(row=r, column=1).value) for r in range(1, last + 1)}
    header_row = next((r for r, v in labels.items() if v == "coluna"), None)

    if header_row is not None:
        required_row = next((r for r, v in labels.items() if r > header_row and v.startswith("obrigat")), None)
        example_row = next((r for r, v in labels.items() if r > header_row and v.startswith("exemplo")), None)
        marker_row = next(
            (r for r in range(header_row + 1, last + 1) if _is_insert_marker(ws.cell(row=r, column=1).value)),
            None,
        )
        desc_candidate = header_row + 1
        description_row = (
            desc_candidate
            if desc_candidate not in (required_row, example_row, marker_row)
            and any(isinstance(v, str) and v.strip() for v in _row_values(ws, desc_candidate, max_col)[1:])
            else None
        )
        if marker_row is not None:
            data_start = marker_row
        else:
            used = [r for r in (header_row, description_row, required_row, example_row) if r]
            data_start = max(used) + 1
        return SheetLayout(header_row, description_row, required_row, example_row, marker_row, data_start, 1, "padrao_mix")

    # Genérico: a linha (entre as primeiras) com mais textos é o cabeçalho.
    best_row, best_count = 1, -1
    for r in range(1, last + 1):
        count = sum(1 for v in _row_values(ws, r, max_col) if isinstance(v, str) and v.strip())
        if count > best_count:
            best_row, best_count = r, count
    return SheetLayout(best_row, None, None, None, None, best_row + 1, None, "generico")


def _text(value) -> str | None:
    if value is None:
        return None
    s = str(value).strip()
    return s or None


def _required(value) -> bool | None:
    v = normalize(value)
    if v in {"sim", "s", "x", "obrigatorio", "true"}:
        return True
    if v in {"nao", "n", "false", "opcional"}:
        return False
    return None


def read_columns(ws: Worksheet, layout: SheetLayout) -> list[TemplateColumn]:
    columns: list[TemplateColumn] = []
    first = (layout.label_column or 0) + 1
    for c in range(first, (ws.max_column or 0) + 1):
        header = _text(ws.cell(row=layout.header_row, column=c).value)
        if not header:
            continue
        columns.append(
            TemplateColumn(
                index=c,
                letter=get_column_letter(c),
                header=header,
                description=_text(ws.cell(row=layout.description_row, column=c).value) if layout.description_row else None,
                required=_required(ws.cell(row=layout.required_row, column=c).value) if layout.required_row else None,
                example=_text(ws.cell(row=layout.example_row, column=c).value) if layout.example_row else None,
            )
        )
    return columns


def _existing_data_rows(ws: Worksheet, layout: SheetLayout, columns: list[TemplateColumn]) -> int:
    """Linhas que já têm dados a partir da linha de início (o template deveria estar vazio)."""
    count = 0
    for r in range(layout.data_start_row, (ws.max_row or 0) + 1):
        if any(_text(ws.cell(row=r, column=col.index).value) for col in columns):
            count += 1
    return count


def inspect_sheet(ws: Worksheet, layout: SheetLayout | None = None) -> SheetInfo:
    layout = layout or detect_layout(ws)
    columns = read_columns(ws, layout)
    formulas = sum(
        1
        for row in ws.iter_rows()
        for cell in row
        if isinstance(cell.value, str) and cell.value.startswith("=")
    )
    return SheetInfo(
        name=ws.title,
        max_row=ws.max_row or 0,
        max_column=ws.max_column or 0,
        layout=layout,
        columns=columns,
        existing_data_rows=_existing_data_rows(ws, layout, columns),
        data_validations=[
            {"type": dv.type, "formula": dv.formula1, "range": str(dv.sqref)}
            for dv in ws.data_validations.dataValidation
        ],
        merged_ranges=[str(r) for r in ws.merged_cells.ranges],
        conditional_formats=sum(len(cf.rules) for cf in ws.conditional_formatting),
        formulas=formulas,
        tables=list(ws.tables.keys()),
    )


def custom_layout(ws: Worksheet, header_row: int, data_start_row: int) -> SheetLayout:
    """Layout informado pelo usuário quando a detecção automática não acerta."""
    if header_row < 1 or data_start_row <= header_row:
        raise ValueError("A linha de início dos dados deve vir depois da linha de cabeçalho.")
    detected = detect_layout(ws)
    label_col = detected.label_column if detected.header_row == header_row else None
    return SheetLayout(header_row, None, None, None, None, data_start_row, label_col, "manual")


def inspect_workbook(path: Path) -> WorkbookInfo:
    unsupported, warnings = package_features(path)
    wb = openpyxl.load_workbook(path)  # leitura completa (estilos/validações)
    try:
        sheets = [inspect_sheet(ws) for ws in wb.worksheets]
    finally:
        wb.close()
    for s in sheets:
        if s.existing_data_rows:
            warnings.append(
                f"A aba '{s.name}' já tem {s.existing_data_rows} linha(s) preenchida(s) a partir da linha "
                f"{s.layout.data_start_row}. Os novos dados serão inseridos depois delas."
            )
        if s.merged_ranges:
            warnings.append(f"A aba '{s.name}' tem células mescladas: {', '.join(s.merged_ranges[:5])}.")
    return WorkbookInfo(sheets=sheets, unsupported_features=unsupported, warnings=warnings)
