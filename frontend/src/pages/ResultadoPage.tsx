import { Alert, Badge, Button, Card, Group, List, Loader, SimpleGrid, Stack, Text, Title } from '@mantine/core';
import { IconCheck, IconCircleCheck, IconDownload, IconLock, IconTrash } from '@tabler/icons-react';
import { useMutation, useQueryClient } from '@tanstack/react-query';
import { useState } from 'react';
import { useNavigate } from 'react-router-dom';
import { api, downloadGeneratedFile } from '../api/client';
import { useProcessing } from '../features/processing/hooks';
import { SummaryView } from '../features/processing/SummaryView';
import { useCurrentSession } from '../features/session/hooks';
import { NewImportButton } from '../features/session/NewImportButton';
import { formatBytes, formatNumber } from '../utils/format';

export function ResultadoPage() {
  const navigate = useNavigate();
  const qc = useQueryClient();
  const session = useCurrentSession();
  const proc = useProcessing();
  const [baixado, setBaixado] = useState<string | null>(null);
  const download = useMutation({ mutationFn: downloadGeneratedFile, onSuccess: setBaixado });
  const concluir = useMutation({
    mutationFn: () => api.endSession(session.data!.id),
    onSuccess: () => {
      qc.invalidateQueries();
      navigate('/');
    },
  });

  if (session.isLoading || proc.isLoading) return <Loader />;
  const p = proc.data;
  const r = p?.modo === 'gerar' && p.estado === 'concluido' ? p.resultado : null;

  if (!r || !p) {
    return (
      <Stack maw={720}>
        <Title order={2}>Resultado</Title>
        <Alert color="blue">Nenhuma planilha gerada nesta importação.</Alert>
        <Group>
          <Button onClick={() => navigate('/processamento')}>Ir para o Processamento</Button>
        </Group>
      </Stack>
    );
  }

  return (
    <Stack maw={1100}>
      <div>
        <Title order={2}>Resultado</Title>
        <Text c="dimmed">A planilha foi gerada e conferida.</Text>
      </div>

      <Card withBorder padding="lg">
        <Group justify="space-between" align="flex-start">
          <div>
            <Group gap="xs">
              <IconCircleCheck size={26} color="var(--mantine-color-teal-6)" />
              <Text fw={700} size="lg">
                {r.arquivo}
              </Text>
            </Group>
            <Text size="sm" c="dimmed" mt={4}>
              {formatBytes(r.tamanho)} · linhas {r.primeira_linha} a {r.ultima_linha} da aba do template
            </Text>
          </div>
          <Button size="md" leftSection={<IconDownload size={20} />} loading={download.isPending} onClick={() => download.mutate()}>
            Baixar planilha
          </Button>
        </Group>
        {baixado && (
          <Alert color="teal" variant="light" mt="md" icon={<IconCheck size={18} />}>
            Download iniciado: {baixado}. Ele vai para a pasta de downloads do navegador.
          </Alert>
        )}
        {download.isError && <Alert color="red" mt="md">{download.error.message}</Alert>}

        <SimpleGrid cols={{ base: 2, sm: 4 }} mt="lg">
          <Stat label="Linhas gravadas" value={formatNumber(r.linhas_gravadas)} />
          <Stat label="Linhas não incluídas" value={formatNumber(r.linhas_puladas)} />
          <Stat label="Células preenchidas" value={formatNumber(r.celulas)} />
          <Stat label="Tempo" value={p.resumo?.tempo_ms != null ? `${(p.resumo.tempo_ms / 1000).toLocaleString('pt-BR')} s` : '—'} />
        </SimpleGrid>

        <Group gap="xs" mt="md">
          <Badge color={r.conferencia_ok ? 'teal' : 'red'} variant="light" leftSection={<IconCheck size={12} />}>
            {r.conferencia_ok ? 'arquivo conferido' : 'conferência com problemas'}
          </Badge>
          <Badge color={r.original_intacto ? 'teal' : 'red'} variant="light" leftSection={<IconLock size={12} />}>
            {r.original_intacto ? 'template original intacto' : 'template original alterado'}
          </Badge>
        </Group>
        {r.problemas_conferencia.length > 0 && (
          <Alert color="red" mt="sm">
            <List size="sm">
              {r.problemas_conferencia.map((x) => (
                <List.Item key={x}>{x}</List.Item>
              ))}
            </List>
          </Alert>
        )}
      </Card>

      {p.resumo && (
        <Card withBorder>
          <Text fw={600} mb="sm">
            Relatório dos dados
          </Text>
          <SummaryView resumo={p.resumo} />
        </Card>
      )}

      <Card withBorder>
        <Group justify="space-between">
          <div>
            <Text fw={600}>Terminar</Text>
            <Text size="xs" c="dimmed">
              "Concluir e limpar" fecha a conexão com o banco e apaga os arquivos temporários desta importação, inclusive a
              planilha gerada — baixe-a antes.
            </Text>
          </div>
          <Group gap="xs">
            <Button
              variant="default"
              color="red"
              leftSection={<IconTrash size={16} />}
              loading={concluir.isPending}
              onClick={() => concluir.mutate()}
            >
              Concluir e limpar
            </Button>
            <NewImportButton variant="light" />
          </Group>
        </Group>
      </Card>
    </Stack>
  );
}

function Stat({ label, value }: { label: string; value: string }) {
  return (
    <div>
      <Text size="xs" c="dimmed">
        {label}
      </Text>
      <Text fw={700} size="lg">
        {value}
      </Text>
    </div>
  );
}
