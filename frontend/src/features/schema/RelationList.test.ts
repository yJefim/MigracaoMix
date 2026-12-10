import { describe, expect, it } from 'vitest';
import type { RelationSummary } from '../../types/api';
import { filterRelations } from './RelationList';

const r = (name: string, kind: RelationSummary['kind'] = 'tabela', description: string | null = null): RelationSummary => ({
  name,
  kind,
  description,
  columns: 1,
  has_primary_key: true,
  foreign_keys: 0,
  referenced_by: 0,
});

const all = [r('CLIENTES', 'tabela', 'Cadastro de clientes'), r('PRODUTOS'), r('V_VENDAS', 'view'), r('NOTAS_FISCAIS', 'tabela', 'Emissão de notas')];

describe('filterRelations', () => {
  it('busca por nome sem diferenciar maiúsculas', () => {
    expect(filterRelations(all, 'produ', 'todas', []).map((x) => x.name)).toEqual(['PRODUTOS']);
  });
  it('busca na descrição ignorando acentos', () => {
    expect(filterRelations(all, 'emissao', 'todas', []).map((x) => x.name)).toEqual(['NOTAS_FISCAIS']);
  });
  it('filtra tabelas, views e selecionadas', () => {
    expect(filterRelations(all, '', 'views', []).map((x) => x.name)).toEqual(['V_VENDAS']);
    expect(filterRelations(all, '', 'tabelas', [])).toHaveLength(3);
    expect(filterRelations(all, '', 'selecionadas', ['PRODUTOS']).map((x) => x.name)).toEqual(['PRODUTOS']);
  });
});
