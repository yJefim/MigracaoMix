import {
  IconDatabase,
  IconFileSpreadsheet,
  IconFlag,
  IconGitMerge,
  IconLayoutDashboard,
  IconPlayerPlay,
  IconTable,
  type Icon,
} from '@tabler/icons-react';
import type { StepKey } from '../types/api';

export interface StepDef {
  key: StepKey | 'dashboard';
  path: string;
  label: string;
  description: string;
  icon: Icon;
}

/** Etapas do assistente, na ordem do fluxo de importação. */
export const STEPS: StepDef[] = [
  { key: 'dashboard', path: '/', label: 'Dashboard', description: 'Visão geral da operação', icon: IconLayoutDashboard },
  { key: 'conexao', path: '/conexao', label: 'Conexão', description: 'Selecionar banco Firebird', icon: IconDatabase },
  { key: 'explorador', path: '/explorador', label: 'Explorador', description: 'Tabelas e campos', icon: IconTable },
  { key: 'template', path: '/template', label: 'Template', description: 'Planilha Excel modelo', icon: IconFileSpreadsheet },
  { key: 'mapeamento', path: '/mapeamento', label: 'Mapeamento', description: 'Campos e relacionamentos', icon: IconGitMerge },
  { key: 'processamento', path: '/processamento', label: 'Processamento', description: 'Extração e geração', icon: IconPlayerPlay },
  { key: 'resultado', path: '/resultado', label: 'Resultado', description: 'Download da planilha', icon: IconFlag },
];
