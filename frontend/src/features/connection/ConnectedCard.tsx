import { Badge, Button, Card, Group, SimpleGrid, Stack, Text, Tooltip } from '@mantine/core';
import { IconArrowRight, IconPlugConnectedX } from '@tabler/icons-react';
import { useNavigate } from 'react-router-dom';
import type { ActiveConnection } from '../../types/api';
import { formatBytes, formatDateTime, formatNumber } from '../../utils/format';
import { useDisconnect } from './hooks';

function Field({ label, value }: { label: string; value: React.ReactNode }) {
  return (
    <div>
      <Text size="xs" c="dimmed">
        {label}
      </Text>
      <Text size="sm" fw={500}>
        {value}
      </Text>
    </div>
  );
}

export function ConnectedCard({ connection }: { connection: ActiveConnection }) {
  const navigate = useNavigate();
  const disconnect = useDisconnect();
  const { info } = connection;

  return (
    <Card withBorder>
      <Stack>
        <Group justify="space-between" align="flex-start">
          <div>
            <Group gap="xs">
              <Badge color="teal">Conectado</Badge>
              <Text fw={600}>{connection.file_name}</Text>
            </Group>
            <Text size="xs" c="dimmed" mt={4} style={{ wordBreak: 'break-all' }}>
              {connection.database}
            </Text>
          </div>
          <Group gap="xs">
            <Button variant="default" leftSection={<IconPlugConnectedX size={18} />} loading={disconnect.isPending} onClick={() => disconnect.mutate()}>
              Desconectar
            </Button>
            <Button rightSection={<IconArrowRight size={18} />} onClick={() => navigate('/template')}>
              Próximo: template
            </Button>
          </Group>
        </Group>

        <SimpleGrid cols={{ base: 2, sm: 4 }}>
          <Field label="Servidor" value={info.server_version} />
          <Field label="Formato (ODS)" value={info.ods} />
          <Field label="Dialeto SQL" value={info.sql_dialect} />
          <Field label="Tamanho" value={formatBytes(connection.file_size)} />
          <Field label="Charset do banco" value={info.database_charset} />
          <Field label="Charset da conexão" value={info.connection_charset ?? 'padrão'} />
          <Field label="Tabelas / views" value={`${formatNumber(info.user_tables)} / ${formatNumber(info.user_views)}`} />
          <Field label="Conectado em" value={formatDateTime(connection.connected_at)} />
        </SimpleGrid>

        <Group gap="xs">
          <Tooltip label="O Firebird recusa qualquer escrita nesta conexão">
            <Badge variant="light" color="teal">
              Transação somente leitura
            </Badge>
          </Tooltip>
          <Tooltip label="Leituras não disparam limpeza de registros antigos no arquivo">
            <Badge variant="light" color="teal">
              Coleta de lixo desativada
            </Badge>
          </Tooltip>
          {info.no_db_triggers ? (
            <Tooltip label="Triggers ON CONNECT do banco não são executados">
              <Badge variant="light" color="teal">
                Triggers de conexão desativados
              </Badge>
            </Tooltip>
          ) : (
            <Tooltip label="O usuário informado não tem permissão para desativar triggers de conexão. Use SYSDBA ou o dono do banco.">
              <Badge variant="light" color="yellow">
                Triggers de conexão ativos
              </Badge>
            </Tooltip>
          )}
        </Group>
        {disconnect.isError && <Text c="red">{disconnect.error.message}</Text>}
      </Stack>
    </Card>
  );
}
