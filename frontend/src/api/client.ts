/**
 * Cliente HTTP do agente local.
 *
 * Por padrão usa a mesma origem da página (interface servida pelo agente ou pelo
 * proxy do Vite em desenvolvimento). No modo hospedado, defina VITE_AGENT_URL
 * (ex.: http://127.0.0.1:8765).
 */
import { TOKEN_AUTOMATICO, useAppStore } from '../store/app';
import type {
  ActiveConnection,
  CellValue,
  AgentStatus,
  ConnectionInfo,
  ConnectionStatus,
  ConnectRequest,
  FileInspection,
  Health,
  ImportSession,
  RelationDetail,
  RelationSummary,
  SampleResult,
  CsosnResult,
  LibraryTemplate,
  Mapping,
  MappingState,
  PreviewResult,
  Processing,
  SavedMapping,
  SourceSystem,
  Suggestions,
  ValidationResult,
  TemplateState,
} from '../types/api';

export const AGENT_URL: string = (import.meta.env.VITE_AGENT_URL as string | undefined) ?? '';

export class ApiError extends Error {
  constructor(
    public status: number,
    message: string,
  ) {
    super(message);
  }
}

/** Normaliza o código digitado: maiúsculas, sem espaços nem hífen. */
export function normalizePairingCode(raw: string): string {
  return raw.toUpperCase().replace(/[\s-]/g, '');
}

async function request<T>(path: string, init: RequestInit = {}): Promise<T> {
  const token = useAppStore.getState().token;
  const headers = new Headers(init.headers);
  if (token) headers.set('Authorization', `Bearer ${token}`);
  // FormData (upload) define o próprio Content-Type com o separador das partes.
  if (typeof init.body === 'string') headers.set('Content-Type', 'application/json');

  let response: Response;
  try {
    response = await fetch(`${AGENT_URL}${path}`, { ...init, headers });
  } catch {
    throw new ApiError(0, 'Não foi possível falar com o agente local. Verifique se ele está em execução.');
  }

  if (response.status === 401 && token) {
    // Token expirou ou o agente foi reiniciado. Na página do próprio agente, recarregar
    // traz um token novo; fora dele, volta para a tela de pareamento.
    if (TOKEN_AUTOMATICO) window.location.reload();
    else useAppStore.getState().clearToken();
  }
  if (!response.ok) {
    let detail = response.statusText;
    try {
      const body = await response.json();
      const d = body.detail ?? detail;
      detail = typeof d === 'string' ? d : (d?.mensagem ?? JSON.stringify(d));
    } catch {
      /* corpo não é JSON */
    }
    throw new ApiError(response.status, detail);
  }
  return (await response.json()) as T;
}

export const api = {
  health: () => request<Health>('/api/health'),
  pair: (code: string) =>
    request<{ token: string }>('/api/pair', {
      method: 'POST',
      body: JSON.stringify({ code: normalizePairingCode(code) }),
    }),
  unpair: () => request<{ ok: boolean }>('/api/unpair', { method: 'POST' }),
  status: () => request<AgentStatus>('/api/status'),
  currentSession: () => request<{ session: ImportSession | null }>('/api/sessions/current'),
  sistemas: () => request<{ sistemas: SourceSystem[] }>('/api/sistemas'),
  newSession: (sistema: string) =>
    request<ImportSession>('/api/sessions', { method: 'POST', body: JSON.stringify({ sistema }) }),
  endSession: (id: string) => request<{ ok: boolean }>(`/api/sessions/${id}`, { method: 'DELETE' }),

  // Conexão Firebird
  pickFile: () => request<{ path: string }>('/api/connection/pick-file', { method: 'POST' }),
  inspectFile: (database: string) =>
    request<FileInspection>('/api/connection/inspect', { method: 'POST', body: JSON.stringify({ database }) }),
  testConnection: (body: ConnectRequest) =>
    request<{ ok: boolean; info: ConnectionInfo }>('/api/connection/test', { method: 'POST', body: JSON.stringify(body) }),
  connect: (body: ConnectRequest) =>
    request<ActiveConnection>('/api/connection', { method: 'POST', body: JSON.stringify(body) }),
  connectionStatus: () => request<ConnectionStatus>('/api/connection'),
  disconnect: () => request<{ disconnected: boolean }>('/api/connection', { method: 'DELETE' }),

  // Explorador
  relations: (refresh = false) =>
    request<{ relations: RelationSummary[]; foreign_keys: number }>(`/api/schema/relations${refresh ? '?refresh=true' : ''}`),
  relation: (name: string) => request<RelationDetail>(`/api/schema/relations/${encodeURIComponent(name)}`),
  sample: (name: string, limit = 50) =>
    request<SampleResult>(`/api/schema/relations/${encodeURIComponent(name)}/sample?limit=${limit}`),
  count: (name: string) =>
    request<{ count: number; elapsed_ms: number }>(`/api/schema/relations/${encodeURIComponent(name)}/count`),
  selection: () => request<{ tables: string[] }>('/api/schema/selection'),
  // Template
  template: () => request<{ template: TemplateState | null }>('/api/template'),
  uploadTemplate: (file: File) => {
    const form = new FormData();
    form.append('file', file);
    return request<TemplateState>('/api/template', { method: 'POST', body: form });
  },
  chooseSheet: (body: { sheet: string; header_row?: number; data_start_row?: number }) =>
    request<TemplateState>('/api/template/sheet', { method: 'PUT', body: JSON.stringify(body) }),
  library: () => request<{ templates: LibraryTemplate[] }>('/api/template/library'),
  useLibraryTemplate: (id: string) =>
    request<TemplateState>(`/api/template/library/${encodeURIComponent(id)}`, { method: 'POST' }),
  // Mapeamento
  mapping: () => request<MappingState>('/api/mapping'),
  saveMapping: (m: Mapping) => request<MappingState>('/api/mapping', { method: 'PUT', body: JSON.stringify(m) }),
  applyPreset: () => request<MappingState>('/api/mapping/preset', { method: 'POST' }),
  suggestions: () => request<Suggestions>('/api/mapping/sugestoes', { method: 'POST' }),
  validateMapping: () => request<ValidationResult>('/api/mapping/validar', { method: 'POST' }),
  previewMapping: (limite: number) => request<PreviewResult>(`/api/mapping/previa?limite=${limite}`, { method: 'POST' }),
  distinctValues: (tabela: string, coluna: string) =>
    request<{ valores: { valor: CellValue; quantidade: number }[]; limite: number }>(
      `/api/mapping/valores?tabela=${encodeURIComponent(tabela)}&coluna=${encodeURIComponent(coluna)}`,
    ),
  csosn: () => request<CsosnResult>('/api/mapping/csosn'),
  savedMappings: () => request<{ salvos: SavedMapping[] }>('/api/mapping/salvos'),
  saveNamedMapping: (nome: string) =>
    request<SavedMapping>('/api/mapping/salvos', { method: 'POST', body: JSON.stringify({ nome }) }),
  loadSavedMapping: (id: string) =>
    request<MappingState>(`/api/mapping/salvos/${encodeURIComponent(id)}/carregar`, { method: 'POST' }),
  deleteSavedMapping: (id: string) =>
    request<{ excluido: boolean }>(`/api/mapping/salvos/${encodeURIComponent(id)}`, { method: 'DELETE' }),
  // Processamento
  startProcessing: (modo: 'analisar' | 'gerar', pular_linhas_com_erro = false) =>
    request<Processing>('/api/processing', { method: 'POST', body: JSON.stringify({ modo, pular_linhas_com_erro }) }),
  processing: () => request<{ processamento: Processing | null }>('/api/processing'),
  cancelProcessing: () => request<{ cancelando: boolean }>('/api/processing/cancelar', { method: 'POST' }),
  removeTemplate: () => request<{ removed: boolean }>('/api/template', { method: 'DELETE' }),
  setSelection: (tables: string[]) =>
    request<{ tables: string[] }>('/api/schema/selection', { method: 'PUT', body: JSON.stringify({ tables }) }),
};


/** Baixa a planilha gerada (com o token de pareamento) e salva com o nome do arquivo. */
export async function downloadGeneratedFile(): Promise<string> {
  const token = useAppStore.getState().token;
  const response = await fetch(`${AGENT_URL}/api/processing/arquivo`, {
    headers: token ? { Authorization: `Bearer ${token}` } : {},
  });
  if (!response.ok) throw new ApiError(response.status, 'Planilha não disponível para download.');
  const disposition = response.headers.get('content-disposition') ?? '';
  const match = /filename\*?=(?:UTF-8'')?"?([^";]+)"?/i.exec(disposition);
  const nome = match ? decodeURIComponent(match[1]) : 'Migracao.xlsx';
  const url = URL.createObjectURL(await response.blob());
  const a = document.createElement('a');
  a.href = url;
  a.download = nome;
  document.body.appendChild(a);
  a.click();
  a.remove();
  setTimeout(() => URL.revokeObjectURL(url), 10_000);
  return nome;
}
