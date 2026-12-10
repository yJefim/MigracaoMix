import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query';
import { api } from '../../api/client';

export const useAgentStatus = () => useQuery({ queryKey: ['status'], queryFn: api.status });

export const useCurrentSession = () =>
  useQuery({ queryKey: ['session'], queryFn: api.currentSession, select: (d) => d.session });

export function useNewSession() {
  const qc = useQueryClient();
  return useMutation({
    mutationFn: api.newSession,
    onSuccess: () => qc.invalidateQueries({ queryKey: ['session'] }),
  });
}

export function useEndSession() {
  const qc = useQueryClient();
  return useMutation({
    mutationFn: (id: string) => api.endSession(id),
    onSuccess: () => qc.invalidateQueries({ queryKey: ['session'] }),
  });
}
