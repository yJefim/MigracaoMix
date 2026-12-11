"""Aplica um mapeamento padrão (preset) de um sistema ao banco conectado.

O preset diz QUAIS tabelas e campos usar. As ligações entre as tabelas são montadas
assim, para cada tabela, na ordem do preset:
1. pela chave primária da tabela: cada coluna da chave que existe com o mesmo nome em
   uma tabela já incluída vira condição de ligação (ex.: GRUPO com chave
   SECCOD+GRPCOD liga pelas duas colunas do PRODUTO);
2. se a chave primária não ligar nada, pelas colunas informadas em ``chaves``
   (ex.: PRODUTOAUX liga por PROCOD).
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

    incluidas: list[Relation] = [principal]  # tabelas que podem servir de ligação
    juncoes: list[Juncao] = []
    por_nome: dict[str, Relation] = {principal.name.upper(): principal}

    for tp in preset.tabelas:
        rel = _rel(schema, tp.tabela)
        if rel is None:
            info("aviso", f"Tabela {tp.tabela} não existe neste banco; os campos dela ficarão sem origem.")
            continue

        def ligar(colunas: list[str]) -> list[Condicao]:
            conds = []
            for col in colunas:
                destino = _col(rel, col)
                origem = next((t for t in incluidas if _col(t, col)), None) if destino else None
                if origem:
                    conds.append(
                        Condicao(tabela_origem=origem.name, coluna_origem=_col(origem, col), coluna_destino=destino)  # type: ignore[arg-type]
                    )
            return conds

        condicoes = ligar(list(rel.primary_key)) or ligar(tp.chaves)
        if not condicoes:
            info(
                "erro",
                f"Não foi possível ligar {rel.name} automaticamente (nenhuma coluna em comum com a chave). "
                "Configure a ligação em Relacionamentos.",
            )
            continue

        juncoes.append(Juncao(tabela=rel.name, modo=tp.modo, condicoes=condicoes))
        por_nome[rel.name.upper()] = rel
        if tp.modo == "todos":
            incluidas.append(rel)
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
    return [r.name for nome in preset.nomes_tabelas() if (r := _rel(schema, nome))]
