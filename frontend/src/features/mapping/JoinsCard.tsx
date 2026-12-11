import { ActionIcon, Alert, Badge, Button, Card, Group, Popover, Select, Stack, Table, Text, TextInput } from '@mantine/core';
import { IconBulb, IconPlus, IconTrash } from '@tabler/icons-react';
import { useState } from 'react';
import type { ColumnInfo, Join, JoinSuggestion, Mapping, RelationSummary } from '../../types/api';
import { includedTables, removeJoin, setJoinMode } from './mappingUtils';

interface Props {
  mapping: Mapping;
  relations: RelationSummary[];
  columns: Record<string, ColumnInfo[] | undefined>;
  suggestions: JoinSuggestion[] | undefined;
  loadingSuggestions: boolean;
  onSuggest: () => void;
  onChange: (m: Mapping) => void;
}

const colData = (cols: ColumnInfo[] | undefined) => (cols ?? []).map((c) => ({ value: c.name, label: `${c.name} · ${c.type}` }));

export function JoinsCard({ mapping, relations, columns, suggestions, loadingSuggestions, onSuggest, onChange }: Props) {
  const included = includedTables(mapping);
  const pending = (suggestions ?? []).filter((s) => !included.includes(s.tabela));

  const addJoin = (j: Join) => onChange({ ...mapping, juncoes: [...mapping.juncoes, j] });
  const updateJoin = (tabela: string, patch: Partial<Join>) =>
    onChange({ ...mapping, juncoes: mapping.juncoes.map((j) => (j.tabela === tabela ? { ...j, ...patch } : j)) });

  return (
    <Card withBorder>
      <Group justify="space-between" mb="xs">
        <div>
          <Text fw={600}>2. Relacionamentos</Text>
          <Text size="xs" c="dimmed">
            Outras tabelas ligadas à principal (seção, grupo, estoque…). Os registros da principal nunca são perdidos.
          </Text>
        </div>
        <Group gap="xs">
          <Button size="xs" variant="light" leftSection={<IconBulb size={16} />} loading={loadingSuggestions} onClick={onSuggest}>
            Sugerir
          </Button>
          <AddJoin mapping={mapping} relations={relations} columns={columns} onAdd={addJoin} />
        </Group>
      </Group>

      {mapping.juncoes.length === 0 && (
        <Text size="sm" c="dimmed">
          Nenhum relacionamento. Use só a tabela principal ou acrescente as tabelas de que precisa.
        </Text>
      )}
      {mapping.juncoes.length > 0 && (
        <Table withTableBorder fz="sm" verticalSpacing={6}>
          <Table.Tbody>
            {mapping.juncoes.map((j) => (
              <Table.Tr key={j.tabela}>
                <Table.Td>
                  <Text fw={600} size="sm">
                    {j.tabela}
                  </Text>
                  {j.condicoes.map((c, i) => (
                    <Text key={i} size="xs" c="dimmed">
                      {j.tabela}.{c.coluna_destino} = {c.tabela_origem}.{c.coluna_origem}
                    </Text>
                  ))}
                </Table.Td>
                <Table.Td>
                  <Group gap={4}>
                    {j.condicoes_fixas.map((cf, i) => (
                      <Badge
                        key={i}
                        variant="light"
                        style={{ textTransform: 'none' }}
                        rightSection={
                          <ActionIcon
                            size="xs"
                            variant="transparent"
                            aria-label="Remover condição"
                            onClick={() => updateJoin(j.tabela, { condicoes_fixas: j.condicoes_fixas.filter((_, k) => k !== i) })}
                          >
                            ×
                          </ActionIcon>
                        }
                      >
                        {cf.coluna} = {cf.valor}
                      </Badge>
                    ))}
                    <AddFixed
                      cols={columns[j.tabela]}
                      onAdd={(cf) => updateJoin(j.tabela, { condicoes_fixas: [...j.condicoes_fixas, cf] })}
                    />
                  </Group>
                </Table.Td>
                <Table.Td w={230}>
                  <Select
                    size="xs"
                    aria-label={`Registros de ${j.tabela}`}
                    data={[
                      { value: 'todos', label: 'Todos os registros' },
                      { value: 'primeiro', label: 'Só o primeiro (1 por linha)' },
                    ]}
                    value={j.modo}
                    onChange={(v) => v && onChange(setJoinMode(mapping, j.tabela, v as Join['modo']))}
                    allowDeselect={false}
                  />
                </Table.Td>
                <Table.Td w={40}>
                  <ActionIcon variant="subtle" color="red" aria-label={`Remover ${j.tabela}`} onClick={() => onChange(removeJoin(mapping, j.tabela))}>
                    <IconTrash size={16} />
                  </ActionIcon>
                </Table.Td>
              </Table.Tr>
            ))}
          </Table.Tbody>
        </Table>
      )}

      {pending.length > 0 && (
        <Alert color="blue" variant="light" mt="sm" title="Sugestões de relacionamento" icon={<IconBulb size={16} />}>
          <Stack gap={6}>
            {pending.map((s, i) => (
              <Group key={i} justify="space-between" wrap="nowrap">
                <Text size="sm">
                  <b>{s.tabela}</b>:{' '}
                  {s.condicoes.map((c) => `${s.tabela}.${c.coluna_destino} = ${c.tabela_origem}.${c.coluna_origem}`).join(' e ')}{' '}
                  <Text span size="xs" c="dimmed">
                    ({s.motivo})
                  </Text>
                </Text>
                <Button
                  size="xs"
                  variant="white"
                  onClick={() => addJoin({ tabela: s.tabela, tipo: 'LEFT', modo: 'todos', condicoes: s.condicoes, condicoes_fixas: [] })}
                >
                  Adicionar
                </Button>
              </Group>
            ))}
          </Stack>
        </Alert>
      )}
    </Card>
  );
}

function AddFixed({ cols, onAdd }: { cols: ColumnInfo[] | undefined; onAdd: (cf: { coluna: string; valor: string }) => void }) {
  const [open, setOpen] = useState(false);
  const [coluna, setColuna] = useState<string | null>(null);
  const [valor, setValor] = useState('');
  return (
    <Popover opened={open} onChange={setOpen} width={280} withArrow shadow="md">
      <Popover.Target>
        <Button size="compact-xs" variant="subtle" onClick={() => setOpen((o) => !o)}>
          + condição fixa
        </Button>
      </Popover.Target>
      <Popover.Dropdown>
        <Stack gap="xs">
          <Text size="xs" c="dimmed">
            Ex.: LOJA = 1, para trazer o estoque de uma loja só.
          </Text>
          <Select label="Coluna" searchable data={colData(cols)} value={coluna} onChange={setColuna} comboboxProps={{ withinPortal: false }} />
          <TextInput label="Valor" value={valor} onChange={(e) => setValor(e.currentTarget.value)} />
          <Button
            size="xs"
            disabled={!coluna || valor === ''}
            onClick={() => {
              onAdd({ coluna: coluna!, valor });
              setOpen(false);
              setColuna(null);
              setValor('');
            }}
          >
            Adicionar
          </Button>
        </Stack>
      </Popover.Dropdown>
    </Popover>
  );
}

function AddJoin({
  mapping,
  relations,
  columns,
  onAdd,
}: {
  mapping: Mapping;
  relations: RelationSummary[];
  columns: Record<string, ColumnInfo[] | undefined>;
  onAdd: (j: Join) => void;
}) {
  const included = includedTables(mapping);
  const [open, setOpen] = useState(false);
  const [destino, setDestino] = useState<string | null>(null);
  const [origem, setOrigem] = useState<string | null>(null);
  const [colOrigem, setColOrigem] = useState<string | null>(null);
  const [colDestino, setColDestino] = useState<string | null>(null);
  const reset = () => [setDestino, setOrigem, setColOrigem, setColDestino].forEach((f) => f(null));

  return (
    <Popover opened={open} onChange={setOpen} width={360} withArrow shadow="md" position="bottom-end">
      <Popover.Target>
        <Button size="xs" leftSection={<IconPlus size={16} />} disabled={!mapping.tabela_principal} onClick={() => setOpen((o) => !o)}>
          Adicionar
        </Button>
      </Popover.Target>
      <Popover.Dropdown>
        <Stack gap="xs">
          <Select
            label="Tabela a incluir"
            searchable
            data={relations.filter((r) => !included.includes(r.name)).map((r) => r.name)}
            value={destino}
            onChange={setDestino}
            comboboxProps={{ withinPortal: false }}
          />
          <Select label="Ligada à tabela" data={included} value={origem} onChange={setOrigem} comboboxProps={{ withinPortal: false }} />
          <Group grow>
            <Select
              label={origem ? `Coluna de ${origem}` : 'Coluna'}
              searchable
              data={origem ? colData(columns[origem]) : []}
              value={colOrigem}
              onChange={setColOrigem}
              comboboxProps={{ withinPortal: false }}
            />
            <Select
              label={destino ? `Coluna de ${destino}` : 'Coluna'}
              searchable
              data={destino ? colData(columns[destino]) : []}
              value={colDestino}
              onChange={setColDestino}
              comboboxProps={{ withinPortal: false }}
            />
          </Group>
          <Button
            size="xs"
            disabled={!destino || !origem || !colOrigem || !colDestino}
            onClick={() => {
              onAdd({
                tabela: destino!,
                tipo: 'LEFT',
                modo: 'todos',
                condicoes: [{ tabela_origem: origem!, coluna_origem: colOrigem!, coluna_destino: colDestino! }],
                condicoes_fixas: [],
              });
              setOpen(false);
              reset();
            }}
          >
            Incluir relacionamento
          </Button>
        </Stack>
      </Popover.Dropdown>
    </Popover>
  );
}
