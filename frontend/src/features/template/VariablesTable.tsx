import { Badge, Code, Group, ScrollArea, SegmentedControl, Table, Text, TextInput, Tooltip } from '@mantine/core';
import { IconSearch } from '@tabler/icons-react';
import { useMemo, useState } from 'react';
import type { TemplateVariable } from '../../types/api';
import { describeRules, TYPE_LABELS } from './rules';

const norm = (s: string) => s.normalize('NFD').replace(/[̀-ͯ]/g, '').toLowerCase();

export function VariablesTable({ variables }: { variables: TemplateVariable[] }) {
  const [query, setQuery] = useState('');
  const [filter, setFilter] = useState('todas');

  const visible = useMemo(() => {
    const q = norm(query.trim());
    return variables.filter((v) => {
      if (filter === 'obrigatorias' && !v.obrigatorio) return false;
      if (filter === 'com_regras' && describeRules(v).length === 0) return false;
      if (!q) return true;
      return [v.chave, v.cabecalho, v.coluna, v.descricao ?? ''].some((s) => norm(s).includes(q));
    });
  }, [variables, query, filter]);

  return (
    <>
      <Group justify="space-between" mb="xs">
        <TextInput
          placeholder="Buscar variável, cabeçalho ou coluna"
          leftSection={<IconSearch size={16} />}
          value={query}
          onChange={(e) => setQuery(e.currentTarget.value)}
          w={320}
        />
        <SegmentedControl
          size="xs"
          value={filter}
          onChange={setFilter}
          data={[
            { value: 'todas', label: `Todas (${variables.length})` },
            { value: 'obrigatorias', label: `Obrigatórias (${variables.filter((v) => v.obrigatorio).length})` },
            { value: 'com_regras', label: 'Com regras' },
          ]}
        />
      </Group>
      <ScrollArea type="auto">
        <Table striped highlightOnHover withTableBorder fz="sm" miw={1000} verticalSpacing={6}>
          <Table.Thead>
            <Table.Tr>
              <Table.Th w={60}>Coluna</Table.Th>
              <Table.Th>Cabeçalho no template</Table.Th>
              <Table.Th>Variável</Table.Th>
              <Table.Th w={80}>Tipo</Table.Th>
              <Table.Th w={90}>Obrigatória</Table.Th>
              <Table.Th>Regras</Table.Th>
              <Table.Th>Descrição no template</Table.Th>
            </Table.Tr>
          </Table.Thead>
          <Table.Tbody>
            {visible.map((v) => (
              <Table.Tr key={v.chave}>
                <Table.Td>
                  <Text fw={600} size="sm">
                    {v.coluna}
                  </Text>
                </Table.Td>
                <Table.Td>{v.cabecalho}</Table.Td>
                <Table.Td>
                  <Code>{v.chave}</Code>
                </Table.Td>
                <Table.Td>{TYPE_LABELS[v.tipo]}</Table.Td>
                <Table.Td>
                  {v.obrigatorio ? (
                    <Badge color="red" variant="light" size="sm">
                      sim
                    </Badge>
                  ) : (
                    <Text size="sm" c="dimmed">
                      não
                    </Text>
                  )}
                </Table.Td>
                <Table.Td>
                  <Group gap={4}>
                    {describeRules(v).map((r) => (
                      <Badge key={r} variant="light" color="gray" size="sm" style={{ textTransform: 'none' }}>
                        {r}
                      </Badge>
                    ))}
                  </Group>
                </Table.Td>
                <Table.Td maw={360}>
                  <Tooltip label={v.observacao ?? v.descricao} disabled={!v.observacao && !v.descricao} multiline w={360} withArrow>
                    <Text size="xs" lineClamp={2}>
                      {v.descricao}
                      {v.observacao && (
                        <Text span size="xs" c="indigo" ml={4}>
                          ⓘ
                        </Text>
                      )}
                    </Text>
                  </Tooltip>
                </Table.Td>
              </Table.Tr>
            ))}
          </Table.Tbody>
        </Table>
      </ScrollArea>
      {visible.length === 0 && (
        <Text size="sm" c="dimmed" ta="center" mt="md">
          Nenhuma variável encontrada.
        </Text>
      )}
    </>
  );
}
