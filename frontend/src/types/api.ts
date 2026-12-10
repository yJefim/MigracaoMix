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

export interface ConnectionStatus {
  connection: ActiveConnection | null;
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

// ---------------------------------------------------------------- explorador (Fase 3)
export type RelationKind = 'tabela' | 'view' | 'externa' | 'virtual' | 'temporaria';

export interface RelationSummary {
  name: string;
  kind: RelationKind;
  description: string | null;
  columns: number;
  has_primary_key: boolean;
  foreign_keys: number;
  referenced_by: number;
}

export interface ColumnInfo {
  name: string;
  position: number;
  type: string;
  category: string;
  nullable: boolean;
  domain: string | null;
  computed: boolean;
  description: string | null;
  scale: number;
  primary_key: boolean;
  foreign_key: boolean;
}

export interface ForeignKeyInfo {
  name: string;
  table: string;
  columns: string[];
  ref_table: string;
  ref_columns: string[];
  on_update: string;
  on_delete: string;
}

export interface IndexInfo {
  name: string;
  columns: string[];
  unique: boolean;
  descending: boolean;
  active: boolean;
}

export interface RelationDetail {
  name: string;
  kind: RelationKind;
  description: string | null;
  primary_key: string[];
  unique_keys: string[][];
  columns: ColumnInfo[];
  foreign_keys: ForeignKeyInfo[];
  referenced_by: ForeignKeyInfo[];
  indexes: IndexInfo[];
}

export type CellValue = string | number | boolean | null;

export interface SampleResult {
  columns: string[];
  rows: CellValue[][];
  limit: number;
  elapsed_ms: number;
  sql: string;
}
