import {
  Alert,
  Anchor,
  Badge,
  Button,
  Code,
  Group,
  Loader,
  ScrollArea,
  Select,
  Stack,
  Table,
  Tabs,
  Text,
  Title,
  Tooltip,
} from '@mantine/core';
import { IconArrowRight, IconKey, IconLink, IconPlayerPlay, IconSum } from '@tabler/icons-react';
import { useEffect, useState } from 'react';
import type { CellValue, ForeignKeyInfo, RelationDetail } from '../../types/api';
import { formatNumber } from '../../utils/format';
import { useCount, useSample } from './hooks';

interface Props {
  detail: RelationDetail;
  onOpen: (name: string) => void;
}

export function RelationDetailView({ detail, onOpen }: Props) {
  const [tab, setTab] = useState<string | null>('colunas');
  const sample = useSample();
  const count = useCount();
  const [limit, setLimit] = useState('50');

  // Trocar de tabela limpa amostra e contagem da anterior.
  useEffect(() => {
    sample.reset();
    count.reset();
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [detail.name]);

  return (
    <Stack gap="sm">
      <div>
        <Group gap="xs">
          <Title order={3}>{detail.name}</Title>
          <Badge variant="light" color={detail.kind === 'view' ? 'grape' : 'indigo'}>
            {detail.kind}
          </Badge>
          {detail.primary_key.length > 0 ? (
            <Badge variant="light" color="yellow" leftSection={<IconKey size={12} />}>
              PK: {detail.primary_key.join(', ')}
            </Badge>
          ) : (
            detail.kind !== 'view' && (
              <Badge variant="light" color="gray">
                sem chave primária
              </Badge>
            )
          )}
        </Group>
        {detail.description && (
          <Text size="sm" c="dimmed" mt={4}>
            {detail.description}
          </Text>
        )}
      </div>

      <Tabs value={tab} onChange={setTab} keepMounted={false}>
        <Tabs.List>
          <Tabs.Tab value="colunas">Colunas ({detail.columns.length})</Tabs.Tab>
          <Tabs.Tab value="relacionamentos">
            Relacionamentos ({detail.foreign_keys.length + detail.referenced_by.length})
          </Tabs.Tab>
          <Tabs.Tab value="indices">Índices ({detail.indexes.length})</Tabs.Tab>
          <Tabs.Tab value="amostra">Amostra</Tabs.Tab>
        </Tabs.List>

        <Tabs.Panel value="colunas" pt="sm">
          <ScrollArea type="auto">
            <Table striped highlightOnHover withTableBorder fz="sm" miw={720}>
              <Table.Thead>
                <Table.Tr>
                  <Table.Th w={40}>#</Table.Th>
                  <Table.Th>Coluna</Table.Th>
                  <Table.Th>Tipo</Table.Th>
                  <Table.Th w={80}>Nulo</Table.Th>
                  <Table.Th>Descrição</Table.Th>
                </Table.Tr>
              </Table.Thead>
              <Table.Tbody>
                {detail.columns.map((c) => (
                  <Table.Tr key={c.name}>
                    <Table.Td c="dimmed">{c.position + 1}</Table.Td>
                    <Table.Td>
                      <Group gap={4} wrap="nowrap">
                        {c.primary_key && (
                          <Tooltip label="Chave primária">
                            <IconKey size={14} color="var(--mantine-color-yellow-7)" />
                          </Tooltip>
                        )}
                        {c.foreign_key && (
                          <Tooltip label="Chave estrangeira">
                            <IconLink size={14} color="var(--mantine-color-indigo-6)" />
                          </Tooltip>
                        )}
                        <Text size="sm" fw={500}>
                          {c.name}
                        </Text>
                        {c.computed && (
                          <Badge size="xs" variant="light" color="gray">
                            calculada
                          </Badge>
                        )}
                      </Group>
                    </Table.Td>
                    <Table.Td>
                      <Code>{c.type}</Code>
                      {c.domain && (
                        <Text size="xs" c="dimmed">
                          domínio {c.domain}
                        </Text>
                      )}
                    </Table.Td>
                    <Table.Td>{c.nullable ? 'sim' : <b>não</b>}</Table.Td>
                    <Table.Td>
                      <Text size="xs">{c.description}</Text>
                    </Table.Td>
                  </Table.Tr>
                ))}
              </Table.Tbody>
            </Table>
          </ScrollArea>
        </Tabs.Panel>

        <Tabs.Panel value="relacionamentos" pt="sm">
          <Stack>
            <FkTable
              title="Esta tabela aponta para"
              empty="Nenhuma chave estrangeira declarada nesta tabela."
              fks={detail.foreign_keys}
              target={(fk) => fk.ref_table}
              onOpen={onOpen}
            />
            <FkTable
              title="Tabelas que apontam para esta"
              empty="Nenhuma outra tabela referencia esta."
              fks={detail.referenced_by}
              target={(fk) => fk.table}
              onOpen={onOpen}
            />
            <Alert color="gray" variant="light">
              Só aparecem as chaves estrangeiras <b>declaradas</b> no banco. Muitos sistemas relacionam tabelas sem
              declarar a chave; esses relacionamentos poderão ser configurados manualmente no mapeamento.
            </Alert>
          </Stack>
        </Tabs.Panel>

        <Tabs.Panel value="indices" pt="sm">
          {detail.indexes.length === 0 ? (
            <Text size="sm" c="dimmed">
              Nenhum índice.
            </Text>
          ) : (
            <Table withTableBorder fz="sm">
              <Table.Thead>
                <Table.Tr>
                  <Table.Th>Índice</Table.Th>
                  <Table.Th>Colunas</Table.Th>
                  <Table.Th>Tipo</Table.Th>
                </Table.Tr>
              </Table.Thead>
              <Table.Tbody>
                {detail.indexes.map((i) => (
                  <Table.Tr key={i.name}>
                    <Table.Td>{i.name}</Table.Td>
                    <Table.Td>{i.columns.join(', ')}</Table.Td>
                    <Table.Td>
                      <Group gap={4}>
                        {i.unique && <Badge size="xs">único</Badge>}
                        {i.descending && <Badge size="xs" variant="light">desc.</Badge>}
                        {!i.active && (
                          <Badge size="xs" color="red" variant="light">
                            inativo
                          </Badge>
                        )}
                      </Group>
                    </Table.Td>
                  </Table.Tr>
                ))}
              </Table.Tbody>
            </Table>
          )}
        </Tabs.Panel>

        <Tabs.Panel value="amostra" pt="sm">
          <Stack gap="sm">
            <Group gap="xs" align="flex-end">
              <Select
                label="Registros"
                w={110}
                data={['10', '50', '100', '200']}
                value={limit}
                onChange={(v) => setLimit(v ?? '50')}
                allowDeselect={false}
              />
              <Button
                leftSection={<IconPlayerPlay size={16} />}
                loading={sample.isPending}
                onClick={() => sample.mutate({ name: detail.name, limit: Number(limit) })}
              >
                Carregar amostra
              </Button>
              <Tooltip label="Em tabelas grandes a contagem pode levar alguns minutos" withArrow>
                <Button
                  variant="default"
                  leftSection={<IconSum size={16} />}
                  loading={count.isPending}
                  onClick={() => count.mutate(detail.name)}
                >
                  Contar registros
                </Button>
              </Tooltip>
              {count.data && (
                <Text size="sm">
                  <b>{formatNumber(count.data.count)}</b> registros ({formatNumber(count.data.elapsed_ms)} ms)
                </Text>
              )}
            </Group>
            {count.isError && <Alert color="red">{count.error.message}</Alert>}
            {sample.isError && <Alert color="red">{sample.error.message}</Alert>}
            {sample.isPending && <Loader size="sm" />}
            {sample.data && <SampleTable columns={sample.data.columns} rows={sample.data.rows} />}
            {sample.data && (
              <Text size="xs" c="dimmed">
                {sample.data.rows.length} registro(s) em {formatNumber(sample.data.elapsed_ms)} ms · consulta:{' '}
                <Code>{sample.data.sql}</Code>
              </Text>
            )}
            <Text size="xs" c="dimmed">
              Acentos aparecendo errado? Desconecte e conecte de novo escolhendo outro charset — em bancos brasileiros,
              normalmente WIN1252. Textos longos aparecem cortados só nesta visualização.
            </Text>
          </Stack>
        </Tabs.Panel>
      </Tabs>
    </Stack>
  );
}

function FkTable({
  title,
  empty,
  fks,
  target,
  onOpen,
}: {
  title: string;
  empty: string;
  fks: ForeignKeyInfo[];
  target: (fk: ForeignKeyInfo) => string;
  onOpen: (name: string) => void;
}) {
  return (
    <div>
      <Text fw={600} size="sm" mb={6}>
        {title}
      </Text>
      {fks.length === 0 ? (
        <Text size="sm" c="dimmed">
          {empty}
        </Text>
      ) : (
        <Table withTableBorder fz="sm">
          <Table.Tbody>
            {fks.map((fk) => (
              <Table.Tr key={fk.name}>
                <Table.Td>
                  <Group gap={6} wrap="nowrap">
                    <Text size="sm">
                      {fk.table}.<b>{fk.columns.join(', ')}</b>
                    </Text>
                    <IconArrowRight size={14} />
                    <Text size="sm">
                      <Anchor component="button" size="sm" onClick={() => onOpen(target(fk))}>
                        {fk.ref_table}
                      </Anchor>
                      .<b>{fk.ref_columns.join(', ')}</b>
                    </Text>
                  </Group>
                  {target(fk) === fk.table && (
                    <Anchor component="button" size="xs" onClick={() => onOpen(fk.table)}>
                      abrir {fk.table}
                    </Anchor>
                  )}
                </Table.Td>
                <Table.Td>
                  <Text size="xs" c="dimmed">
                    {fk.name}
                  </Text>
                </Table.Td>
              </Table.Tr>
            ))}
          </Table.Tbody>
        </Table>
      )}
    </div>
  );
}

function SampleTable({ columns, rows }: { columns: string[]; rows: CellValue[][] }) {
  if (rows.length === 0)
    return (
      <Text size="sm" c="dimmed">
        A tabela está vazia.
      </Text>
    );
  return (
    <ScrollArea type="auto" mah={480}>
      <Table striped withTableBorder withColumnBorders fz="xs" stickyHeader style={{ whiteSpace: 'nowrap' }}>
        <Table.Thead>
          <Table.Tr>
            {columns.map((c) => (
              <Table.Th key={c}>{c}</Table.Th>
            ))}
          </Table.Tr>
        </Table.Thead>
        <Table.Tbody>
          {rows.map((row, i) => (
            <Table.Tr key={i}>
              {row.map((v, j) => (
                <Table.Td key={j} maw={320} style={{ overflow: 'hidden', textOverflow: 'ellipsis' }}>
                  {v === null ? (
                    <Text span size="xs" c="dimmed" fs="italic">
                      NULL
                    </Text>
                  ) : (
                    String(v)
                  )}
                </Table.Td>
              ))}
            </Table.Tr>
          ))}
        </Table.Tbody>
      </Table>
    </ScrollArea>
  );
}
