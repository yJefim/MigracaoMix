import { Badge, Checkbox, Group, ScrollArea, SegmentedControl, Stack, Text, TextInput, UnstyledButton } from '@mantine/core';
import { IconSearch } from '@tabler/icons-react';
import { useMemo, useState } from 'react';
import type { RelationSummary } from '../../types/api';
import classes from './RelationList.module.css';

type Filter = 'todas' | 'tabelas' | 'views' | 'selecionadas';

interface Props {
  relations: RelationSummary[];
  active: string | null;
  selected: string[];
  onOpen: (name: string) => void;
  onToggle: (name: string) => void;
}

/** Normaliza para busca sem acento e sem diferença de maiúsculas. */
const norm = (s: string) => s.normalize('NFD').replace(/[̀-ͯ]/g, '').toLowerCase();

export function filterRelations(relations: RelationSummary[], query: string, filter: Filter, selected: string[]) {
  const q = norm(query.trim());
  return relations.filter((r) => {
    if (filter === 'tabelas' && r.kind === 'view') return false;
    if (filter === 'views' && r.kind !== 'view') return false;
    if (filter === 'selecionadas' && !selected.includes(r.name)) return false;
    if (!q) return true;
    return norm(r.name).includes(q) || (r.description ? norm(r.description).includes(q) : false);
  });
}

export function RelationList({ relations, active, selected, onOpen, onToggle }: Props) {
  const [query, setQuery] = useState('');
  const [filter, setFilter] = useState<Filter>('todas');
  const visible = useMemo(() => filterRelations(relations, query, filter, selected), [relations, query, filter, selected]);

  return (
    <Stack gap="xs" h="100%">
      <TextInput
        placeholder="Buscar tabela ou descrição"
        leftSection={<IconSearch size={16} />}
        value={query}
        onChange={(e) => setQuery(e.currentTarget.value)}
      />
      <SegmentedControl
        size="xs"
        fullWidth
        value={filter}
        onChange={(v) => setFilter(v as Filter)}
        data={[
          { value: 'todas', label: 'Todas' },
          { value: 'tabelas', label: 'Tabelas' },
          { value: 'views', label: 'Views' },
          { value: 'selecionadas', label: `Selec. (${selected.length})` },
        ]}
      />
      <Text size="xs" c="dimmed">
        {visible.length} de {relations.length}
      </Text>
      <ScrollArea style={{ flex: 1 }} type="auto" offsetScrollbars>
        {visible.map((r) => (
          <Group
            key={r.name}
            gap={6}
            wrap="nowrap"
            className={classes.row}
            data-active={r.name === active || undefined}
          >
            <Checkbox
              size="xs"
              aria-label={`Selecionar ${r.name} para o mapeamento`}
              checked={selected.includes(r.name)}
              onChange={() => onToggle(r.name)}
            />
            <UnstyledButton className={classes.button} onClick={() => onOpen(r.name)}>
              <Group gap={6} wrap="nowrap">
                <Text size="sm" fw={500} truncate>
                  {r.name}
                </Text>
                {r.kind === 'view' && (
                  <Badge size="xs" variant="light" color="grape">
                    view
                  </Badge>
                )}
              </Group>
              <Text size="xs" c="dimmed" truncate>
                {r.columns} col.{r.has_primary_key ? ' · PK' : ''}
                {r.foreign_keys ? ` · ${r.foreign_keys} FK` : ''}
                {r.referenced_by ? ` · ref. por ${r.referenced_by}` : ''}
                {r.description ? ` · ${r.description}` : ''}
              </Text>
            </UnstyledButton>
          </Group>
        ))}
        {visible.length === 0 && (
          <Text size="sm" c="dimmed" ta="center" mt="md">
            Nenhuma tabela encontrada.
          </Text>
        )}
      </ScrollArea>
    </Stack>
  );
}
