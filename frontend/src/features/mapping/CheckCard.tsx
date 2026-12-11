import { Alert, Badge, Button, Card, Code, Group, List, ScrollArea, Select, SimpleGrid, Stack, Table, Text, Tooltip } from '@mantine/core';
import { IconCheck, IconEye } from '@tabler/icons-react';
import { useState } from 'react';
import type { PreviewCell } from '../../types/api';
import { formatNumber } from '../../utils/format';
import { usePreview, useValidate } from './hooks';

/** Validação com contagens (duplicação) e prévia com as regras do template aplicadas. */
export function CheckCard({ hasErrors }: { hasErrors: boolean }) {
  const validate = useValidate();
  const preview = usePreview();
  const [limite, setLimite] = useState('20');
  const v = validate.data;

  return (
    <Card withBorder>
      <Group justify="space-between" mb="xs">
        <div>
          <Text fw={600}>6. Validar e ver prévia</Text>
          <Text size="xs" c="dimmed">
            A validação conta os registros e confere se algum relacionamento multiplica linhas. A prévia mostra os valores
            como irão para a planilha.
          </Text>
        </div>
        <Group gap="xs" align="flex-end">
          <Button size="xs" variant="light" leftSection={<IconCheck size={16} />} loading={validate.isPending} onClick={() => validate.mutate()}>
            Validar mapeamento
          </Button>
          <Select size="xs" w={90} data={['10', '20', '50', '100', '200']} value={limite} onChange={(x) => setLimite(x ?? '20')} allowDeselect={false} aria-label="Registros na prévia" />
          <Button size="xs" leftSection={<IconEye size={16} />} disabled={hasErrors} loading={preview.isPending} onClick={() => preview.mutate(Number(limite))}>
            Ver prévia
          </Button>
        </Group>
      </Group>

      {validate.isError && <Alert color="red">{validate.error.message}</Alert>}
      {v && (
        <Stack gap="xs" mb="sm">
          {v.contagens && (
            <SimpleGrid cols={{ base: 2, sm: 4 }}>
              <Stat label="Linhas na planilha" value={formatNumber(v.contagens.linhas)} />
              <Stat label="Registros da tabela principal" value={formatNumber(v.contagens.registros_principal)} />
              <Stat
                label="Registros multiplicados"
                value={formatNumber(v.contagens.registros_multiplicados)}
                color={v.contagens.registros_multiplicados ? 'red' : 'teal'}
              />
              <Stat label="Tempo" value={`${formatNumber(v.contagens.tempo_ms)} ms`} />
            </SimpleGrid>
          )}
          {v.problemas.length === 0 ? (
            <Alert color="teal" variant="light">
              Mapeamento válido.
            </Alert>
          ) : (
            <Alert color={v.problemas.some((p) => p.nivel === 'erro') ? 'red' : 'yellow'} variant="light">
              <List size="sm">
                {v.problemas.map((p, i) => (
                  <List.Item key={i}>{p.mensagem}</List.Item>
                ))}
              </List>
            </Alert>
          )}
        </Stack>
      )}

      {preview.isError && <Alert color="red">{preview.error.message}</Alert>}
      {preview.data && (
        <Stack gap="xs">
          <Group gap={6}>
            {preview.data.variaveis.map((x) => {
              const r = preview.data!.resumo[x.chave];
              if (!r.erros && !r.avisos) return null;
              return (
                <Badge key={x.chave} color={r.erros ? 'red' : 'yellow'} variant="light" style={{ textTransform: 'none' }}>
                  {x.cabecalho}: {r.erros ? `${r.erros} com erro` : `${r.avisos} com aviso`}
                </Badge>
              );
            })}
          </Group>
          <ScrollArea type="auto" mah={520}>
            <Table withTableBorder withColumnBorders fz="xs" stickyHeader style={{ whiteSpace: 'nowrap' }}>
              <Table.Thead>
                <Table.Tr>
                  {preview.data.variaveis.map((x) => (
                    <Table.Th key={x.chave} c={x.preenchida ? undefined : 'dimmed'} fw={x.preenchida ? undefined : 400}>
                      <Text size="xs" c="dimmed">
                        {x.coluna}
                        {!x.preenchida && ' · em branco'}
                      </Text>
                      {x.cabecalho}
                    </Table.Th>
                  ))}
                </Table.Tr>
              </Table.Thead>
              <Table.Tbody>
                {preview.data.linhas.map((linha, i) => (
                  <Table.Tr key={i}>
                    {linha.map((c, j) => (
                      <PreviewTd key={j} cell={c} />
                    ))}
                  </Table.Tr>
                ))}
              </Table.Tbody>
            </Table>
          </ScrollArea>
          <Text size="xs" c="dimmed">
            Todas as colunas do template, na ordem do template; as que não têm origem ficam em branco. Vermelho: erro ·
            amarelo: aviso · azul: valor ajustado por uma regra (passe o mouse para ver). Consulta:{' '}
            <Code>{preview.data.sql}</Code>
          </Text>
        </Stack>
      )}
    </Card>
  );
}

function Stat({ label, value, color }: { label: string; value: string; color?: string }) {
  return (
    <div>
      <Text size="xs" c="dimmed">
        {label}
      </Text>
      <Text fw={600} c={color}>
        {value}
      </Text>
    </div>
  );
}

function PreviewTd({ cell }: { cell: PreviewCell }) {
  const msgs = [...cell.erros, ...cell.avisos, ...cell.ajustes];
  const bg = cell.erros.length
    ? 'var(--mantine-color-red-1)'
    : cell.avisos.length
      ? 'var(--mantine-color-yellow-1)'
      : cell.ajustes.length
        ? 'var(--mantine-color-blue-0)'
        : undefined;
  const content =
    cell.valor === null || cell.valor === '' ? (
      <Text span size="xs" c="dimmed">
        —
      </Text>
    ) : (
      String(cell.valor)
    );
  return (
    <Table.Td style={{ background: bg, maxWidth: 260, overflow: 'hidden', textOverflow: 'ellipsis' }}>
      {msgs.length ? (
        <Tooltip label={msgs.join(' · ')} withArrow multiline w={280}>
          <span>{content}</span>
        </Tooltip>
      ) : (
        content
      )}
    </Table.Td>
  );
}
