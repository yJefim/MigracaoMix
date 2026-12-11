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
    parametros: list[str]  # do SELECT (subconsultas + junções + filtros, na ordem do texto)
    parametros_principal: list[str]
    parametros_contagem: list[str]  # da contagem e da detecção de duplicados (junções + filtros)
    colunas: list[tuple[str, str]]  # (tabela, coluna) na ordem de C0, C1…
    chave: list[str] = field(default_factory=list)  # colunas da PK da principal (K0…)
    duplicados: str | None = None  # quantos registros da principal aparecem mais de uma vez
    maximo_por_registro: str | None = None  # maior número de linhas de um mesmo registro

    def com_limite(self, n: int) -> str:
        return self.select.replace("SELECT ", f"SELECT FIRST {int(n)} ", 1)

    def indice(self, tabela: str, coluna: str) -> int:
        return self.colunas.index((tabela, coluna))


def montar(schema: Schema, m: Mapeamento) -> Consulta:
    """Supõe o mapeamento já validado por ``validar_estrutura``."""
    alias = {m.tabela_principal: "t0"}
    for i, j in enumerate(m.juncoes, start=1):
        alias[j.tabela] = f"t{i}"
    primeiro = {j.tabela: j for j in m.juncoes if j.modo == "primeiro"}

    colunas: list[tuple[str, str]] = []
    for o in m.campos.values():
        if o.tipo == "campo" and o.tabela in alias and (o.tabela, o.coluna) not in colunas:
            colunas.append((o.tabela, o.coluna))  # type: ignore[arg-type]

    principal = schema.get(m.tabela_principal)  # type: ignore[arg-type]
    chave = list(principal.primary_key) if principal else []

    sel: list[str] = []
    params_sel: list[str] = []
    for i, (t, c) in enumerate(colunas):
        if t in primeiro:
            sub, ps = _subconsulta(schema, primeiro, [j.tabela for j in m.juncoes], alias, t, c)
            sel.append(f"{sub} AS C{i}")
            params_sel += ps
        else:
            sel.append(f"{alias[t]}.{q(c)} AS C{i}")
    sel += [f"t0.{q(c)} AS K{i}" for i, c in enumerate(chave)]
    if not sel:
        sel = ["1 AS VAZIO"]

    joins_sql: list[str] = []
    parametros: list[str] = []
    for j in m.juncoes:
        if j.modo == "primeiro":
            continue  # entra como subconsulta no SELECT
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
    maximo = None
    if chave and joins_sql:
        maximo = f"SELECT MAX(n) FROM (SELECT COUNT(*) AS n {origem}{clausula} GROUP BY {grupo}) d"
    for sql in (select, contagem, contagem_principal, duplicados, maximo):
        if sql:
            assert_read_only(sql)
    return Consulta(
        select=select,
        contagem=contagem,
        contagem_principal=contagem_principal,
        parametros=params_sel + parametros + params_where,
        parametros_principal=params_principal,
        parametros_contagem=parametros + params_where,
        colunas=colunas,
        chave=chave,
        duplicados=duplicados,
        maximo_por_registro=maximo,
    )


def _subconsulta(
    schema: Schema, primeiro: dict, ordem: list[str], alias: dict[str, str], tabela: str, coluna: str
) -> tuple[str, list[str]]:
    """Coluna de uma tabela "só o primeiro registro", como subconsulta.

    Se ela depende de outras tabelas "só o primeiro" (ex.: IMPOSTOS_FEDERAIS ligada à
    IMPOSTOS_FEDERAIS_PRODUTOS), a subconsulta inclui a cadeia inteira:
    ``(SELECT FIRST 1 sB.col FROM A sA JOIN B sB ON … WHERE <A ligada à consulta> ORDER BY …)``
    """
    necessarias: set[str] = set()
    pilha = [tabela]
    while pilha:
        t = pilha.pop()
        if t in necessarias:
            continue
        necessarias.add(t)
        pilha += [c.tabela_origem for c in primeiro[t].condicoes if c.tabela_origem in primeiro]
    cadeia = [t for t in ordem if t in necessarias]

    def s_(t: str) -> str:
        return f"s{alias[t][1:]}"

    def ref(t: str) -> str:
        return s_(t) if t in necessarias else alias[t]

    def condicoes(t: str) -> tuple[list[str], list[str]]:
        j = primeiro[t]
        cond = [f"{s_(t)}.{q(c.coluna_destino)} = {ref(c.tabela_origem)}.{q(c.coluna_origem)}" for c in j.condicoes]
        ps = []
        for cf in j.condicoes_fixas:
            cond.append(f"{s_(t)}.{q(cf.coluna)} = ?")
            ps.append(cf.valor)
        return cond, ps

    raiz = cadeia[0]
    params: list[str] = []
    sql = f"(SELECT FIRST 1 {s_(tabela)}.{q(coluna)} FROM {q(raiz)} {s_(raiz)}"
    for t in cadeia[1:]:  # parâmetros na ordem em que aparecem no texto
        cond, ps = condicoes(t)
        sql += f" JOIN {q(t)} {s_(t)} ON {' AND '.join(cond)}"
        params += ps
    cond, ps = condicoes(raiz)
    sql += f" WHERE {' AND '.join(cond)}"
    params += ps
    ordem_cols = []
    for t in cadeia:
        rel = schema.get(t)
        cols = list(rel.primary_key) if rel and rel.primary_key else [c.coluna_destino for c in primeiro[t].condicoes]
        ordem_cols += [f"{s_(t)}.{q(c)}" for c in cols]
    sql += f" ORDER BY {', '.join(ordem_cols)})"
    return sql, params
