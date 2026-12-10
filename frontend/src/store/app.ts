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

export const useAppStore = create<AppState>((set) => ({
  token: null,
  setToken: (token) => set({ token }),
  clearToken: () => set({ token: null }),
}));
