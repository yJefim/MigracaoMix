"""Mapeamento da sessão: guardar, validar, prévia, valores distintos, CSOSN e salvos."""

from __future__ import annotations

import json
import re
import time
import unicodedata
from collections import Counter
from datetime import datetime, timezone
from pathlib import Path

from app.firebird.driver import ReadOnlyConnection
from app.firebird.metadata import Schema
from app.firebird.query_builder import quote_ident as q
from app.firebird.values import to_display
from app.mapping import consulta as consulta_mod
from app.mapping.modelo import Mapeamento, ProblemaMapeamento, validar_estrutura, variaveis_preenchidas
from app.perfis.modelo import Variavel
from app.perfis.transformacao import CSOSN, SUGESTAO_CSOSN_CST, Contexto, Sequencia, aplicar
from app.sessions.manager import Session

EXTRA_MAPPING = "mapping"
MAX_PREVIA = 200
MAX_VALORES = 200


class MapeamentoInvalido(ValueError):
    def __init__(self, problemas: list[ProblemaMapeamento]) -> None:
        super().__init__("; ".join(p.mensagem for p in problemas if p.nivel == "erro"))
        self.problemas = problemas


def obter(session: Session) -> Mapeamento:
    return session.extras.setdefault(EXTRA_MAPPING, Mapeamento())


def guardar(session: Session, m: Mapeamento) -> None:
    session.extras[EXTRA_MAPPING] = m


def _exigir_valido(schema: Schema, m: Mapeamento, variaveis: list[Variavel]) -> list[ProblemaMapeamento]:
    problemas = validar_estrutura(schema, m, variaveis)
    if any(p.nivel == "erro" for p in problemas):
        raise MapeamentoInvalido(problemas)
    return problemas


def _contexto(m: Mapeamento, usados_codigo: list = ()) -> Contexto:
    return Contexto(
        sequencias={"codigo": Sequencia(usados=usados_codigo)},
        csosn_para_cst=dict(m.csosn_para_cst),
        envio=dict(m.envio),
    )


def _valor_origem(m: Mapeamento, v: Variavel, row: tuple, cons: consulta_mod.Consulta):
    o = m.campos.get(v.chave)
    if o is None or o.tipo == "vazio":
        return None
    if o.tipo == "fixo":
        return o.valor
    return row[cons.indice(o.tabela, o.coluna)]  # type: ignore[arg-type]


# --------------------------------------------------------------------------- multiplicação
def diagnosticar_multiplicacao(conn: ReadOnlyConnection, schema: Schema, m: Mapeamento) -> list[dict]:
    """Para cada relacionamento "todos os registros", quantos registros da tabela principal
    ele multiplica e qual o máximo de linhas por registro."""
    todas = {j.tabela: j for j in m.juncoes}
    filtros_principal = [f for f in m.filtros if f.tabela == m.tabela_principal]
    resultado = []
    for j in m.juncoes:
        if j.modo != "todos":
            continue
        cadeia: list[str] = []
        pilha = [j.tabela]
        while pilha:  # a junção e as tabelas de que ela depende
            t = pilha.pop()
            if t in cadeia or t == m.tabela_principal:
                continue
            cadeia.append(t)
            pilha += [c.tabela_origem for c in todas[t].condicoes]
        juncoes = [x for x in m.juncoes if x.tabela in cadeia]
        if any(x.modo != "todos" for x in juncoes):
            continue
        parcial = Mapeamento(tabela_principal=m.tabela_principal, juncoes=juncoes, filtros=filtros_principal)
        cons = consulta_mod.montar(schema, parcial)
        if not cons.duplicados:
            continue
        _, r = conn.select(cons.duplicados, cons.parametros_contagem)
        afetados = int(r[0][0])
        if afetados:
            _, r = conn.select(cons.maximo_por_registro, cons.parametros_contagem)  # type: ignore[arg-type]
            resultado.append({"tabela": j.tabela, "registros": afetados, "maximo": int(r[0][0] or 0)})
    return resultado


def mensagem_multiplicacao(m: Mapeamento, diag: list[dict], total: int) -> str:
    if not diag:
        return (
            f"{total} registro(s) de {m.tabela_principal} aparecem em mais de uma linha por causa dos "
            "relacionamentos."
        )
    partes = [
        f"{d['tabela']} traz até {d['maximo']} registros para o mesmo {m.tabela_principal.lower()} "  # type: ignore[union-attr]
        f"({d['registros']} afetados)"
        for d in diag
    ]
    return (
        "Registros repetidos por relacionamento: " + "; ".join(partes) + ". No Mapeamento, mude essa tabela "
        "para \"Só o primeiro (1 por linha)\" ou acrescente uma condição fixa (ex.: loja 1)."
    )


# --------------------------------------------------------------------------- validação
def validar_completo(conn: ReadOnlyConnection, schema: Schema, m: Mapeamento, variaveis: list[Variavel]) -> dict:
    """Estrutura + contagens + detecção de registros multiplicados pelas junções."""
    problemas = validar_estrutura(schema, m, variaveis)
    resultado: dict = {"problemas": [p.model_dump() for p in problemas], "contagens": None}
    if any(p.nivel == "erro" for p in problemas):
        return resultado

    cons = consulta_mod.montar(schema, m)
    inicio = time.perf_counter()
    _, r1 = conn.select(cons.contagem, cons.parametros_contagem)
    _, r2 = conn.select(cons.contagem_principal, cons.parametros_principal)
    duplicados = 0
    if cons.duplicados:
        _, r3 = conn.select(cons.duplicados, cons.parametros_contagem)
        duplicados = int(r3[0][0])
    linhas, principal = int(r1[0][0]), int(r2[0][0])
    resultado["contagens"] = {
        "linhas": linhas,
        "registros_principal": principal,
        "registros_multiplicados": duplicados,
        "tempo_ms": round((time.perf_counter() - inicio) * 1000),
    }
    extra: list[ProblemaMapeamento] = []
    if duplicados:
        diag = diagnosticar_multiplicacao(conn, schema, m)
        resultado["multiplicacao"] = diag
        extra.append(ProblemaMapeamento(nivel="erro", mensagem=mensagem_multiplicacao(m, diag, duplicados)))
    elif not cons.chave and m.juncoes:
        extra.append(
            ProblemaMapeamento(
                nivel="aviso",
                mensagem=f"{m.tabela_principal} não tem chave primária: não é possível conferir duplicação.",
            )
        )
    if linhas == 0:
        extra.append(ProblemaMapeamento(nivel="aviso", mensagem="A consulta não retornou nenhum registro."))
    if linhas > 1_048_575:
        extra.append(ProblemaMapeamento(nivel="erro", mensagem="Mais linhas do que o Excel suporta em uma aba."))
    resultado["problemas"] += [p.model_dump() for p in extra]
    return resultado


# --------------------------------------------------------------------------- prévia
def previa(conn: ReadOnlyConnection, schema: Schema, m: Mapeamento, variaveis: list[Variavel], limite: int) -> dict:
    _exigir_valido(schema, m, variaveis)
    cons = consulta_mod.montar(schema, m)
    limite = max(1, min(int(limite), MAX_PREVIA))
    inicio = time.perf_counter()
    _, rows = conn.select(cons.com_limite(limite), cons.parametros)

    chaves = variaveis_preenchidas(m, variaveis)
    # Todas as colunas do template, na ordem do template; as sem origem ficam em branco.
    mostradas = sorted(variaveis, key=lambda v: _indice_coluna(v.coluna))
    codigo = next((v for v in variaveis if v.chave == "codigo"), None)
    usados = [_valor_origem(m, codigo, r, cons) for r in rows] if codigo else []
    ctx = _contexto(m, usados)

    linhas = []
    resumo: dict[str, dict[str, int]] = {v.chave: {"erros": 0, "avisos": 0, "ajustes": 0} for v in mostradas}
    for row in rows:
        celulas = []
        for v in mostradas:
            r = aplicar(v, _valor_origem(m, v, row, cons), ctx)
            erros = [p.mensagem for p in r.problemas if p.nivel == "erro"]
            avisos = [p.mensagem for p in r.problemas if p.nivel == "aviso"]
            resumo[v.chave]["erros"] += bool(erros)
            resumo[v.chave]["avisos"] += bool(avisos)
            resumo[v.chave]["ajustes"] += bool(r.ajustes)
            celulas.append(
                {"valor": _exibir(v, r.valor), "erros": erros, "avisos": avisos, "ajustes": r.ajustes}
            )
        linhas.append(celulas)
    return {
        "variaveis": [
            {"chave": v.chave, "coluna": v.coluna, "cabecalho": v.cabecalho, "preenchida": v.chave in chaves}
            for v in mostradas
        ],
        "linhas": linhas,
        "resumo": resumo,
        "sql": cons.com_limite(limite),
        "tempo_ms": round((time.perf_counter() - inicio) * 1000),
    }


def _exibir(v: Variavel, valor):
    """Valor como aparecerá na planilha: vazio é vazio; números com vírgula decimal."""
    if valor is None or valor == "":
        return None
    exibido = to_display(valor, scale=v.casas_fixas)
    if v.tipo in ("numero", "inteiro") and isinstance(exibido, str):
        return exibido.replace(".", ",")
    return exibido


def _indice_coluna(letra: str) -> int:
    """A → 1, Z → 26, AA → 27…"""
    n = 0
    for ch in letra:
        n = n * 26 + (ord(ch) - 64)
    return n


# --------------------------------------------------------------------------- valores
def valores_distintos(conn: ReadOnlyConnection, schema: Schema, tabela: str, coluna: str) -> dict:
    rel = schema.get(tabela)
    if rel is None or rel.column(coluna) is None:
        raise MapeamentoInvalido([ProblemaMapeamento(nivel="erro", mensagem=f"Coluna não encontrada: {tabela}.{coluna}")])
    sql = (
        f"SELECT FIRST {MAX_VALORES} t.{q(coluna)}, COUNT(*) FROM {q(tabela)} t "
        f"GROUP BY t.{q(coluna)} ORDER BY 2 DESC"
    )
    _, rows = conn.select(sql)
    return {"valores": [{"valor": to_display(v), "quantidade": int(n)} for v, n in rows], "limite": MAX_VALORES}


def _codigo(valor) -> str:
    if valor is None:
        return ""
    texto = str(valor).strip()
    return texto[:-2] if re.fullmatch(r"\d+\.0", texto) else texto


def csosn_encontrados(conn: ReadOnlyConnection, schema: Schema, m: Mapeamento) -> dict:
    """CSOSNs presentes no campo mapeado para o CST, com a quantidade de mercadorias."""
    o = m.campos.get("cst")
    if not o or o.tipo != "campo":
        return {"mapeado": False, "encontrados": [], "sugestao": SUGESTAO_CSOSN_CST, "atual": m.csosn_para_cst}
    rel = schema.get(o.tabela)  # type: ignore[arg-type]
    if rel is None or rel.column(o.coluna) is None:  # type: ignore[arg-type]
        raise MapeamentoInvalido([ProblemaMapeamento(nivel="erro", mensagem="Campo do CST não encontrado.")])
    sql = f"SELECT t.{q(o.coluna)}, COUNT(*) FROM {q(o.tabela)} t GROUP BY t.{q(o.coluna)}"  # type: ignore[arg-type]
    _, rows = conn.select(sql)
    contagem: Counter[str] = Counter()
    for valor, n in rows:
        contagem[_codigo(valor)] += int(n)
    encontrados = [{"csosn": c, "quantidade": contagem[c]} for c in sorted(contagem) if c in CSOSN]
    return {
        "mapeado": True,
        "campo": f"{o.tabela}.{o.coluna}",
        "encontrados": encontrados,
        "sugestao": SUGESTAO_CSOSN_CST,
        "atual": m.csosn_para_cst,
    }


# --------------------------------------------------------------------------- salvos
def _slug(nome: str) -> str:
    t = unicodedata.normalize("NFD", nome)
    t = "".join(ch for ch in t if unicodedata.category(ch) != "Mn").lower()
    return re.sub(r"[^a-z0-9]+", "-", t).strip("-")[:60] or "mapeamento"


class MapeamentosSalvos:
    """Mapeamentos reutilizáveis em disco. Guardam só a configuração: nada de dados
    extraídos, senhas ou caminhos de banco."""

    def __init__(self, pasta: Path) -> None:
        self.pasta = pasta

    def listar(self) -> list[dict]:
        if not self.pasta.exists():
            return []
        out = []
        for f in sorted(self.pasta.glob("*.json")):
            try:
                d = json.loads(f.read_text(encoding="utf-8"))
                out.append(
                    {"id": f.stem, "nome": d["nome"], "template": d.get("template"), "salvo_em": d.get("salvo_em")}
                )
            except (ValueError, KeyError, OSError):
                continue
        return out

    def salvar(self, nome: str, template: str | None, m: Mapeamento) -> dict:
        self.pasta.mkdir(parents=True, exist_ok=True)
        ident = _slug(nome)
        dados = {
            "nome": nome.strip(),
            "template": template,
            "salvo_em": datetime.now(timezone.utc).isoformat(),
            "mapeamento": m.model_dump(mode="json"),
        }
        (self.pasta / f"{ident}.json").write_text(json.dumps(dados, ensure_ascii=False, indent=2), encoding="utf-8")
        return {"id": ident, "nome": dados["nome"], "template": template, "salvo_em": dados["salvo_em"]}

    def carregar(self, ident: str) -> Mapeamento:
        f = self._arquivo(ident)
        return Mapeamento.model_validate(json.loads(f.read_text(encoding="utf-8"))["mapeamento"])

    def excluir(self, ident: str) -> None:
        self._arquivo(ident).unlink()

    def _arquivo(self, ident: str) -> Path:
        if not re.fullmatch(r"[a-z0-9-]{1,60}", ident):
            raise FileNotFoundError(ident)
        f = self.pasta / f"{ident}.json"
        if not f.is_file():
            raise FileNotFoundError(ident)
        return f
