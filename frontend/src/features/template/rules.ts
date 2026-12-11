import type { TemplateVariable } from '../../types/api';

export const TYPE_LABELS: Record<TemplateVariable['tipo'], string> = {
  texto: 'texto',
  numero: 'número',
  inteiro: 'inteiro',
  logico: 'lógico',
  lista: 'lista',
  data: 'data',
};

/** Regras da variável em frases curtas, para exibir como etiquetas. */
export function describeRules(v: TemplateVariable): string[] {
  const r = v.regras;
  const out: string[] = [];
  if (r.comprimentos?.length) {
    const n = r.comprimentos.join('/');
    out.push(r.somente_digitos ? `${n} dígitos` : `${n} caracteres`);
  } else if (r.somente_digitos) {
    out.push('só dígitos');
  }
  if (r.tamanho_max) out.push(`até ${r.tamanho_max} caracteres`);
  if (v.casas_fixas != null) out.push(`sempre ${v.casas_fixas} casas`);
  else if (r.casas_decimais != null) out.push(`até ${r.casas_decimais} casas`);
  if (r.minimo != null) out.push(`≥ ${Number(r.minimo).toLocaleString('pt-BR')}`);
  if (r.valores?.length) out.push(r.valores.join(' | '));
  if (r.separador) out.push(`vários, separados por "${r.separador}"`);
  if (r.unico) out.push('não pode repetir');
  if (v.somente_numeros) out.push('remove letras e símbolos');
  if (v.completar_zeros) out.push(`completa com zeros até ${v.completar_zeros}`);
  if (v.completar_ate_padrao) out.push('completa com zeros até o padrão');
  if (v.conversao === 'csosn_cst') out.push('converte CSOSN → CST');
  if (v.gerar_sequencia) out.push('vazio → numera 1, 2, 3…');
  else if (v.padrao != null) out.push(`vazio → ${v.padrao}`);
  else if (v.vazio_significa) out.push(`vazio = ${v.vazio_significa}`);
  if (v.envio_opcional) out.push('envio opcional');
  return out;
}
