"""Aplica um mapeamento padrão (preset) de um sistema ao banco conectado.

O preset diz QUAIS tabelas e campos usar. As ligações entre as tabelas são montadas
assim, para cada tabela, na ordem do preset:
1. pela chave primária da tabela: cada coluna da chave que existe com o mesmo nome em
   uma tabela já incluída vira condição de ligação (ex.: GRUPO com chave
   SECCOD+GRPCOD liga pelas duas colunas do PRODUTO);
Regra: as ``chaves`` do preset garantem a ligação (ex.: TRIBUTACAO por TRBID,
PRODUTOAUX por PROCOD). Quando a chave primária real da tabela contém essas chaves e
mais colunas ligáveis (ex.: GRUPO com SECCOD + GRPCOD), ela é usada, por ser mais
precisa.
Se nenhuma ligação for encontrada, a tabela fica de fora e o relatório explica — o
usuário completa em "Relacionamentos".

Nomes são comparados sem diferenciar maiúsculas/minúsculas.
"""

from __future__ import annotations

from app.firebird.metadata import Relation, Schema
from app.mapping.modelo import Condicao, Juncao, Mapeamento, Origem
from app.perfis.modelo import Variavel
from app.sistemas.modelo import Preset


def _rel(schema: Schema, nome: str) -> Relation | None:
    alvo = nome.upper()
    return next((r for r in schema.relations.values() if r.name.upper() == alvo), None)


def _col(rel: Relation, nome: str) -> str | None:
    alvo = nome.upper()
    return next((c.name for c in rel.columns if c.name.upper() == alvo), None)


def aplicar_preset(schema: Schema, preset: Preset, variaveis: list[Variavel]) -> tuple[Mapeamento, list[dict]]:
    rel_dict: list[dict] = []

    def info(nivel: str, msg: str) -> None:
        rel_dict.append({"nivel": nivel, "mensagem": msg})

    principal = _rel(schema, preset.tabela_principal)
    if principal is None:
        info("erro", f"Tabela principal {preset.tabela_principal} não encontrada neste banco.")
        return Mapeamento(), rel_dict

    incluidas: list[Relation] = [principal]  # tabelas "todos os registros" (servem de ligação para qualquer uma)
    primeiras: list[Relation] = []  # tabelas "só o primeiro" (só servem de ligação para outra "só o primeiro")
    juncoes: list[Juncao] = []
    por_nome: dict[str, Relation] = {principal.name.upper(): principal}

    for tp in preset.tabelas:
        rel = next((r for nome in [tp.tabela, *tp.alternativas] if (r := _rel(schema, nome))), None)
        if rel is not None and tp.tabela.upper() != rel.name.upper():
            por_nome[tp.tabela.upper()] = rel  # campos do preset usam o nome principal
        if rel is None:
            info("aviso", f"Tabela {tp.tabela} não existe neste banco; os campos dela ficarão sem origem.")
            continue

        def ligar(colunas: list[str]) -> list[Condicao]:
            conds = []
            for col in colunas:
                destino = _col(rel, col)
                candidatas = incluidas + (primeiras if tp.modo == "primeiro" else [])
                origem = next((t for t in candidatas if _col(t, col)), None) if destino else None
                if origem:
                    conds.append(
                        Condicao(tabela_origem=origem.name, coluna_origem=_col(origem, col), coluna_destino=destino)  # type: ignore[arg-type]
                    )
            return conds

        # Chaves do preset garantem a ligação; a chave primária real é usada quando é mais
        # completa e contém essas chaves (ex.: GRUPO com SECCOD + GRPCOD).
        por_chave = ligar(tp.chaves)
        por_pk = ligar(list(rel.primary_key))
        destino_chaves = {c.coluna_destino.upper() for c in por_chave}
        destino_pk = {c.coluna_destino.upper() for c in por_pk}
        if por_pk and destino_chaves <= destino_pk:
            condicoes = por_pk
        else:
            condicoes = por_chave or por_pk
        if not condicoes:
            info(
                "erro",
                f"Não foi possível ligar {rel.name} automaticamente (nenhuma coluna em comum com a chave). "
                "Configure a ligação em Relacionamentos.",
            )
            continue

        juncoes.append(Juncao(tabela=rel.name, modo=tp.modo, condicoes=condicoes))
        por_nome[rel.name.upper()] = rel
        (incluidas if tp.modo == "todos" else primeiras).append(rel)
        ligacao = " e ".join(f"{c.tabela_origem}.{c.coluna_origem}" for c in condicoes)
        extra = f" — {tp.motivo}" if tp.motivo else ""
        info("ok", f"{rel.name} ligada por {ligacao}{extra}")

    chaves = {v.chave for v in variaveis}
    campos: dict[str, Origem] = {}
    for var, ref in preset.campos.items():
        if var not in chaves:
            continue
        tabela, _, coluna = ref.partition(".")
        rel = por_nome.get(tabela.upper())
        if rel is None:
            info("aviso", f"{var}: tabela {tabela} não está na consulta; variável sem origem.")
            continue
        col = _col(rel, coluna)
        if col is None:
            info("aviso", f"{var}: coluna {rel.name}.{coluna} não existe neste banco; variável sem origem.")
            continue
        campos[var] = Origem(tipo="campo", tabela=rel.name, coluna=col)

    info("ok", f"{len(campos)} variáveis associadas automaticamente.")
    return Mapeamento(tabela_principal=principal.name, juncoes=juncoes, campos=campos), rel_dict


def tabelas_do_preset(schema: Schema, preset: Preset) -> list[str]:
    """Nomes reais (no banco) das tabelas que o preset usa."""
    nomes = [[preset.tabela_principal]] + [[t.tabela, *t.alternativas] for t in preset.tabelas]
    reais = []
    for opcoes in nomes:
        rel = next((r for n in opcoes if (r := _rel(schema, n))), None)
        if rel:
            reais.append(rel.name)
    return reais
