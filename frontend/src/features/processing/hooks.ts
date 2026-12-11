import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query';
import { api } from '../../api/client';

const ATIVOS = new Set(['na_fila', 'lendo', 'transformando', 'gravando', 'conferindo']);

/** Estado do processamento; consulta a cada 0,7 s enquanto ele roda. */
export const useProcessing = () =>
  useQuery({
    queryKey: ['processing'],
    queryFn: async () => (await api.processing()).processamento,
    refetchInterval: (q) => (q.state.data && ATIVOS.has(q.state.data.estado) ? 700 : false),
  });

export const isRunning = (estado: string | undefined) => !!estado && ATIVOS.has(estado);

export function useStartProcessing() {
  const qc = useQueryClient();
  return useMutation({
    mutationFn: ({ modo, pular }: { modo: 'analisar' | 'gerar'; pular?: boolean }) => api.startProcessing(modo, pular),
    onSuccess: (data) => {
      qc.setQueryData(['processing'], data);
      qc.invalidateQueries({ queryKey: ['session'] });
    },
  });
}

export function useCancelProcessing() {
  const qc = useQueryClient();
  return useMutation({ mutationFn: api.cancelProcessing, onSuccess: () => qc.invalidateQueries({ queryKey: ['processing'] }) });
}
