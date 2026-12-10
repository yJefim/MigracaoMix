import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query';
import { api } from '../../api/client';

/** Estrutura do banco. A chave inclui o arquivo conectado, para nunca misturar bancos. */
export const useRelations = (database: string | undefined) =>
  useQuery({
    queryKey: ['schema', database, 'relations'],
    queryFn: () => api.relations(),
    enabled: !!database,
    staleTime: Infinity,
  });

export function useRefreshSchema(database: string | undefined) {
  const qc = useQueryClient();
  return useMutation({
    mutationFn: () => api.relations(true),
    onSuccess: (data) => {
      qc.removeQueries({ queryKey: ['schema', database] });
      qc.setQueryData(['schema', database, 'relations'], data);
    },
  });
}

export const useRelationDetail = (database: string | undefined, name: string | null) =>
  useQuery({
    queryKey: ['schema', database, 'relation', name],
    queryFn: () => api.relation(name!),
    enabled: !!database && !!name,
    staleTime: Infinity,
  });

export const useSample = () => useMutation({ mutationFn: ({ name, limit }: { name: string; limit: number }) => api.sample(name, limit) });

export const useCount = () => useMutation({ mutationFn: (name: string) => api.count(name) });

export const useSelection = (database: string | undefined) =>
  useQuery({ queryKey: ['schema', database, 'selection'], queryFn: api.selection, enabled: !!database });

/** Atualiza a seleção na hora (otimista) e desfaz se o agente recusar. */
export function useSetSelection(database: string | undefined) {
  const qc = useQueryClient();
  const key = ['schema', database, 'selection'];
  return useMutation({
    mutationFn: api.setSelection,
    onMutate: async (tables: string[]) => {
      await qc.cancelQueries({ queryKey: key });
      const previous = qc.getQueryData<{ tables: string[] }>(key);
      qc.setQueryData(key, { tables });
      return { previous };
    },
    onError: (_e, _v, ctx) => ctx?.previous && qc.setQueryData(key, ctx.previous),
    onSuccess: (data) => qc.setQueryData(key, data),
  });
}
