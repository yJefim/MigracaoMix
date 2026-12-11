"""Perfis de template: as "variáveis" de cada coluna de um template de importação.

Um perfil descreve, para cada coluna do template:
- ``chave``: nome da variável (único, sem acentos) usado no mapeamento;
- ``tipo``: texto, número, inteiro, lógico, lista ou data;
- ``obrigatorio`` e o que acontece quando a coluna fica vazia;
- ``regras``: só dígitos, comprimentos aceitos, tamanho máximo, casas decimais,
  valores permitidos, separador de listas, unicidade.

Os perfis ficam em arquivos JSON nesta pasta (``*.json``) e são reconhecidos
automaticamente quando o template enviado tem os mesmos cabeçalhos nas mesmas colunas.
Perfis não guardam dados de clientes nem credenciais.
"""

from __future__ import annotations

import json
import re
import unicodedata
from decimal import Decimal, InvalidOperation
from functools import lru_cache
from pathlib import Path
from typing import Any, Literal

from pydantic import BaseModel, Field, model_validator

from app.excel.inspector import SheetInfo, normalize

PERFIS_DIR = Path(__file__).resolve().parent

Tipo = Literal["texto", "numero", "inteiro", "logico", "lista", "data"]


class Regras(BaseModel):
    somente_digitos: bool = False
    comprimentos: list[int] | None = None  # comprimentos aceitos (ex.: EAN 8, 13 ou 14)
    tamanho_max: int | None = None
    casas_decimais: int | None = None  # máximo de casas decimais
    minimo: Decimal | None = None
    valores: list[str] | None = None  # valores permitidos
    separador: str | None = None  # vários valores na mesma célula (ex.: ";")
    unico: bool = False  # não pode se repetir entre as linhas


class Variavel(BaseModel):
    chave: str = Field(pattern=r"^[a-z][a-z0-9_]*$")
    coluna: str = Field(pattern=r"^[A-Z]{1,3}$")
    cabecalho: str
    descricao: str | None = None
    tipo: Tipo = "texto"
    obrigatorio: bool = False
    vazio_significa: str | None = None  # o que o sistema de destino faz com a célula vazia
    regras: Regras = Field(default_factory=Regras)
    observacao: str | None = None

    # ---- transformações aplicadas na geração (ver transformacao.py)
    padrao: str | None = None  # valor gravado quando a origem vem vazia ou não foi mapeada
    gerar_sequencia: bool = False  # numera 1, 2, 3… quando a origem vem vazia
    completar_zeros: int | None = None  # zeros à esquerda até N dígitos (ex.: NCM 8)
    somente_numeros: bool = False  # remove letras, espaços e símbolos, deixando só os dígitos
    completar_ate_padrao: bool = False  # zeros à esquerda até o próximo comprimento aceito (ex.: EAN 8/13/14)
    casas_fixas: int | None = None  # arredonda e grava sempre com N casas (ex.: preço 2)
    conversao: Literal["csosn_cst"] | None = None  # CSOSN → CST escolhido pelo usuário
    envio_opcional: bool = False  # o usuário escolhe na migração se envia (ex.: estoque)


class PerfilTemplate(BaseModel):
    id: str
    nome: str
    versao: int = 1
    aba: str
    linha_cabecalho: int
    linha_inicio_dados: int
    coluna_rotulos: str | None = "A"
    observacoes: list[str] = Field(default_factory=list)
    variaveis: list[Variavel]

    @model_validator(mode="after")
    def _unicas(self) -> PerfilTemplate:
        for campo in ("chave", "coluna"):
            vistos = [getattr(v, campo) for v in self.variaveis]
            dup = {x for x in vistos if vistos.count(x) > 1}
            if dup:
                raise ValueError(f"{campo} repetida no perfil {self.id}: {', '.join(sorted(dup))}")
        return self

    def variavel(self, chave: str) -> Variavel | None:
        return next((v for v in self.variaveis if v.chave == chave), None)


# --------------------------------------------------------------------------- catálogo
@lru_cache
def carregar_perfis() -> dict[str, PerfilTemplate]:
    perfis = {}
    for arquivo in sorted(PERFIS_DIR.glob("*.json")):
        perfil = PerfilTemplate.model_validate(json.loads(arquivo.read_text(encoding="utf-8")))
        perfis[perfil.id] = perfil
    return perfis


class Reconhecimento(BaseModel):
    perfil_id: str
    nome: str
    exato: bool
    diferencas: list[str]


def reconhecer(sheet: SheetInfo) -> Reconhecimento | None:
    """Procura o perfil cujas colunas batem com os cabeçalhos da aba."""
    por_letra = {c.letter: normalize(c.header) for c in sheet.columns}
    melhor: tuple[float, PerfilTemplate, list[str]] | None = None
    for perfil in carregar_perfis().values():
        diferencas = []
        for v in perfil.variaveis:
            atual = por_letra.get(v.coluna)
            if atual != normalize(v.cabecalho):
                diferencas.append(f"Coluna {v.coluna}: esperado '{v.cabecalho}', encontrado '{atual or '(vazia)'}'")
        extras = set(por_letra) - {v.coluna for v in perfil.variaveis}
        diferencas += [f"Coluna {c} não prevista no perfil" for c in sorted(extras)]
        acerto = 1 - len(diferencas) / max(len(perfil.variaveis), 1)
        if acerto >= 0.9 and (melhor is None or acerto > melhor[0]):
            melhor = (acerto, perfil, diferencas)
    if not melhor:
        return None
    _, perfil, diferencas = melhor
    return Reconhecimento(perfil_id=perfil.id, nome=perfil.nome, exato=not diferencas, diferencas=diferencas)


def _slug(texto: str) -> str:
    t = unicodedata.normalize("NFD", texto)
    t = "".join(ch for ch in t if unicodedata.category(ch) != "Mn").lower()
    t = re.sub(r"[^a-z0-9]+", "_", t).strip("_")
    return t if t and t[0].isalpha() else f"col_{t}" if t else "coluna"


def variaveis_genericas(sheet: SheetInfo) -> list[Variavel]:
    """Variáveis derivadas dos cabeçalhos, para templates sem perfil cadastrado."""
    usadas: set[str] = set()
    resultado = []
    for c in sheet.columns:
        chave = base = _slug(c.header)
        n = 2
        while chave in usadas:
            chave, n = f"{base}_{n}", n + 1
        usadas.add(chave)
        resultado.append(
            Variavel(
                chave=chave,
                coluna=c.letter,
                cabecalho=c.header,
                descricao=c.description,
                obrigatorio=bool(c.required),
            )
        )
    return resultado


# --------------------------------------------------------------------------- validação
class Problema(BaseModel):
    nivel: Literal["erro", "aviso"]
    mensagem: str


def _vazio(valor: Any) -> bool:
    return valor is None or (isinstance(valor, str) and not valor.strip())


def validar_valor(v: Variavel, valor: Any) -> list[Problema]:
    """Confere um valor contra as regras da variável (usado na prévia e na geração)."""
    if _vazio(valor):
        if v.obrigatorio:
            return [Problema(nivel="erro", mensagem=f"{v.cabecalho}: obrigatório.")]
        return []

    partes = [p.strip() for p in str(valor).split(v.regras.separador)] if v.regras.separador else [valor]
    problemas: list[Problema] = []
    for parte in partes:
        problemas += _validar_unico(v, parte)
    return problemas


def _validar_unico(v: Variavel, valor: Any) -> list[Problema]:
    r = v.regras
    erros: list[Problema] = []

    def erro(msg: str) -> None:
        erros.append(Problema(nivel="erro", mensagem=f"{v.cabecalho}: {msg}"))

    def aviso(msg: str) -> None:
        erros.append(Problema(nivel="aviso", mensagem=f"{v.cabecalho}: {msg}"))

    if v.tipo in ("numero", "inteiro"):
        try:
            num = valor if isinstance(valor, Decimal) else Decimal(str(valor).strip())
        except InvalidOperation:
            erro(f"'{valor}' não é um número.")
            return erros
        if not num.is_finite():
            erro(f"'{valor}' não é um número.")
            return erros
        if v.tipo == "inteiro" and num != num.to_integral_value():
            erro(f"{valor} deveria ser inteiro.")
        if r.casas_decimais is not None and -num.normalize().as_tuple().exponent > r.casas_decimais:
            aviso(f"{valor} tem mais de {r.casas_decimais} casas decimais e será arredondado.")
        if r.minimo is not None and num < r.minimo:
            erro(f"{valor} é menor que o mínimo {r.minimo}.")
        return erros

    texto = str(valor).strip()
    if v.tipo in ("logico", "lista") or r.valores:
        if r.valores and texto not in r.valores:
            erro(f"'{texto}' não é permitido (use {', '.join(r.valores)}).")
        return erros

    if r.somente_digitos and not texto.isdigit():
        erro(f"'{texto}' deve ter somente dígitos.")
    if r.comprimentos and len(texto) not in r.comprimentos:
        aceitos = " ou ".join(str(n) for n in r.comprimentos)
        erro(f"'{texto}' tem {len(texto)} caracteres; esperado {aceitos}.")
    if r.tamanho_max and len(texto) > r.tamanho_max:
        erro(f"'{texto[:30]}' passa de {r.tamanho_max} caracteres.")
    return erros
