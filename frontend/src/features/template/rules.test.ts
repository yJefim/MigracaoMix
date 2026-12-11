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
  it('descreve a limpeza do código de barras', () => {
    expect(describeRules(v({ somente_digitos: true, comprimentos: [8, 13, 14] }, { somente_numeros: true, completar_ate_padrao: true }))).toEqual([
      '8/13/14 dígitos',
      'remove letras e símbolos',
      'completa com zeros até o padrão',
    ]);
  });
  it('descreve as transformações', () => {
    expect(describeRules(v({ casas_decimais: 2, minimo: '0' }, { casas_fixas: 2 }))).toEqual(['sempre 2 casas', '≥ 0']);
    expect(describeRules(v({ somente_digitos: true, comprimentos: [8] }, { completar_zeros: 8 }))).toEqual([
      '8 dígitos',
      'completa com zeros até 8',
    ]);
    expect(describeRules(v({}, { padrao: 'GERAL', vazio_significa: 'seção GERAL' }))).toEqual(['vazio → GERAL']);
    expect(describeRules(v({ unico: true }, { gerar_sequencia: true }))).toEqual(['não pode repetir', 'vazio → numera 1, 2, 3…']);
    expect(describeRules(v({}, { conversao: 'csosn_cst', envio_opcional: true }))).toEqual([
      'converte CSOSN → CST',
      'envio opcional',
    ]);
  });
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
