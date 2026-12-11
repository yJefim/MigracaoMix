import { ActionIcon, Button, Card, Group, Select, Stack, Text, TextInput } from '@mantine/core';
import { IconPlus, IconTrash } from '@tabler/icons-react';
import type { ColumnInfo, Filter, FilterOperator, Mapping } from '../../types/api';
import { includedTables } from './mappingUtils';

const OPERADORES: { value: FilterOperator; label: string }[] = [
  { value: '=', label: 'igual a' },
  { value: '<>', label: 'diferente de' },
  { value: '>', label: 'maior que' },
  { value: '>=', label: 'maior ou igual' },
  { value: '<', label: 'menor que' },
  { value: '<=', label: 'menor ou igual' },
  { value: 'IS NULL', label: 'está vazio' },
  { value: 'IS NOT NULL', label: 'não está vazio' },
];

export function FiltersCard({
  mapping,
  columns,
  onChange,
}: {
  mapping: Mapping;
  columns: Record<string, ColumnInfo[] | undefined>;
  onChange: (m: Mapping) => void;
}) {
  const tables = includedTables(mapping);
  const update = (i: number, patch: Partial<Filter>) =>
    onChange({ ...mapping, filtros: mapping.filtros.map((f, k) => (k === i ? { ...f, ...patch } : f)) });

  return (
    <Card withBorder>
      <Group justify="space-between" mb="xs">
        <div>
          <Text fw={600}>3. Filtros (opcional)</Text>
          <Text size="xs" c="dimmed">
            Ex.: só produtos ativos. Sem filtro, todos os registros da tabela principal entram.
          </Text>
        </div>
        <Button
          size="xs"
          variant="light"
          leftSection={<IconPlus size={16} />}
          disabled={!mapping.tabela_principal}
          onClick={() =>
            onChange({
              ...mapping,
              filtros: [...mapping.filtros, { tabela: mapping.tabela_principal!, coluna: '', operador: '=', valor: '' }],
            })
          }
        >
          Adicionar filtro
        </Button>
      </Group>
      <Stack gap="xs">
        {mapping.filtros.map((f, i) => (
          <Group key={i} gap="xs" wrap="nowrap" align="flex-end">
            <Select size="xs" w={170} data={tables} value={f.tabela} onChange={(v) => v && update(i, { tabela: v, coluna: '' })} aria-label="Tabela" />
            <Select
              size="xs"
              w={200}
              searchable
              placeholder="Coluna"
              data={(columns[f.tabela] ?? []).map((c) => c.name)}
              value={f.coluna || null}
              onChange={(v) => update(i, { coluna: v ?? '' })}
              aria-label="Coluna"
            />
            <Select
              size="xs"
              w={150}
              data={OPERADORES}
              value={f.operador}
              onChange={(v) => v && update(i, { operador: v as FilterOperator, valor: v.includes('NULL') ? null : f.valor ?? '' })}
              aria-label="Operador"
              allowDeselect={false}
            />
            {!f.operador.includes('NULL') && (
              <TextInput size="xs" w={160} placeholder="Valor" value={f.valor ?? ''} onChange={(e) => update(i, { valor: e.currentTarget.value })} aria-label="Valor" />
            )}
            <ActionIcon variant="subtle" color="red" aria-label="Remover filtro" onClick={() => onChange({ ...mapping, filtros: mapping.filtros.filter((_, k) => k !== i) })}>
              <IconTrash size={16} />
            </ActionIcon>
          </Group>
        ))}
      </Stack>
    </Card>
  );
}
