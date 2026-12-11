import { useMutation, useQueries, useQuery, useQueryClient } from '@tanstack/react-query';
import { api } from '../../api/client';
import type { Mapping, MappingState } from '../../types/api';

export const MAPPING_KEY = ['mapping'];

export const useMappingState = () => useQuery({ queryKey: MAPPING_KEY, queryFn: api.mapping });

export function useSaveMapping() {
  const qc = useQueryClient();
  return useMutation({
    mutationFn: (m: Mapping) => api.saveMapping(m),
    onSuccess: (data) => qc.setQueryData<MappingState>(MAPPING_KEY, data),
  });
}

export function useApplyPreset() {
  const qc = useQueryClient();
  return useMutation({
    mutationFn: api.applyPreset,
    onSuccess: (data) => qc.setQueryData<MappingState>(MAPPING_KEY, data),
  });
}

export const useSuggestions = () => useMutation({ mutationFn: api.suggestions });
export const useValidate = () => useMutation({ mutationFn: api.validateMapping });
export const usePreview = () => useMutation({ mutationFn: (limite: number) => api.previewMapping(limite) });
export const useCsosn = () => useMutation({ mutationFn: api.csosn });
export const useDistinct = () =>
  useMutation({ mutationFn: ({ tabela, coluna }: { tabela: string; coluna: string }) => api.distinctValues(tabela, coluna) });

export const useSavedMappings = () =>
  useQuery({ queryKey: ['mapping-saved'], queryFn: async () => (await api.savedMappings()).salvos });

export function useSaveNamed() {
  const qc = useQueryClient();
  return useMutation({
    mutationFn: api.saveNamedMapping,
    onSuccess: () => qc.invalidateQueries({ queryKey: ['mapping-saved'] }),
  });
}

export function useLoadSaved() {
  const qc = useQueryClient();
  return useMutation({
    mutationFn: api.loadSavedMapping,
    onSuccess: (data) => qc.setQueryData<MappingState>(MAPPING_KEY, data),
  });
}

export function useDeleteSaved() {
  const qc = useQueryClient();
  return useMutation({
    mutationFn: api.deleteSavedMapping,
    onSuccess: () => qc.invalidateQueries({ queryKey: ['mapping-saved'] }),
  });
}

/** Detalhes (colunas) de várias tabelas de uma vez, reaproveitando o cache do Explorador. */
export function useTablesDetail(database: string | undefined, tables: string[]) {
  const results = useQueries({
    queries: tables.map((t) => ({
      queryKey: ['schema', database, 'relation', t],
      queryFn: () => api.relation(t),
      enabled: !!database,
      staleTime: Infinity,
    })),
  });
  return Object.fromEntries(tables.map((t, i) => [t, results[i]?.data])) as Record<
    string,
    Awaited<ReturnType<typeof api.relation>> | undefined
  >;
}
