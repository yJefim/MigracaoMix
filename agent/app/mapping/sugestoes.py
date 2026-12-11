"""Sugestões automáticas — sempre revisadas e confirmadas pelo usuário.

Relacionamentos:
1. chaves estrangeiras declaradas no banco entre tabelas da consulta e outras tabelas;
2. por nome: coluna de uma tabela com o mesmo nome da chave primária (de uma coluna)
   de outra tabela — ex.: ``PRODUTO.SEC_COD`` → ``SECAO.SEC_COD``. Nomes iguais NÃO
   garantem a mesma informação, por isso essas vêm marcadas como "por nome".

Campos: compara o nome das colunas com sinônimos de cada variável (ex.: ``preco`` →
PRECO, PRVENDA, VLR_VENDA…). Prefere colunas da tabela principal.
"""

from __future__ import annotations

import re
import unicodedata

from app.firebird.metadata import Schema
from app.mapping.modelo import Mapeamento
from app.perfis.modelo import Variavel

# Sinônimos por variável (nomes de colunas comuns em sistemas de PDV/ERP).
SINONIMOS: dict[str, list[str]] = {
    "codigo": ["codigo", "cod", "cod produto", "codproduto", "pro cod", "procod", "id produto", "id"],
    "descricao": ["descricao", "descr", "desc", "nome", "pro descricao", "prodescricao", "descricao produto"],
    "gtin_ean": ["ean", "gtin", "cod barra", "codbarra", "cod barras", "codbarras", "codigo barras", "codigobarras", "barras"],
    "embalagem": ["unidade", "und", "un", "embalagem", "unid", "sigla unidade"],
    "ncm": ["ncm", "cod ncm", "codncm", "classificacao fiscal"],
    "cest": ["cest", "cod cest", "codcest"],
    "preco": ["preco", "preco venda", "precovenda", "prvenda", "pr venda", "vlr venda", "valor venda", "venda"],
    "cst": ["cst", "cst icms", "csticms", "csosn", "sit trib", "situacao tributaria", "cst csosn"],
    "solicitar_balanca": ["balanca", "pesavel", "pesado", "usa balanca", "solicita balanca"],
    "exportar_balanca": ["exporta balanca", "exportar balanca", "envia balanca", "balanca"],
    "custo_unitario": ["custo", "preco custo", "precocusto", "prcusto", "vlr custo", "custo unitario"],
    "estoque": ["estoque", "saldo", "qtd estoque", "quantidade", "qtd", "estoque atual"],
    "referencia": ["referencia", "ref", "cod referencia", "codfab", "cod fabricante"],
    "secao": ["secao", "sec descricao", "secdescricao", "departamento", "depto"],
    "grupo": ["grupo", "grp descricao", "grupo descricao", "familia"],
    "subgrupo": ["subgrupo", "sub grupo", "sgr descricao"],
    "marca": ["marca", "fabricante"],
    "peso": ["peso", "peso bruto", "peso liquido"],
    "dias_validade": ["validade", "dias validade", "prazo validade"],
    "cst_pis_cofins": ["cst pis", "cst cofins", "cstpis", "cstcofins"],
    "cst_ipi": ["cst ipi", "cstipi"],
    "perc_ipi": ["ipi", "aliq ipi", "perc ipi", "aliquota ipi"],
    "perc_pis": ["pis", "aliq pis", "perc pis"],
    "perc_cofins": ["cofins", "aliq cofins", "perc cofins"],
    "perc_icms": ["icms", "aliq icms", "aliquota icms", "perc icms"],
    "perc_reducao_icms": ["reducao", "red icms", "reducao icms", "base reduzida"],
    "estoque_minimo": ["estoque minimo", "est minimo", "minimo"],
    "estoque_maximo": ["estoque maximo", "est maximo", "maximo"],
    "observacoes": ["obs", "observacao", "observacoes"],
    "origem": ["origem", "origem mercadoria", "orig"],
    "nat_receita_pis_cofins": ["natureza receita", "nat receita", "natrec"],
}


def norm(texto: str) -> str:
    t = unicodedata.normalize("NFD", texto)
    t = "".join(ch for ch in t if unicodedata.category(ch) != "Mn").lower()
    return re.sub(r"[^a-z0-9]+", " ", t).strip()


def _pontuacao(coluna: str, termos: list[str]) -> int:
    n = norm(coluna)
    compacto = n.replace(" ", "")
    melhor = 0
    for i, termo in enumerate(termos):
        t = norm(termo)
        peso = 100 - i  # sinônimos do começo da lista valem mais
        if n == t or compacto == t.replace(" ", ""):
            melhor = max(melhor, peso + 100)
        elif re.search(rf"(^| ){re.escape(t)}($| )", n):
            melhor = max(melhor, peso + 50)
        elif len(t) >= 4 and t.replace(" ", "") in compacto:
            melhor = max(melhor, peso)
    return melhor


# Variáveis que podem usar a mesma coluna de outra (a mesma informação vale para as duas).
PODE_REPETIR_COLUNA = {"exportar_balanca"}


def sugerir_campos(schema: Schema, m: Mapeamento, variaveis: list[Variavel]) -> list[dict]:
    tabelas = [t for t in m.tabelas() if schema.get(t)]
    usadas: set[tuple[str, str]] = set()
    sugestoes = []
    for v in variaveis:
        if m.campos.get(v.chave):
            continue  # já decidido pelo usuário
        termos = SINONIMOS.get(v.chave) or [v.chave.replace("_", " "), v.cabecalho]
        candidatos = []
        for ordem, t in enumerate(tabelas):
            for c in schema.get(t).columns:  # type: ignore[union-attr]
                pts = _pontuacao(c.name, termos)
                if pts:
                    candidatos.append((pts - ordem * 5, t, c.name))
        candidatos.sort(key=lambda x: -x[0])
        livre = lambda t, c: v.chave in PODE_REPETIR_COLUNA or (t, c) not in usadas  # noqa: E731
        escolha = next(((t, c) for _, t, c in candidatos if livre(t, c)), None)
        if escolha:
            usadas.add(escolha)
            sugestoes.append({"variavel": v.chave, "tabela": escolha[0], "coluna": escolha[1]})
    return sugestoes


def sugerir_juncoes(schema: Schema, m: Mapeamento) -> list[dict]:
    incluidas = [t for t in m.tabelas() if schema.get(t)]
    sugestoes: list[dict] = []
    vistas: set[tuple] = set()

    def add(origem: str, col_origem: list[str], destino: str, col_destino: list[str], motivo: str) -> None:
        chave = (origem, tuple(col_origem), destino, tuple(col_destino))
        if destino in incluidas or chave in vistas:
            return
        vistas.add(chave)
        sugestoes.append(
            {
                "tabela": destino,
                "condicoes": [
                    {"tabela_origem": origem, "coluna_origem": a, "coluna_destino": b}
                    for a, b in zip(col_origem, col_destino)
                ],
                "motivo": motivo,
            }
        )

    for fk in schema.foreign_keys:
        if fk.table in incluidas:
            add(fk.table, list(fk.columns), fk.ref_table, list(fk.ref_columns), "chave estrangeira declarada")
        if fk.ref_table in incluidas:
            add(fk.ref_table, list(fk.ref_columns), fk.table, list(fk.columns), "chave estrangeira declarada")

    pk_unica = {
        r.primary_key[0]: r.name
        for r in schema.relations.values()
        if len(r.primary_key) == 1 and r.kind == "tabela"
    }
    for t in incluidas:
        rel = schema.get(t)
        for c in rel.columns:  # type: ignore[union-attr]
            destino = pk_unica.get(c.name)
            if destino and destino != t:
                add(t, [c.name], destino, [c.name], "mesmo nome de coluna (confirme)")
    return sugestoes
