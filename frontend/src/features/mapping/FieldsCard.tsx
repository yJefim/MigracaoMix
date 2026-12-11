import { Badge, Button, Card, Group, ScrollArea, SegmentedControl, Select, Table, Text, TextInput, Tooltip } from '@mantine/core';
import { IconAlertCircle, IconBulb } from '@tabler/icons-react';
import { useMemo, useState } from 'react';
import type { ColumnInfo, Mapping, MappingProblem, TemplateVariable } from '../../types/api';
import { describeRules } from '../template/rules';
import { includedTables, setField, SEP, sourceToValue, valueToSource } from './mappingUtils';

interface Props {
  mapping: Mapping;
  variables: TemplateVariable[];
  columns: Record<string, ColumnInfo[] | undefined>;
  problems: MappingProblem[];
  suggested: Set<string>;
  loadingSuggestions: boolean;
  onSuggest: () => void;
  onChange: (m: Mapping, touched?: string) => void;
}

export function FieldsCard({ mapping, variables, columns, problems, suggested, loadingSuggestions, onSuggest, onChange }: Props) {
  const [filter, setFilter] = useState('todas');
  const tables = includedTables(mapping);

  const options = useMemo(
    () => [
      {
        group: 'Opções',
        items: [
          { value: '__vazio__', label: 'Não preencher' },
          { value: '__fixo__', label: 'Valor fixo…' },
        ],
      },
      ...tables.map((t) => ({
        group: t,
        items: (columns[t] ?? []).map((c) => ({ value: `${t}${SEP}${c.name}`, label: `${t}.${c.name} · ${c.type}` })),
      })),
    ],
    [tables, columns],
  );

  const erros = new Map(problems.filter((p) => p.variavel && p.nivel === 'erro').map((p) => [p.variavel!, p.mensagem]));
  const visible = variables.filter((v) => {
    const o = mapping.campos[v.chave];
    if (filter === 'obrigatorias') return v.obrigatorio;
    if (filter === 'pendentes') return v.obrigatorio && (!o || o.tipo === 'vazio') && !v.padrao && !v.gerar_sequencia;
    if (filter === 'mapeadas') return o && o.tipo !== 'vazio';
    return true;
  });
  const mapped = variables.filter((v) => mapping.campos[v.chave] && mapping.campos[v.chave].tipo !== 'vazio').length;

  return (
    <Card withBorder>
      <Group justify="space-between" mb="xs">
        <div>
          <Text fw={600}>4. Variáveis do template</Text>
          <Text size="xs" c="dimmed">
            {mapped} de {variables.length} com origem definida. Variáveis sem origem ficam em branco — exceto as que têm
            valor padrão (ex.: embalagem UN, seção GERAL).
          </Text>
        </div>
        <Group gap="xs">
          <SegmentedControl
            size="xs"
            value={filter}
            onChange={setFilter}
            data={[
              { value: 'todas', label: 'Todas' },
              { value: 'obrigatorias', label: 'Obrigatórias' },
              { value: 'pendentes', label: `Pendentes (${[...erros.keys()].length})` },
              { value: 'mapeadas', label: 'Mapeadas' },
            ]}
          />
          <Button size="xs" variant="light" leftSection={<IconBulb size={16} />} loading={loadingSuggestions} onClick={onSuggest} disabled={!tables.length}>
            Sugerir campos
          </Button>
        </Group>
      </Group>

      <ScrollArea type="auto">
        <Table striped withTableBorder fz="sm" miw={980} verticalSpacing={6}>
          <Table.Thead>
            <Table.Tr>
              <Table.Th w={56}>Coluna</Table.Th>
              <Table.Th w={220}>Variável</Table.Th>
              <Table.Th>Origem do valor</Table.Th>
              <Table.Th w={300}>Regras aplicadas</Table.Th>
            </Table.Tr>
          </Table.Thead>
          <Table.Tbody>
            {visible.map((v) => {
              const o = mapping.campos[v.chave];
              const erro = erros.get(v.chave);
              return (
                <Table.Tr key={v.chave}>
                  <Table.Td fw={600}>{v.coluna}</Table.Td>
                  <Table.Td>
                    <Group gap={4} wrap="nowrap">
                      <Text size="sm">{v.cabecalho}</Text>
                      {v.obrigatorio && (
                        <Badge size="xs" color="red" variant="light">
                          obrigatória
                        </Badge>
                      )}
                      {erro && (
                        <Tooltip label={erro} withArrow multiline w={260}>
                          <IconAlertCircle size={16} color="var(--mantine-color-red-6)" />
                        </Tooltip>
                      )}
                    </Group>
                  </Table.Td>
                  <Table.Td>
                    <Group gap="xs" wrap="nowrap">
                      <Select
                        size="xs"
                        w={360}
                        searchable
                        clearable
                        placeholder={v.padrao ? `sem origem → ${v.padrao}` : v.gerar_sequencia ? 'sem origem → numera 1, 2, 3…' : 'Escolha o campo'}
                        data={options}
                        value={sourceToValue(o) || null}
                        onChange={(val) => onChange(setField(mapping, v.chave, valueToSource(val, o)), v.chave)}
                        aria-label={`Origem de ${v.cabecalho}`}
                        maxDropdownHeight={320}
                      />
                      {o?.tipo === 'fixo' && (
                        <TextInput
                          size="xs"
                          w={160}
                          placeholder="Valor"
                          value={o.valor ?? ''}
                          onChange={(e) => onChange(setField(mapping, v.chave, { tipo: 'fixo', valor: e.currentTarget.value }), v.chave)}
                          aria-label={`Valor fixo de ${v.cabecalho}`}
                        />
                      )}
                      {suggested.has(v.chave) && (
                        <Badge size="xs" color="blue" variant="light">
                          sugerido
                        </Badge>
                      )}
                    </Group>
                  </Table.Td>
                  <Table.Td>
                    <Group gap={4}>
                      {describeRules(v).map((r) => (
                        <Badge key={r} size="xs" color="gray" variant="light" style={{ textTransform: 'none' }}>
                          {r}
                        </Badge>
                      ))}
                    </Group>
                  </Table.Td>
                </Table.Tr>
              );
            })}
          </Table.Tbody>
        </Table>
      </ScrollArea>
    </Card>
  );
}
