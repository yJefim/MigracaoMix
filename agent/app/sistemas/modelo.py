"""Sistemas de origem (SysPDV, GDoor, EasyAssist, Outros).

Cada sistema pode ter:
- ``conexao``: usuário, senha e charset fixos — a tela pede só o arquivo. As
  credenciais ficam apenas no agente: nunca são enviadas à interface nem aos logs.
  Charset ``AUTO`` = o charset padrão do próprio banco;
- ``presets``: mapeamento pronto para um template (ex.: SysPDV × Mercadorias).

"Outros" é o fluxo genérico: conexão completa e mapeamento manual.
"""

from __future__ import annotations

import json
from functools import lru_cache
from pathlib import Path
from typing import Literal

from pydantic import BaseModel, Field

SISTEMAS_DIR = Path(__file__).resolve().parent
SISTEMA_PADRAO = "outros"


class ConexaoFixa(BaseModel):
    usuario: str
    senha: str = Field(repr=False)
    charset: str | None = "AUTO"


class TabelaPreset(BaseModel):
    tabela: str
    alternativas: list[str] = Field(default_factory=list)  # outros nomes possíveis da tabela
    chaves: list[str] = Field(default_factory=list)
    modo: Literal["todos", "primeiro"] = "todos"
    motivo: str | None = None


class Preset(BaseModel):
    descricao: str
    tabela_principal: str
    tabelas: list[TabelaPreset]
    campos: dict[str, str]  # variável → "TABELA.COLUNA"

    def nomes_tabelas(self) -> list[str]:
        return [self.tabela_principal] + [t.tabela for t in self.tabelas]


class Sistema(BaseModel):
    id: str
    nome: str
    descricao: str
    disponivel: bool = True
    conexao: ConexaoFixa | None = None
    presets: dict[str, str] = Field(default_factory=dict)  # template → arquivo do preset

    def preset(self, template_id: str | None) -> Preset | None:
        arquivo = self.presets.get(template_id or "")
        if not arquivo:
            return None
        return Preset.model_validate(json.loads((SISTEMAS_DIR / arquivo).read_text(encoding="utf-8")))

    def public(self) -> dict:
        """Sem credenciais."""
        return {
            "id": self.id,
            "nome": self.nome,
            "descricao": self.descricao,
            "disponivel": self.disponivel,
            "conexao_simplificada": self.conexao is not None,
            "templates_com_mapeamento": sorted(self.presets),
        }


@lru_cache
def carregar_sistemas() -> dict[str, Sistema]:
    dados = json.loads((SISTEMAS_DIR / "catalogo.json").read_text(encoding="utf-8"))
    return {s["id"]: Sistema.model_validate(s) for s in dados["sistemas"]}


def sistema(ident: str | None) -> Sistema:
    return carregar_sistemas().get(ident or SISTEMA_PADRAO) or carregar_sistemas()[SISTEMA_PADRAO]
