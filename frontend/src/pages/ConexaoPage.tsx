import {
  Accordion,
  Alert,
  Button,
  Card,
  Group,
  Loader,
  PasswordInput,
  Select,
  SimpleGrid,
  Stack,
  Text,
  TextInput,
  Title,
} from '@mantine/core';
import { IconAlertCircle, IconCircleCheck, IconFolderOpen, IconPlugConnected, IconPlus } from '@tabler/icons-react';
import { useEffect, useState, type FormEvent } from 'react';
import { ConnectedCard } from '../features/connection/ConnectedCard';
import { IntegrityPanel } from '../features/connection/IntegrityPanel';
import {
  useConnect,
  useConnectionStatus,
  useInspectFile,
  usePickFile,
  useTestConnection,
} from '../features/connection/hooks';
import { useAgentStatus, useCurrentSession, useNewSession } from '../features/session/hooks';
import type { ConnectRequest } from '../types/api';
import { formatBytes, formatNumber } from '../utils/format';

const CHARSETS = [
  { value: '', label: 'Padrão do banco' },
  { value: 'WIN1252', label: 'WIN1252 (Windows, português)' },
  { value: 'ISO8859_1', label: 'ISO8859_1 (Latin-1)' },
  { value: 'UTF8', label: 'UTF8' },
  { value: 'NONE', label: 'NONE (sem conversão)' },
];

export function ConexaoPage() {
  const session = useCurrentSession();
  const status = useAgentStatus();
  const conn = useConnectionStatus();
  const newSession = useNewSession();

  const [database, setDatabase] = useState('');
  const [user, setUser] = useState('SYSDBA');
  const [password, setPassword] = useState('');
  const [charset, setCharset] = useState<string>('');
  const [host, setHost] = useState('');

  const pick = usePickFile();
  const inspect = useInspectFile();
  const test = useTestConnection();
  const connect = useConnect();

  // Lê o cabeçalho do arquivo sempre que o caminho muda (sem abrir o banco).
  useEffect(() => {
    const value = database.trim();
    if (!/\.(fdb|gdb)$/i.test(value)) return;
    const t = setTimeout(() => inspect.mutate(value), 300);
    return () => clearTimeout(t);
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [database]);

  if (session.isLoading || conn.isLoading) return <Loader />;

  if (!session.data) {
    return (
      <Stack maw={720}>
        <Title order={2}>Conexão</Title>
        <Alert color="blue" title="Nenhuma importação em andamento">
          Cada importação é uma operação independente. Inicie uma nova para conectar um banco.
        </Alert>
        <Group>
          <Button leftSection={<IconPlus size={18} />} loading={newSession.isPending} onClick={() => newSession.mutate()}>
            Nova importação
          </Button>
        </Group>
      </Stack>
    );
  }

  const client = status.data?.firebird_client;
  const active = conn.data?.connection;
  const header = inspect.data?.header;

  const request = (): ConnectRequest => ({
    database: database.trim(),
    user: user.trim(),
    password,
    charset: charset || null,
    host: host.trim() || null,
  });

  const submit = (e: FormEvent) => {
    e.preventDefault();
    connect.mutate(request(), { onSuccess: () => setPassword('') });
  };

  const choose = () =>
    pick.mutate(undefined, {
      onSuccess: (r) => {
        if (r.path) setDatabase(r.path);
      },
    });

  return (
    <Stack maw={960}>
      <div>
        <Title order={2}>Conexão</Title>
        <Text c="dimmed">Conecte um banco Firebird. O acesso é sempre somente leitura.</Text>
      </div>

      {client && !client.ok && (
        <Alert color="red" icon={<IconAlertCircle size={18} />} title="Firebird indisponível neste agente">
          {client.message}
        </Alert>
      )}

      {active ? (
        <ConnectedCard connection={active} />
      ) : (
        <Card withBorder>
          <form onSubmit={submit}>
            <Stack>
              <Group align="flex-end" gap="xs" wrap="nowrap">
                <TextInput
                  style={{ flex: 1 }}
                  label="Arquivo do banco (.FDB)"
                  placeholder="C:\pasta\banco.fdb"
                  value={database}
                  onChange={(e) => setDatabase(e.currentTarget.value)}
                  required
                />
                <Button variant="default" leftSection={<IconFolderOpen size={18} />} loading={pick.isPending} onClick={choose}>
                  Selecionar arquivo
                </Button>
              </Group>
              {pick.isError && <Text size="sm" c="red">{pick.error.message}</Text>}

              {inspect.isError && <Alert color="red">{inspect.error.message}</Alert>}
              {header && inspect.data && (
                <Alert
                  color={header.supported ? 'teal' : 'red'}
                  icon={header.supported ? <IconCircleCheck size={18} /> : <IconAlertCircle size={18} />}
                >
                  <Text size="sm">
                    <b>{inspect.data.file_name}</b> · {formatBytes(inspect.data.file_size)} · {header.firebird_version} (ODS{' '}
                    {header.ods}) · páginas de {formatNumber(header.page_size)} bytes
                  </Text>
                  {!header.supported && (
                    <Text size="sm">Esta versão do agente suporta bancos do Firebird 2.5 ou anteriores.</Text>
                  )}
                </Alert>
              )}

              <SimpleGrid cols={{ base: 1, sm: 3 }}>
                <TextInput label="Usuário" value={user} onChange={(e) => setUser(e.currentTarget.value)} required />
                <PasswordInput
                  label="Senha"
                  value={password}
                  onChange={(e) => setPassword(e.currentTarget.value)}
                  autoComplete="off"
                  required
                />
                <Select
                  label="Charset (opcional)"
                  data={CHARSETS}
                  value={charset}
                  onChange={(v) => setCharset(v ?? '')}
                  allowDeselect={false}
                />
              </SimpleGrid>

              <Accordion variant="contained">
                <Accordion.Item value="avancado">
                  <Accordion.Control>Opções avançadas</Accordion.Control>
                  <Accordion.Panel>
                    <TextInput
                      label="Servidor"
                      description="Deixe em branco para conexão local. Use 'localhost' para forçar TCP/IP."
                      placeholder="(local)"
                      value={host}
                      onChange={(e) => setHost(e.currentTarget.value)}
                    />
                  </Accordion.Panel>
                </Accordion.Item>
                <Accordion.Item value="integridade">
                  <Accordion.Control>Verificação de integridade do arquivo</Accordion.Control>
                  <Accordion.Panel>
                    <IntegrityPanel database={database.trim()} integrity={conn.data?.integrity ?? null} connected={false} />
                  </Accordion.Panel>
                </Accordion.Item>
              </Accordion>

              {test.isSuccess && (
                <Alert color="teal" icon={<IconCircleCheck size={18} />} title="Conexão testada com sucesso">
                  {test.data.info.server_version} · {formatNumber(test.data.info.user_tables)} tabelas · charset do banco{' '}
                  {test.data.info.database_charset}
                </Alert>
              )}
              {test.isError && <Alert color="red" title="Falha no teste">{test.error.message}</Alert>}
              {connect.isError && <Alert color="red" title="Falha ao conectar">{connect.error.message}</Alert>}

              <Group justify="flex-end">
                <Button
                  variant="default"
                  loading={test.isPending}
                  disabled={!database || !password || client?.ok === false}
                  onClick={() => test.mutate(request())}
                >
                  Testar conexão
                </Button>
                <Button
                  type="submit"
                  leftSection={<IconPlugConnected size={18} />}
                  loading={connect.isPending}
                  disabled={!database || !password || client?.ok === false || header?.supported === false}
                >
                  Conectar
                </Button>
              </Group>
            </Stack>
          </form>
        </Card>
      )}

      {active && conn.data?.integrity && (
        <Card withBorder>
          <Text fw={600} mb="xs">
            Verificação de integridade
          </Text>
          <IntegrityPanel database={active.database} integrity={conn.data.integrity} connected />
        </Card>
      )}
      {!active && conn.data?.integrity && conn.data.integrity.state !== 'inicial_pronto' && (
        <Card withBorder>
          <Text fw={600} mb="xs">
            Última verificação de integridade
          </Text>
          <IntegrityPanel database={conn.data.integrity.database} integrity={conn.data.integrity} connected={false} />
        </Card>
      )}
    </Stack>
  );
}
