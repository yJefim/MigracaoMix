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

export interface FirebirdClient {
  path: string | null;
  arch: string | null;
  python_arch: string;
  ok: boolean;
  message: string;
}

export interface AgentStatus {
  version: string;
  capabilities: Record<StepKey, Capability>;
  firebird_client: FirebirdClient;
}

export interface FdbHeader {
  ods: string;
  firebird_version: string;
  supported: boolean;
  page_size: number;
  transaction_gap: number;
}

export interface FileInspection {
  database: string;
  file_name: string;
  file_size: number;
  header: FdbHeader;
}

export interface ConnectionInfo {
  server_version: string;
  ods: string;
  sql_dialect: number;
  page_size: number;
  database_charset: string;
  connection_charset: string | null;
  user_tables: number;
  user_views: number;
  no_gc: boolean;
  no_db_triggers: boolean;
  read_only_transaction: boolean;
}

export interface ActiveConnection {
  database: string;
  file_name: string;
  file_size: number | null;
  user: string;
  charset: string | null;
  host: string | null;
  connected_at: string;
  info: ConnectionInfo;
}

export type IntegrityStateName =
  | 'inativa'
  | 'calculando_inicial'
  | 'inicial_pronto'
  | 'calculando_final'
  | 'inalterado'
  | 'alterado'
  | 'cancelada'
  | 'erro';

export interface IntegrityStatus {
  database: string;
  state: IntegrityStateName;
  progress: number;
  baseline: string | null;
  final: string | null;
  error: string | null;
}

export interface ConnectionStatus {
  connection: ActiveConnection | null;
  integrity: IntegrityStatus | null;
}

export interface ConnectRequest {
  database: string;
  user: string;
  password: string;
  charset?: string | null;
  host?: string | null;
}

export interface ImportSession {
  id: string;
  created_at: string;
  last_activity: string;
  stage: StepKey;
}
