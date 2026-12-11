"""Mapeamento: de onde vem o valor de cada variável do template.

Estrutura:
- ``tabela_principal``: define a granularidade — cada registro dela vira UMA linha da
  planilha (ex.: a tabela de produtos);
- ``juncoes``: outras tabelas ligadas à principal (ou a uma já incluída), sempre com
  condições escolhidas/confirmadas pelo usuário; LEFT por padrão, para nunca perder
  registros da principal;
- ``filtros``: condições simples (ex.: só produtos ativos);
- ``campos``: para cada variável, a origem — um campo do banco, um valor fixo ou vazio;
- opções da migração: envio opcional (estoque) e conversão CSOSN → CST.

Nada aqui é SQL livre: tabelas e colunas são validadas contra os metadados do banco e
valores de filtro viram parâmetros.
"""

from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, Field

from app.firebird.metadata import Schema
from app.perfis.modelo import Variavel

Operador = Literal["=", "<>", ">", ">=", "<", "<=", "IS NULL", "IS NOT NULL"]
OPERADORES_SEM_VALOR = {"IS NULL", "IS NOT NULL"}


class Condicao(BaseModel):
    """``<tabela_origem>.<coluna_origem> = <tabela da junção>.<coluna_destino>``"""

    tabela_origem: str
    coluna_origem: str
    coluna_destino: str


class CondicaoFixa(BaseModel):
    """``<tabela da junção>.<coluna> = valor`` (ex.: LOJA = 1)."""

    coluna: str
    valor: str = Field(max_length=200)


class Juncao(BaseModel):
    """``modo``:
    - ``todos``: junção normal (LEFT JOIN) — se houver vários registros relacionados, o
      registro da principal se repete (a validação acusa);
    - ``primeiro``: pega só o primeiro registro relacionado (ex.: o primeiro código de
      barras do produto). Feito por subconsulta, nunca multiplica linhas.
    """

    tabela: str
    tipo: Literal["LEFT", "INNER"] = "LEFT"
    modo: Literal["todos", "primeiro"] = "todos"
    condicoes: list[Condicao] = Field(min_length=1, max_length=8)
    condicoes_fixas: list[CondicaoFixa] = Field(default_factory=list, max_length=8)


class Filtro(BaseModel):
    tabela: str
    coluna: str
    operador: Operador = "="
    valor: str | None = Field(default=None, max_length=200)


class Origem(BaseModel):
    tipo: Literal["campo", "fixo", "vazio"]
    tabela: str | None = None
    coluna: str | None = None
    valor: str | None = Field(default=None, max_length=500)


class Mapeamento(BaseModel):
    tabela_principal: str | None = None
    juncoes: list[Juncao] = Field(default_factory=list, max_length=20)
    filtros: list[Filtro] = Field(default_factory=list, max_length=20)
    campos: dict[str, Origem] = Field(default_factory=dict)
    envio: dict[str, bool] = Field(default_factory=dict)  # variável de envio opcional → enviar?
    csosn_para_cst: dict[str, str] = Field(default_factory=dict)

    def tabelas(self) -> list[str]:
        """Tabelas incluídas na consulta, na ordem (principal primeiro)."""
        base = [self.tabela_principal] if self.tabela_principal else []
        return base + [j.tabela for j in self.juncoes]


class ProblemaMapeamento(BaseModel):
    nivel: Literal["erro", "aviso"]
    mensagem: str
    variavel: str | None = None


def _tem_coluna(schema: Schema, tabela: str, coluna: str | None) -> bool:
    rel = schema.get(tabela)
    return bool(rel and coluna and rel.column(coluna))


def validar_estrutura(schema: Schema, m: Mapeamento, variaveis: list[Variavel]) -> list[ProblemaMapeamento]:
    """Confere o mapeamento contra o banco e o template (sem consultar dados)."""
    p: list[ProblemaMapeamento] = []

    def erro(msg: str, var: str | None = None) -> None:
        p.append(ProblemaMapeamento(nivel="erro", mensagem=msg, variavel=var))

    def aviso(msg: str, var: str | None = None) -> None:
        p.append(ProblemaMapeamento(nivel="aviso", mensagem=msg, variavel=var))

    if not m.tabela_principal:
        erro("Escolha a tabela principal (cada registro dela vira uma linha da planilha).")
        return p
    if schema.get(m.tabela_principal) is None:
        erro(f"Tabela principal não encontrada no banco: {m.tabela_principal}")
        return p

    incluidas = [m.tabela_principal]
    primeiro = {j.tabela for j in m.juncoes if j.modo == "primeiro"}
    for j in m.juncoes:
        if schema.get(j.tabela) is None:
            erro(f"Tabela do relacionamento não encontrada: {j.tabela}")
            continue
        if j.tabela in incluidas:
            erro(f"A tabela {j.tabela} foi incluída mais de uma vez.")
            continue
        for c in j.condicoes:
            if c.tabela_origem in primeiro and j.modo != "primeiro":
                erro(
                    f"Relacionamento com {j.tabela}: ela se liga a {c.tabela_origem}, que usa \"só o primeiro "
                    f"registro\"; {j.tabela} também precisa usar \"só o primeiro registro\"."
                )
            elif c.tabela_origem not in incluidas:
                erro(f"Relacionamento com {j.tabela}: a tabela {c.tabela_origem} ainda não está na consulta.")
            elif not _tem_coluna(schema, c.tabela_origem, c.coluna_origem):
                erro(f"Coluna não encontrada: {c.tabela_origem}.{c.coluna_origem}")
            if not _tem_coluna(schema, j.tabela, c.coluna_destino):
                erro(f"Coluna não encontrada: {j.tabela}.{c.coluna_destino}")
        for cf in j.condicoes_fixas:
            if not _tem_coluna(schema, j.tabela, cf.coluna):
                erro(f"Coluna não encontrada: {j.tabela}.{cf.coluna}")
        incluidas.append(j.tabela)

    for f in m.filtros:
        if f.tabela in primeiro:
            erro(f"Filtro em {f.tabela}: tabelas com \"só o primeiro registro\" não aceitam filtro.")
        elif f.tabela not in incluidas:
            erro(f"Filtro em {f.tabela}, que não está na consulta.")
        elif not _tem_coluna(schema, f.tabela, f.coluna):
            erro(f"Coluna do filtro não encontrada: {f.tabela}.{f.coluna}")
        elif f.operador not in OPERADORES_SEM_VALOR and f.valor is None:
            erro(f"Informe o valor do filtro em {f.tabela}.{f.coluna}.")

    chaves = {v.chave: v for v in variaveis}
    for chave, o in m.campos.items():
        v = chaves.get(chave)
        if v is None:
            aviso(f"A variável {chave} não existe no template atual e será ignorada.", chave)
            continue
        if o.tipo == "campo":
            if o.tabela not in incluidas:
                erro(f"{v.cabecalho}: a tabela {o.tabela} não está na consulta.", chave)
            elif not _tem_coluna(schema, o.tabela, o.coluna):  # type: ignore[arg-type]
                erro(f"{v.cabecalho}: coluna não encontrada {o.tabela}.{o.coluna}", chave)
        elif o.tipo == "fixo" and (o.valor is None or o.valor == ""):
            erro(f"{v.cabecalho}: informe o valor fixo.", chave)

    for v in variaveis:
        o = m.campos.get(v.chave)
        sem_origem = o is None or o.tipo == "vazio"
        if v.obrigatorio and sem_origem and not (v.padrao or v.gerar_sequencia):
            erro(f"{v.cabecalho} é obrigatória e não tem campo associado.", v.chave)

    return p


def variaveis_preenchidas(m: Mapeamento, variaveis: list[Variavel]) -> list[str]:
    """Variáveis que terão valor: mapeadas, fixas, ou com padrão/numeração automática."""
    out = []
    for v in variaveis:
        o = m.campos.get(v.chave)
        if (o and o.tipo in ("campo", "fixo")) or v.padrao or v.gerar_sequencia:
            out.append(v.chave)
    return out
