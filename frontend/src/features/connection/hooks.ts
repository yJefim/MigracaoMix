import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query';
import { api } from '../../api/client';
import type { ConnectRequest } from '../../types/api';

const RUNNING = new Set(['calculando_inicial', 'calculando_final']);

/** Estado da conexão; consulta a cada segundo enquanto a verificação de integridade roda. */
export const useConnectionStatus = () =>
  useQuery({
    queryKey: ['connection'],
    queryFn: api.connectionStatus,
    refetchInterval: (q) => (q.state.data?.integrity && RUNNING.has(q.state.data.integrity.state) ? 1000 : false),
  });

function useInvalidate() {
  const qc = useQueryClient();
  return () => {
    qc.invalidateQueries({ queryKey: ['connection'] });
    qc.invalidateQueries({ queryKey: ['session'] });
  };
}

export const useInspectFile = () => useMutation({ mutationFn: api.inspectFile });
export const usePickFile = () => useMutation({ mutationFn: api.pickFile });
export const useTestConnection = () => useMutation({ mutationFn: (b: ConnectRequest) => api.testConnection(b) });

export function useConnect() {
  const invalidate = useInvalidate();
  return useMutation({ mutationFn: (b: ConnectRequest) => api.connect(b), onSuccess: invalidate });
}

export function useDisconnect() {
  const invalidate = useInvalidate();
  return useMutation({ mutationFn: api.disconnect, onSuccess: invalidate });
}

export function useStartIntegrity() {
  const invalidate = useInvalidate();
  return useMutation({ mutationFn: api.startIntegrity, onSuccess: invalidate });
}
