import { describe, expect, it } from 'vitest';
import type { TemplateVariable } from '../../types/api';
import { describeRules } from './rules';

const v = (regras: TemplateVariable['regras'], extra: Partial<TemplateVariable> = {}): TemplateVariable => ({
  chave: 'x',
  coluna: 'B',
  cabecalho: 'x',
  descricao: null,
  tipo: 'texto',
  obrigatorio: false,
  vazio_significa: null,
  regras,
  observacao: null,
  exemplo: null,
  ...extra,
});

describe('describeRules', () => {
  it('descreve códigos numéricos', () => {
    expect(describeRules(v({ somente_digitos: true, comprimentos: [8, 13, 14] }))).toEqual(['8/13/14 dígitos']);
  });
  it('descreve números, listas e vazio', () => {
    expect(describeRules(v({ casas_decimais: 2, minimo: '0' }, { vazio_significa: 'seção GERAL' }))).toEqual([
      'até 2 casas',
      '≥ 0',
      'vazio = seção GERAL',
    ]);
    expect(describeRules(v({ valores: ['T', 'F'] }))).toEqual(['T | F']);
    expect(describeRules(v({ separador: ';', unico: true }))).toEqual(['vários, separados por ";"', 'não pode repetir']);
  });
});
