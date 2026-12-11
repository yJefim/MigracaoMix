import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query';
import { api } from '../../api/client';
import type { TemplateState } from '../../types/api';

export const useTemplate = (sessionId: string | undefined) =>
  useQuery({
    queryKey: ['template', sessionId],
    queryFn: async () => (await api.template()).template,
    enabled: !!sessionId,
  });

function useSetTemplate(sessionId: string | undefined) {
  const qc = useQueryClient();
  return (data: TemplateState | null) => {
    qc.setQueryData(['template', sessionId], data);
    qc.invalidateQueries({ queryKey: ['session'] });
  };
}

export function useUploadTemplate(sessionId: string | undefined) {
  const set = useSetTemplate(sessionId);
  return useMutation({ mutationFn: api.uploadTemplate, onSuccess: set });
}

export const useLibrary = () =>
  useQuery({ queryKey: ['template-library'], queryFn: async () => (await api.library()).templates, staleTime: Infinity });

export function useLibraryTemplate(sessionId: string | undefined) {
  const set = useSetTemplate(sessionId);
  return useMutation({ mutationFn: api.useLibraryTemplate, onSuccess: set });
}

export function useChooseSheet(sessionId: string | undefined) {
  const set = useSetTemplate(sessionId);
  return useMutation({ mutationFn: api.chooseSheet, onSuccess: set });
}

export function useRemoveTemplate(sessionId: string | undefined) {
  const set = useSetTemplate(sessionId);
  return useMutation({ mutationFn: api.removeTemplate, onSuccess: () => set(null) });
}
