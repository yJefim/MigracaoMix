"""Recebimento e guarda do template na pasta da sessão.

Regra crítica: o arquivo original jamais é alterado.
- O upload é gravado como ``template_original.xlsx`` e marcado como somente leitura.
- O SHA-256 do original é registrado; antes de gerar a planilha (Fase 6) ele é
  conferido de novo.
- Toda leitura e escrita acontece em cópias (``template_trabalho.xlsx`` e o arquivo
  gerado), nunca no original.

Validações do upload (segurança):
- extensão .xlsx e assinatura de arquivo ZIP;
- tamanho máximo do arquivo;
- tamanho total descompactado e taxa de compressão (proteção contra "zip bomb");
- presença das partes obrigatórias de uma pasta de trabalho Excel.
"""

from __future__ import annotations

import hashlib
import os
import re
import shutil
import stat
import zipfile
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path

from app.sessions.manager import remove_tree

MAX_UPLOAD_BYTES = 20 * 1024 * 1024
MAX_UNCOMPRESSED_BYTES = 200 * 1024 * 1024
MAX_COMPRESSION_RATIO = 200
ORIGINAL_NAME = "template_original.xlsx"
WORKING_NAME = "template_trabalho.xlsx"


class TemplateFileError(ValueError):
    """Arquivo recebido inválido ou inseguro."""


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as fh:
        for chunk in iter(lambda: fh.read(1024 * 1024), b""):
            h.update(chunk)
    return h.hexdigest()


def safe_display_name(name: str) -> str:
    """Nome do arquivo para exibição: sem caminho e sem caracteres de controle."""
    base = re.split(r"[\\/]", name or "")[-1]
    base = re.sub(r"[\x00-\x1f]", "", base).strip()
    return base[:200] or "template.xlsx"


def validate_xlsx(path: Path, original_name: str) -> None:
    if not original_name.lower().endswith(".xlsx"):
        raise TemplateFileError("Envie um arquivo .xlsx (Excel).")
    size = path.stat().st_size
    if size == 0:
        raise TemplateFileError("O arquivo está vazio.")
    if size > MAX_UPLOAD_BYTES:
        raise TemplateFileError(f"O arquivo passa do limite de {MAX_UPLOAD_BYTES // (1024 * 1024)} MB.")
    if not zipfile.is_zipfile(path):
        raise TemplateFileError("O arquivo não é uma planilha .xlsx válida.")
    with zipfile.ZipFile(path) as zf:
        infos = zf.infolist()
        total = sum(i.file_size for i in infos)
        if total > MAX_UNCOMPRESSED_BYTES:
            raise TemplateFileError("O conteúdo descompactado da planilha é grande demais.")
        for i in infos:
            if i.compress_size and i.file_size / i.compress_size > MAX_COMPRESSION_RATIO:
                raise TemplateFileError("A planilha tem conteúdo com compressão suspeita e foi recusada.")
            if i.filename.startswith("/") or ".." in Path(i.filename).parts:
                raise TemplateFileError("A planilha contém caminhos internos inválidos.")
        names = set(zf.namelist())
        if "[Content_Types].xml" not in names or "xl/workbook.xml" not in names:
            raise TemplateFileError("O arquivo não é uma pasta de trabalho do Excel.")
        if "xl/vbaProject.bin" in names:
            raise TemplateFileError("Planilhas com macros não são aceitas. Salve o template como .xlsx sem macros.")


@dataclass
class StoredTemplate:
    file_name: str
    size: int
    sha256: str
    original: Path
    working: Path
    uploaded_at: datetime

    def verify_original(self) -> bool:
        """Confere se o original continua idêntico ao recebido."""
        return self.original.is_file() and sha256_file(self.original) == self.sha256

    def public(self) -> dict:
        return {
            "file_name": self.file_name,
            "size": self.size,
            "sha256": self.sha256,
            "uploaded_at": self.uploaded_at.isoformat(),
        }


def store_upload(incoming: Path, original_name: str, session_dir: Path) -> StoredTemplate:
    """Valida o arquivo recebido e cria o original protegido + a cópia de trabalho."""
    validate_xlsx(incoming, original_name)
    folder = session_dir / "template"
    remove_tree(folder)
    folder.mkdir(parents=True)

    original = folder / ORIGINAL_NAME
    shutil.copyfile(incoming, original)
    digest = sha256_file(original)
    os.chmod(original, stat.S_IREAD)  # somente leitura

    working = folder / WORKING_NAME
    shutil.copyfile(original, working)
    os.chmod(working, stat.S_IREAD | stat.S_IWRITE)

    return StoredTemplate(
        file_name=safe_display_name(original_name),
        size=original.stat().st_size,
        sha256=digest,
        original=original,
        working=working,
        uploaded_at=datetime.now(timezone.utc),
    )


def remove_template_folder(session_dir: Path) -> None:
    remove_tree(session_dir / "template")
