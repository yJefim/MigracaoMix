"""Montagem do SELECT de extração a partir do mapeamento.

- A tabela principal recebe o apelido ``t0``; cada junção, ``t1``, ``t2``…
- Só as colunas mapeadas são lidas (cada uma uma vez), com apelidos ``C0``, ``C1``…
- A chave primária da principal entra como ``K0``, ``K1``… para ordenar e para detectar
  linhas duplicadas por junções.
- Valores de filtros e condições fixas vão como parâmetros (``?``).
- O resultado passa pelo ``sql_guard`` antes de ir ao Firebird.
"""

from __future__ import annotations

from dataclasses import dataclass, field

from app.firebird.metadata import Schema
from app.firebird.query_builder import quote_ident as q
from app.firebird.sql_guard import assert_read_only
from app.mapping.modelo import OPERADORES_SEM_VALOR, Mapeamento


@dataclass
class Consulta:
    select: str  # sem FIRST: use ``com_limite`` para prévia
    contagem: str  # COUNT(*) com junções e filtros
    contagem_principal: str  # COUNT(*) só da principal com filtros que não dependem de junções
    parametros: list[str]
    parametros_principal: list[str]
    colunas: list[tuple[str, str]]  # (tabela, coluna) na ordem de C0, C1…
    chave: list[str] = field(default_factory=list)  # colunas da PK da principal (K0…)
    duplicados: str | None = None  # quantos registros da principal aparecem mais de uma vez

    def com_limite(self, n: int) -> str:
        return self.select.replace("SELECT ", f"SELECT FIRST {int(n)} ", 1)

    def indice(self, tabela: str, coluna: str) -> int:
        return self.colunas.index((tabela, coluna))


def montar(schema: Schema, m: Mapeamento) -> Consulta:
    """Supõe o mapeamento já validado por ``validar_estrutura``."""
    alias = {m.tabela_principal: "t0"}
    for i, j in enumerate(m.juncoes, start=1):
        alias[j.tabela] = f"t{i}"

    colunas: list[tuple[str, str]] = []
    for o in m.campos.values():
        if o.tipo == "campo" and o.tabela in alias and (o.tabela, o.coluna) not in colunas:
            colunas.append((o.tabela, o.coluna))  # type: ignore[arg-type]

    principal = schema.get(m.tabela_principal)  # type: ignore[arg-type]
    chave = list(principal.primary_key) if principal else []

    sel = [f"{alias[t]}.{q(c)} AS C{i}" for i, (t, c) in enumerate(colunas)]
    sel += [f"t0.{q(c)} AS K{i}" for i, c in enumerate(chave)]
    if not sel:
        sel = ["1 AS VAZIO"]

    joins_sql: list[str] = []
    parametros: list[str] = []
    for j in m.juncoes:
        cond = [f"{alias[j.tabela]}.{q(c.coluna_destino)} = {alias[c.tabela_origem]}.{q(c.coluna_origem)}" for c in j.condicoes]
        for cf in j.condicoes_fixas:
            cond.append(f"{alias[j.tabela]}.{q(cf.coluna)} = ?")
            parametros.append(cf.valor)
        joins_sql.append(f"{j.tipo} JOIN {q(j.tabela)} {alias[j.tabela]} ON {' AND '.join(cond)}")

    where: list[str] = []
    where_principal: list[str] = []
    params_where: list[str] = []
    params_principal: list[str] = []
    for f in m.filtros:
        expr = f"{alias[f.tabela]}.{q(f.coluna)} {f.operador}"
        if f.operador not in OPERADORES_SEM_VALOR:
            expr += " ?"
            params_where.append(f.valor or "")
            if f.tabela == m.tabela_principal:
                params_principal.append(f.valor or "")
        where.append(expr)
        if f.tabela == m.tabela_principal:
            where_principal.append(expr)

    origem = f"FROM {q(m.tabela_principal)} t0"  # type: ignore[arg-type]
    if joins_sql:
        origem += " " + " ".join(joins_sql)
    clausula = f" WHERE {' AND '.join(where)}" if where else ""
    ordem = f" ORDER BY {', '.join(f't0.{q(c)}' for c in chave)}" if chave else ""

    select = f"SELECT {', '.join(sel)} {origem}{clausula}{ordem}"
    contagem = f"SELECT COUNT(*) {origem}{clausula}"
    contagem_principal = f"SELECT COUNT(*) FROM {q(m.tabela_principal)} t0" + (  # type: ignore[arg-type]
        f" WHERE {' AND '.join(where_principal)}" if where_principal else ""
    )
    duplicados = None
    if chave and joins_sql:
        grupo = ", ".join(f"t0.{q(c)}" for c in chave)
        duplicados = f"SELECT COUNT(*) FROM (SELECT {grupo} {origem}{clausula} GROUP BY {grupo} HAVING COUNT(*) > 1) d"
    for sql in (select, contagem, contagem_principal, duplicados):
        if sql:
            assert_read_only(sql)
    return Consulta(
        select=select,
        contagem=contagem,
        contagem_principal=contagem_principal,
        parametros=parametros + params_where,
        parametros_principal=params_principal,
        colunas=colunas,
        chave=chave,
        duplicados=duplicados,
    )
