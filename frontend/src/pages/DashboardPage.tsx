import { Alert, Badge, Button, Card, Group, SimpleGrid, Stack, Text, Title } from '@mantine/core';
import { IconPlus, IconX } from '@tabler/icons-react';
import { useNavigate } from 'react-router-dom';
import { STEPS } from '../app/steps';
import { useConnectionStatus } from '../features/connection/hooks';
import { useTemplate } from '../features/template/hooks';
import { useAgentStatus, useCurrentSession, useEndSession, useNewSession } from '../features/session/hooks';
import { formatBytes } from '../utils/format';

const fmt = (iso: string) => new Date(iso).toLocaleString('pt-BR');

export function DashboardPage() {
  const navigate = useNavigate();
  const status = useAgentStatus();
  const session = useCurrentSession();
  const newSession = useNewSession();
  const endSession = useEndSession();
  const conn = useConnectionStatus();
  const db = conn.data?.connection;
  const tpl = useTemplate(session.data?.id).data;

  const start = () => newSession.mutate(undefined, { onSuccess: () => navigate('/conexao') });
  const current = session.data;

  return (
    <Stack maw={960}>
      <Group justify="space-between">
        <div>
          <Title order={2}>Dashboard</Title>
          <Text c="dimmed">Cada importação é uma operação independente.</Text>
        </div>
        <Button leftSection={<IconPlus size={18} />} onClick={start} loading={newSession.isPending}>
          Nova importação
        </Button>
      </Group>

      {current && (
        <Alert color="yellow" variant="light">
          Iniciar uma nova importação encerra a atual e apaga seus arquivos temporários.
        </Alert>
      )}
      {newSession.isError && <Alert color="red">{newSession.error.message}</Alert>}

      <SimpleGrid cols={{ base: 1, sm: 3 }}>
        <Card withBorder>
          <Text size="sm" c="dimmed">
            Operação atual
          </Text>
          {current ? (
            <Stack gap={4} mt="xs">
              <Text fw={600}>Sessão {current.id.slice(0, 8)}</Text>
              <Text size="sm">Iniciada em {fmt(current.created_at)}</Text>
              <Text size="sm">
                Etapa: <Badge variant="light">{STEPS.find((st) => st.key === current.stage)?.label ?? current.stage}</Badge>
              </Text>
              <Button
                mt="xs"
                size="xs"
                variant="light"
                color="red"
                leftSection={<IconX size={14} />}
                loading={endSession.isPending}
                onClick={() => endSession.mutate(current.id)}
              >
                Encerrar e limpar
              </Button>
            </Stack>
          ) : (
            <Text mt="xs">Nenhuma importação em andamento.</Text>
          )}
        </Card>

        <Card withBorder>
          <Text size="sm" c="dimmed">
            Banco Firebird
          </Text>
          {db ? (
            <Stack gap={4} mt="xs">
              <Text fw={600}>{db.file_name}</Text>
              <Text size="sm">
                {db.info.server_version} · {formatBytes(db.file_size)}
              </Text>
              <Text size="sm">{db.info.user_tables} tabelas</Text>
            </Stack>
          ) : (
            <Text mt="xs">Nenhum banco conectado.</Text>
          )}
        </Card>

        <Card withBorder>
          <Text size="sm" c="dimmed">
            Template Excel
          </Text>
          {tpl ? (
            <Stack gap={4} mt="xs">
              <Text fw={600}>{tpl.file.file_name}</Text>
              <Text size="sm">
                {tpl.profile ? `Perfil ${tpl.profile.nome}` : 'Sem perfil'} · {tpl.variables.length} variáveis
              </Text>
            </Stack>
          ) : (
            <Text mt="xs">Nenhum template carregado.</Text>
          )}
        </Card>
      </SimpleGrid>

      <Card withBorder>
        <Text fw={600} mb="xs">
          Etapas disponíveis neste agente
        </Text>
        <Stack gap={6}>
          {STEPS.slice(1).map((step) => {
            const cap = status.data?.capabilities[step.key as keyof typeof status.data.capabilities];
            return (
              <Group key={step.key} justify="space-between">
                <Group gap="xs">
                  <step.icon size={18} stroke={1.5} />
                  <Text size="sm">{step.label}</Text>
                </Group>
                {cap?.available ? (
                  <Badge color="teal" variant="light">
                    Disponível
                  </Badge>
                ) : (
                  <Badge color="gray" variant="light">
                    Fase {cap?.phase ?? '?'}
                  </Badge>
                )}
              </Group>
            );
          })}
        </Stack>
      </Card>
    </Stack>
  );
}
