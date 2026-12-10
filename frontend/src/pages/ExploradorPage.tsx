import { Alert, Badge, Button, Card, CloseButton, Grid, Group, Loader, Stack, Text, Title } from '@mantine/core';
import { IconDatabase, IconRefresh, IconTable } from '@tabler/icons-react';
import { useState } from 'react';
import { useNavigate } from 'react-router-dom';
import { useConnectionStatus } from '../features/connection/hooks';
import { RelationDetailView } from '../features/schema/RelationDetailView';
import { RelationList } from '../features/schema/RelationList';
import { useRefreshSchema, useRelationDetail, useRelations, useSelection, useSetSelection } from '../features/schema/hooks';
import { formatNumber } from '../utils/format';

export function ExploradorPage() {
  const navigate = useNavigate();
  const conn = useConnectionStatus();
  const database = conn.data?.connection?.database;

  const relations = useRelations(database);
  const refresh = useRefreshSchema(database);
  const selection = useSelection(database);
  const setSelection = useSetSelection(database);
  const [active, setActive] = useState<string | null>(null);
  const detail = useRelationDetail(database, active);

  if (conn.isLoading) return <Loader />;

  if (!conn.data?.connection) {
    return (
      <Stack maw={720}>
        <Title order={2}>Explorador</Title>
        <Alert color="blue" title="Nenhum banco conectado">
          Conecte um banco Firebird para ver suas tabelas.
        </Alert>
        <Group>
          <Button leftSection={<IconDatabase size={18} />} onClick={() => navigate('/conexao')}>
            Ir para Conexão
          </Button>
        </Group>
      </Stack>
    );
  }

  const selected = selection.data?.tables ?? [];
  const toggle = (name: string) =>
    setSelection.mutate(selected.includes(name) ? selected.filter((t) => t !== name) : [...selected, name]);

  const list = relations.data?.relations ?? [];
  const tables = list.filter((r) => r.kind !== 'view').length;

  return (
    <Stack gap="md">
      <Group justify="space-between" align="flex-end">
        <div>
          <Title order={2}>Explorador</Title>
          <Text c="dimmed" size="sm">
            {conn.data.connection.file_name}
            {relations.data &&
              ` · ${formatNumber(tables)} tabelas · ${formatNumber(list.length - tables)} views · ${formatNumber(
                relations.data.foreign_keys,
              )} chaves estrangeiras`}
          </Text>
        </div>
        <Button
          variant="default"
          size="xs"
          leftSection={<IconRefresh size={16} />}
          loading={refresh.isPending}
          onClick={() => refresh.mutate()}
        >
          Atualizar estrutura
        </Button>
      </Group>

      {relations.isError && <Alert color="red">{relations.error.message}</Alert>}
      {setSelection.isError && <Alert color="red">{setSelection.error.message}</Alert>}

      <Card withBorder p="xs">
        <Group gap="xs">
          <Text size="sm" fw={500}>
            Selecionadas para o mapeamento:
          </Text>
          {selected.length === 0 && (
            <Text size="sm" c="dimmed">
              nenhuma — marque as tabelas na lista que vão compor a planilha.
            </Text>
          )}
          {selected.map((t) => (
            <Badge
              key={t}
              variant="light"
              rightSection={<CloseButton size="xs" aria-label={`Remover ${t}`} onClick={() => toggle(t)} />}
            >
              <span style={{ cursor: 'pointer' }} onClick={() => setActive(t)}>
                {t}
              </span>
            </Badge>
          ))}
        </Group>
      </Card>

      <Grid gap="md">
        <Grid.Col span={{ base: 12, md: 4, lg: 3 }}>
          <Card withBorder p="xs" h="calc(100vh - 260px)" mih={420}>
            {relations.isLoading ? (
              <Group justify="center" mt="xl">
                <Loader size="sm" />
                <Text size="sm">Lendo a estrutura do banco…</Text>
              </Group>
            ) : (
              <RelationList relations={list} active={active} selected={selected} onOpen={setActive} onToggle={toggle} />
            )}
          </Card>
        </Grid.Col>
        <Grid.Col span={{ base: 12, md: 8, lg: 9 }}>
          <Card withBorder mih={420}>
            {!active && (
              <Stack align="center" justify="center" mih={360} gap="xs">
                <IconTable size={40} stroke={1.2} color="var(--mantine-color-gray-5)" />
                <Text c="dimmed">Escolha uma tabela na lista para ver colunas, relacionamentos e uma amostra.</Text>
              </Stack>
            )}
            {active && detail.isLoading && <Loader />}
            {active && detail.isError && <Alert color="red">{detail.error.message}</Alert>}
            {detail.data && <RelationDetailView detail={detail.data} onOpen={setActive} />}
          </Card>
        </Grid.Col>
      </Grid>
    </Stack>
  );
}
