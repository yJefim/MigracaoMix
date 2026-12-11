"""Template da sessão: upload, aba escolhida, layout e variáveis."""

from __future__ import annotations

import logging
from dataclasses import dataclass, field
from pathlib import Path
from typing import BinaryIO

import openpyxl

from app.excel.biblioteca import carregar_biblioteca
from app.excel.inspector import SheetInfo, WorkbookInfo, custom_layout, inspect_sheet, inspect_workbook
from app.excel.storage import (
    MAX_UPLOAD_BYTES,
    StoredTemplate,
    TemplateFileError,
    remove_template_folder,
    store_upload,
)
from app.perfis.modelo import Reconhecimento, Variavel, carregar_perfis, reconhecer, variaveis_genericas
from app.sessions.manager import Session

log = logging.getLogger(__name__)
EXTRA_TEMPLATE = "template"


@dataclass
class TemplateState:
    stored: StoredTemplate
    workbook: WorkbookInfo
    sheet_name: str
    custom: dict[str, SheetInfo] = field(default_factory=dict)  # layouts ajustados pelo usuário
    library_id: str | None = None  # id na biblioteca, quando escolhido de lá

    @property
    def sheet(self) -> SheetInfo:
        return self.custom.get(self.sheet_name) or self.workbook.sheet(self.sheet_name)  # type: ignore[return-value]

    def recognition(self) -> Reconhecimento | None:
        return reconhecer(self.sheet)

    def variables(self) -> tuple[list[Variavel], Reconhecimento | None]:
        rec = self.recognition()
        if rec:
            perfil = carregar_perfis()[rec.perfil_id]
            letras = {c.letter for c in self.sheet.columns}
            return [v for v in perfil.variaveis if v.coluna in letras], rec
        return variaveis_genericas(self.sheet), None

    def public(self) -> dict:
        sheet = self.sheet
        variables, rec = self.variables()
        by_letter = {c.letter: c for c in sheet.columns}
        return {
            "file": self.stored.public(),
            "source": {"type": "biblioteca", "id": self.library_id} if self.library_id else {"type": "upload"},
            "original_intact": self.stored.verify_original(),
            "sheets": [
                {"name": s.name, "columns": len(s.columns), "pattern": s.layout.pattern} for s in self.workbook.sheets
            ],
            "sheet": {
                "name": sheet.name,
                "layout": sheet.public()["layout"],
                "columns": len(sheet.columns),
                "existing_data_rows": sheet.existing_data_rows,
                "data_validations": sheet.data_validations,
                "merged_ranges": sheet.merged_ranges,
                "conditional_formats": sheet.conditional_formats,
                "formulas": sheet.formulas,
            },
            "profile": rec.model_dump() if rec else None,
            "profile_notes": carregar_perfis()[rec.perfil_id].observacoes if rec else [],
            "variables": [
                {
                    **v.model_dump(mode="json"),
                    "exemplo": by_letter[v.coluna].example if v.coluna in by_letter else None,
                }
                for v in variables
            ],
            "unsupported_features": self.workbook.unsupported_features,
            "warnings": self.workbook.warnings,
        }


class TemplateService:
    def from_library(self, session: Session, model_id: str) -> TemplateState:
        """Usa um template da biblioteca: copia para a sessão como se fosse um upload."""
        modelo = carregar_biblioteca().get(model_id)
        if modelo is None:
            raise TemplateFileError(f"Template não encontrado na biblioteca: {model_id}")
        if not modelo.integro():
            raise TemplateFileError(
                f"O arquivo do template {modelo.nome} na biblioteca foi alterado ou está faltando. "
                "Reinstale o agente para restaurá-lo."
            )
        with open(modelo.caminho, "rb") as fh:  # somente leitura
            state = self.upload(session, fh, f"{modelo.nome}.xlsx")
        state.library_id = modelo.id
        return state

    def upload(self, session: Session, stream: BinaryIO, filename: str) -> TemplateState:
        incoming = session.temp_dir / "upload.tmp"
        try:
            _save_limited(stream, incoming)
            stored = store_upload(incoming, filename, session.temp_dir)
        finally:
            incoming.unlink(missing_ok=True)
        try:
            workbook = inspect_workbook(stored.working)
        except TemplateFileError:
            raise
        except Exception as exc:  # noqa: BLE001 — arquivo corrompido/inesperado
            log.warning("Falha ao ler template: %s", type(exc).__name__)
            remove_template_folder(session.temp_dir)
            raise TemplateFileError("Não foi possível ler a planilha. Verifique se o arquivo abre no Excel.") from None
        if not workbook.sheets:
            raise TemplateFileError("A planilha não tem abas.")

        # Começa na aba reconhecida por um perfil; senão, na primeira com cabeçalhos.
        first = next((s for s in workbook.sheets if reconhecer(s)), None) or next(
            (s for s in workbook.sheets if s.columns), workbook.sheets[0]
        )
        state = TemplateState(stored=stored, workbook=workbook, sheet_name=first.name)
        session.extras[EXTRA_TEMPLATE] = state
        log.info("Template recebido (%d aba(s), sessão %s)", len(workbook.sheets), session.id[:8])
        return state

    @staticmethod
    def get(session: Session) -> TemplateState | None:
        return session.extras.get(EXTRA_TEMPLATE)

    def select_sheet(
        self, session: Session, sheet: str, header_row: int | None = None, data_start_row: int | None = None
    ) -> TemplateState:
        state = self.get(session)
        if state is None:
            raise TemplateFileError("Nenhum template carregado.")
        info = state.workbook.sheet(sheet)
        if info is None:
            raise TemplateFileError(f"Aba não encontrada: {sheet}")
        state.sheet_name = sheet
        state.custom.pop(sheet, None)
        if header_row is not None or data_start_row is not None:
            wb = openpyxl.load_workbook(state.stored.working)
            try:
                ws = wb[sheet]
                layout = custom_layout(
                    ws, header_row or info.layout.header_row, data_start_row or info.layout.data_start_row
                )
                state.custom[sheet] = inspect_sheet(ws, layout)
            except ValueError as exc:
                raise TemplateFileError(str(exc)) from None
            finally:
                wb.close()
        return state

    def remove(self, session: Session) -> bool:
        state = session.extras.pop(EXTRA_TEMPLATE, None)
        remove_template_folder(session.temp_dir)
        return state is not None


def _save_limited(stream: BinaryIO, dest: Path) -> None:
    total = 0
    with open(dest, "wb") as out:
        while chunk := stream.read(1024 * 1024):
            total += len(chunk)
            if total > MAX_UPLOAD_BYTES:
                raise TemplateFileError(f"O arquivo passa do limite de {MAX_UPLOAD_BYTES // (1024 * 1024)} MB.")
            out.write(chunk)
