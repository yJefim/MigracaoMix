import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query';
import { api } from '../../api/client';

export const useAgentStatus = () => useQuery({ queryKey: ['status'], queryFn: api.status });

export const useCurrentSession = () =>
  useQuery({ queryKey: ['session'], queryFn: api.currentSession, select: (d) => d.session });

export const useSistemas = () =>
  useQuery({ queryKey: ['sistemas'], queryFn: async () => (await api.sistemas()).sistemas, staleTime: Infinity });

/** Sistema de origem da importação atual (ou undefined, sem importação). */
export function useCurrentSystem() {
  const session = useCurrentSession();
  const sistemas = useSistemas();
  return sistemas.data?.find((s) => s.id === session.data?.sistema);
}

export function useNewSession() {
  const qc = useQueryClient();
  return useMutation({
    mutationFn: (sistema: string) => api.newSession(sistema),
    // Nova importação: nada da anterior pode continuar na tela.
    onSuccess: () => qc.invalidateQueries({ predicate: (q) => !['sistemas', 'template-library', 'status'].includes(String(q.queryKey[0])) }),
  });
}

export function useEndSession() {
  const qc = useQueryClient();
  return useMutation({
    mutationFn: (id: string) => api.endSession(id),
    onSuccess: () => qc.invalidateQueries({ queryKey: ['session'] }),
  });
}
