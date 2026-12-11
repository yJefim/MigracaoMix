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
  user?: string;
  password?: string;
  charset?: string | null;
  host?: string | null;
}

export interface SourceSystem {
  id: string;
  nome: string;
  descricao: string;
  disponivel: boolean;
  conexao_simplificada: boolean;
  templates_com_mapeamento: string[];
}

export interface ImportSession {
  id: string;
  sistema: string;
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

// ---------------------------------------------------------------- template (Fase 4)
export interface TemplateLayout {
  header_row: number;
  description_row: number | null;
  required_row: number | null;
  example_row: number | null;
  marker_row: number | null;
  data_start_row: number;
  label_column: number | null;
  pattern: 'padrao_mix' | 'generico' | 'manual';
}

export interface VariableRules {
  somente_digitos?: boolean;
  comprimentos?: number[] | null;
  tamanho_max?: number | null;
  casas_decimais?: number | null;
  minimo?: string | null;
  valores?: string[] | null;
  separador?: string | null;
  unico?: boolean;
}

export interface TemplateVariable {
  chave: string;
  coluna: string;
  cabecalho: string;
  descricao: string | null;
  tipo: 'texto' | 'numero' | 'inteiro' | 'logico' | 'lista' | 'data';
  obrigatorio: boolean;
  vazio_significa: string | null;
  regras: VariableRules;
  observacao: string | null;
  exemplo: string | null;
  padrao?: string | null;
  gerar_sequencia?: boolean;
  completar_zeros?: number | null;
  somente_numeros?: boolean;
  completar_ate_padrao?: boolean;
  casas_fixas?: number | null;
  conversao?: 'csosn_cst' | null;
  envio_opcional?: boolean;
}

export interface LibraryTemplate {
  id: string;
  nome: string;
  descricao: string;
  perfil: boolean;
  variaveis: number | null;
  disponivel: boolean;
}

export interface TemplateState {
  file: { file_name: string; size: number; sha256: string; uploaded_at: string };
  source: { type: 'biblioteca'; id: string } | { type: 'upload' };
  original_intact: boolean;
  sheets: { name: string; columns: number; pattern: string }[];
  sheet: {
    name: string;
    layout: TemplateLayout;
    columns: number;
    existing_data_rows: number;
    data_validations: { type: string; formula: string; range: string }[];
    merged_ranges: string[];
    conditional_formats: number;
    formulas: number;
  };
  profile: { perfil_id: string; nome: string; exato: boolean; diferencas: string[] } | null;
  profile_notes: string[];
  variables: TemplateVariable[];
  unsupported_features: string[];
  warnings: string[];
}

// ---------------------------------------------------------------- mapeamento (Fase 5)
export interface JoinCondition {
  tabela_origem: string;
  coluna_origem: string;
  coluna_destino: string;
}

export interface FixedCondition {
  coluna: string;
  valor: string;
}

export interface Join {
  tabela: string;
  tipo: 'LEFT' | 'INNER';
  modo: 'todos' | 'primeiro';
  condicoes: JoinCondition[];
  condicoes_fixas: FixedCondition[];
}

export type FilterOperator = '=' | '<>' | '>' | '>=' | '<' | '<=' | 'IS NULL' | 'IS NOT NULL';

export interface Filter {
  tabela: string;
  coluna: string;
  operador: FilterOperator;
  valor: string | null;
}

export interface Source {
  tipo: 'campo' | 'fixo' | 'vazio';
  tabela?: string | null;
  coluna?: string | null;
  valor?: string | null;
}

export interface Mapping {
  tabela_principal: string | null;
  juncoes: Join[];
  filtros: Filter[];
  campos: Record<string, Source>;
  envio: Record<string, boolean>;
  csosn_para_cst: Record<string, string>;
}

export interface MappingProblem {
  nivel: 'erro' | 'aviso';
  mensagem: string;
  variavel: string | null;
}

export interface MappingPreset {
  sistema: string;
  descricao: string;
  tabelas: string[];
  aplicado: boolean;
}

export interface MappingState {
  mapeamento: Mapping;
  problemas: MappingProblem[];
  sistema: string;
  preset: MappingPreset | null;
  relatorio?: { nivel: 'ok' | 'aviso' | 'erro'; mensagem: string }[];
  pronto: boolean;
  banco: string | null;
  template: string | null;
}

export interface JoinSuggestion {
  tabela: string;
  condicoes: JoinCondition[];
  motivo: string;
}

export interface Suggestions {
  juncoes: JoinSuggestion[];
  campos: { variavel: string; tabela: string; coluna: string }[];
}

export interface ValidationResult {
  problemas: MappingProblem[];
  contagens: { linhas: number; registros_principal: number; registros_multiplicados: number; tempo_ms: number } | null;
}

export interface PreviewCell {
  valor: CellValue;
  erros: string[];
  avisos: string[];
  ajustes: string[];
}

export interface PreviewResult {
  variaveis: { chave: string; coluna: string; cabecalho: string; preenchida: boolean }[];
  linhas: PreviewCell[][];
  resumo: Record<string, { erros: number; avisos: number; ajustes: number }>;
  sql: string;
  tempo_ms: number;
}

export interface CsosnResult {
  mapeado: boolean;
  campo?: string;
  encontrados: { csosn: string; quantidade: number }[];
  sugestao: Record<string, string>;
  atual: Record<string, string>;
}

export interface SavedMapping {
  id: string;
  nome: string;
  template: string | null;
  salvo_em: string | null;
}

// ---------------------------------------------------------------- processamento (Fase 6)
export interface ProcessingExample {
  linha: number;
  registro: string;
  mensagem: string;
}

export interface ProcessingVariable {
  chave: string;
  coluna: string;
  cabecalho: string;
  preenchida: boolean;
  erros: number;
  avisos: number;
  ajustes: number;
  exemplos: ProcessingExample[];
}

export interface ProcessingSummary {
  linhas: number;
  linhas_com_erro: number;
  linhas_com_aviso: number;
  duplicados: { chave: string; cabecalho: string; valores_repetidos: number; linhas: number }[];
  colunas_preenchidas: number;
  colunas_template: number;
  por_variavel: ProcessingVariable[];
  tempo_ms?: number;
}

export interface ProcessingResult {
  arquivo: string;
  tamanho: number;
  linhas_gravadas: number;
  linhas_puladas: number;
  primeira_linha: number;
  ultima_linha: number;
  celulas: number;
  conferencia_ok: boolean;
  problemas_conferencia: string[];
  original_intacto: boolean;
}

export interface Processing {
  id: string;
  modo: 'analisar' | 'gerar';
  pular_linhas_com_erro: boolean;
  estado: 'na_fila' | 'lendo' | 'transformando' | 'gravando' | 'conferindo' | 'concluido' | 'cancelado' | 'erro';
  etapa: string;
  progresso: number;
  total: number;
  processados: number;
  iniciado_em: string;
  concluido_em: string | null;
  erro: string | null;
  resumo: ProcessingSummary | null;
  resultado: ProcessingResult | null;
}
