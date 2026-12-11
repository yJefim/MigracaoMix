import { describe, expect, it } from 'vitest';
import type { Mapping } from '../../types/api';
import { EMPTY_MAPPING, includedTables, removeJoin, setField, setJoinMode, setMainTable, sourceToValue, valueToSource } from './mappingUtils';

const base: Mapping = {
  ...EMPTY_MAPPING,
  tabela_principal: 'PRODUTO',
  juncoes: [
    { tabela: 'SECAO', tipo: 'LEFT', modo: 'todos', condicoes: [{ tabela_origem: 'PRODUTO', coluna_origem: 'SEC_COD', coluna_destino: 'SEC_COD' }], condicoes_fixas: [] },
    { tabela: 'GRUPO', tipo: 'LEFT', modo: 'todos', condicoes: [{ tabela_origem: 'SECAO', coluna_origem: 'GRP', coluna_destino: 'GRP' }], condicoes_fixas: [] },
  ],
  filtros: [{ tabela: 'SECAO', coluna: 'ATIVA', operador: '=', valor: 'S' }],
  campos: {
    descricao: { tipo: 'campo', tabela: 'PRODUTO', coluna: 'PRO_DESCRICAO' },
    secao: { tipo: 'campo', tabela: 'SECAO', coluna: 'SEC_DESCRICAO' },
    grupo: { tipo: 'campo', tabela: 'GRUPO', coluna: 'GRP_DESCRICAO' },
    marca: { tipo: 'fixo', valor: 'X' },
  },
};

describe('mapeamento', () => {
  it('lista as tabelas incluídas', () => {
    expect(includedTables(base)).toEqual(['PRODUTO', 'SECAO', 'GRUPO']);
  });
  it('remover uma junção remove as dependentes, filtros e campos', () => {
    const m = removeJoin(base, 'SECAO');
    expect(includedTables(m)).toEqual(['PRODUTO']);
    expect(m.filtros).toEqual([]);
    expect(Object.keys(m.campos).sort()).toEqual(['descricao', 'marca']);
  });
  it('trocar a tabela principal mantém só valores fixos', () => {
    const m = setMainTable(base, 'OUTRA');
    expect(m.juncoes).toEqual([]);
    expect(Object.keys(m.campos)).toEqual(['marca']);
    expect(setMainTable(base, 'PRODUTO')).toBe(base);
  });
  it('converte a origem para o valor do seletor e de volta', () => {
    for (const o of Object.values(base.campos)) {
      const back = valueToSource(sourceToValue(o), o);
      expect(back).toEqual(o.tipo === 'fixo' ? { tipo: 'fixo', valor: 'X' } : o);
    }
    expect(valueToSource(null)).toBeNull();
    expect(setField(base, 'marca', null).campos.marca).toBeUndefined();
  });
  it('"só o primeiro" passa para as tabelas ligadas', () => {
    const m = setJoinMode(base, 'SECAO', 'primeiro');
    expect(m.juncoes.map((j) => j.modo)).toEqual(['primeiro', 'primeiro']);
    expect(setJoinMode(m, 'GRUPO', 'todos').juncoes.map((j) => j.modo)).toEqual(['primeiro', 'todos']);
  });
});
