/** Tipos das respostas do agente. A partir da Fase 2 serão gerados do OpenAPI. */

export interface Health {
  status: 'ok';
  name: string;
  version: string;
}

export type StepKey = 'conexao' | 'explorador' | 'template' | 'mapeamento' | 'processamento' | 'resultado';

export interface Capability {
  available: boolean;
  phase: number;
}

export interface AgentStatus {
  version: string;
  capabilities: Record<StepKey, Capability>;
}

export interface ImportSession {
  id: string;
  created_at: string;
  last_activity: string;
  stage: StepKey;
}
