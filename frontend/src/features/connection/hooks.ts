import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query';
import { api } from '../../api/client';
import type { ConnectRequest } from '../../types/api';

export const useConnectionStatus = () => useQuery({ queryKey: ['connection'], queryFn: api.connectionStatus });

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
