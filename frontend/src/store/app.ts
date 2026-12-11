import { create } from 'zustand';

/**
 * Estado global da interface.
 *
 * O token de pareamento fica só em memória (não vai para localStorage): fechar ou
 * recarregar a página exige parear de novo. É uma escolha de segurança.
 */
interface AppState {
  token: string | null;
  setToken: (token: string) => void;
  clearToken: () => void;
}

declare global {
  interface Window {
    __MIX_TOKEN__?: string;
  }
}

/** Token entregue pelo próprio agente ao servir a página (acesso sem código). */
export const TOKEN_AUTOMATICO: string | null =
  typeof window !== 'undefined' && typeof window.__MIX_TOKEN__ === 'string' ? window.__MIX_TOKEN__ : null;

export const useAppStore = create<AppState>((set) => ({
  token: TOKEN_AUTOMATICO,
  setToken: (token) => set({ token }),
  clearToken: () => set({ token: null }),
}));
