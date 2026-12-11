import type { Join, Mapping, Source } from '../../types/api';

export const EMPTY_MAPPING: Mapping = {
  tabela_principal: null,
  juncoes: [],
  filtros: [],
  campos: {},
  envio: {},
  csosn_para_cst: {},
};

/** Tabelas da consulta, principal primeiro. */
export function includedTables(m: Mapping): string[] {
  return m.tabela_principal ? [m.tabela_principal, ...m.juncoes.map((j) => j.tabela)] : [];
}

/** Trocar a tabela principal reinicia relacionamentos, filtros e campos ligados às tabelas antigas. */
export function setMainTable(m: Mapping, tabela: string | null): Mapping {
  if (tabela === m.tabela_principal) return m;
  const campos = Object.fromEntries(Object.entries(m.campos).filter(([, o]) => o.tipo !== 'campo'));
  return { ...m, tabela_principal: tabela, juncoes: [], filtros: [], campos };
}

/** Remove uma junção e tudo que dependia dela (junções seguintes que a usam, filtros e campos). */
export function removeJoin(m: Mapping, tabela: string): Mapping {
  const removed = new Set([tabela]);
  const juncoes: Join[] = [];
  for (const j of m.juncoes) {
    if (removed.has(j.tabela) || j.condicoes.some((c) => removed.has(c.tabela_origem))) removed.add(j.tabela);
    else juncoes.push(j);
  }
  const campos = Object.fromEntries(
    Object.entries(m.campos).filter(([, o]) => !(o.tipo === 'campo' && o.tabela && removed.has(o.tabela))),
  );
  return { ...m, juncoes, filtros: m.filtros.filter((f) => !removed.has(f.tabela)), campos };
}

export function setField(m: Mapping, chave: string, origem: Source | null): Mapping {
  const campos = { ...m.campos };
  if (origem) campos[chave] = origem;
  else delete campos[chave];
  return { ...m, campos };
}

/** Valor do Select de origem: "", "__fixo__", "__vazio__" ou "TABELA\u0000COLUNA". */
export const SEP = '\u0000';
export function sourceToValue(o: Source | undefined): string {
  if (!o) return '';
  if (o.tipo === 'fixo') return '__fixo__';
  if (o.tipo === 'vazio') return '__vazio__';
  return `${o.tabela}${SEP}${o.coluna}`;
}

export function valueToSource(v: string | null, previous?: Source): Source | null {
  if (!v) return null;
  if (v === '__fixo__') return { tipo: 'fixo', valor: previous?.tipo === 'fixo' ? previous.valor : '' };
  if (v === '__vazio__') return { tipo: 'vazio' };
  const [tabela, coluna] = v.split(SEP);
  return { tipo: 'campo', tabela, coluna };
}

export const CST_OPCOES = ['00', '10', '20', '30', '40', '41', '50', '51', '60', '70', '90'];

/** Muda o modo de uma junção. "Só o primeiro" passa também para as tabelas ligadas a ela. */
export function setJoinMode(m: Mapping, tabela: string, modo: Join['modo']): Mapping {
  const alvo = new Set([tabela]);
  if (modo === 'primeiro') {
    let mudou = true;
    while (mudou) {
      mudou = false;
      for (const j of m.juncoes) {
        if (!alvo.has(j.tabela) && j.condicoes.some((c) => alvo.has(c.tabela_origem))) {
          alvo.add(j.tabela);
          mudou = true;
        }
      }
    }
  }
  return { ...m, juncoes: m.juncoes.map((j) => (alvo.has(j.tabela) ? { ...j, modo } : j)) };
}
