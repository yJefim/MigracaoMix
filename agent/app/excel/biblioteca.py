"""Biblioteca de templates guardados no próprio agente.

Os templates de importação ficam em ``app/modelos/`` com um catálogo
(``catalogo.json``: id, nome, arquivo, descrição e SHA-256). Na tela, o usuário só
escolhe qual usar; não precisa enviar o arquivo.

Os arquivos da biblioteca nunca são abertos para escrita: ao escolher um template, ele
é COPIADO para a sessão pelo mesmo caminho de um upload (original somente leitura +
cópia de trabalho). O SHA-256 do catálogo confere se o arquivo da biblioteca continua
o mesmo que foi cadastrado.
"""

from __future__ import annotations

import json
from dataclasses import dataclass
from functools import lru_cache
from pathlib import Path

from app.excel.storage import sha256_file

MODELOS_DIR = Path(__file__).resolve().parents[1] / "modelos"


@dataclass(frozen=True)
class ModeloBiblioteca:
    id: str
    nome: str
    arquivo: str
    descricao: str
    sha256: str
    arquivo_saida: str = ""  # nome fixo da planilha gerada (ex.: TEMPLATE MERCADORIAS.XLSX)

    @property
    def caminho(self) -> Path:
        return MODELOS_DIR / self.arquivo

    def integro(self) -> bool:
        return self.caminho.is_file() and sha256_file(self.caminho) == self.sha256


@lru_cache
def carregar_biblioteca() -> dict[str, ModeloBiblioteca]:
    catalogo = MODELOS_DIR / "catalogo.json"
    if not catalogo.is_file():
        return {}
    dados = json.loads(catalogo.read_text(encoding="utf-8"))
    return {m["id"]: ModeloBiblioteca(**m) for m in dados.get("modelos", [])}
