import { Alert, Button, Card, Checkbox, Group, Select, Stack, Switch, Table, Text } from '@mantine/core';
import { IconSearch } from '@tabler/icons-react';
import { useEffect, useState } from 'react';
import type { Mapping, TemplateVariable } from '../../types/api';
import { formatNumber } from '../../utils/format';
import { useCsosn } from './hooks';
import { CST_OPCOES } from './mappingUtils';

export function OptionsCard({
  mapping,
  variables,
  onChange,
}: {
  mapping: Mapping;
  variables: TemplateVariable[];
  onChange: (m: Mapping) => void;
}) {
  const opcionais = variables.filter((v) => v.envio_opcional);
  const temCst = variables.some((v) => v.conversao === 'csosn_cst');
  const cstMapeado = mapping.campos.cst?.tipo === 'campo';
  if (!opcionais.length && !temCst) return null;

  return (
    <Card withBorder>
      <Text fw={600} mb="xs">
        5. Opções da migração
      </Text>
      <Stack>
        {opcionais.map((v) => (
          <Switch
            key={v.chave}
            checked={mapping.envio[v.chave] ?? true}
            onChange={(e) => onChange({ ...mapping, envio: { ...mapping.envio, [v.chave]: e.currentTarget.checked } })}
            label={`Enviar ${v.cabecalho.toLowerCase()}`}
            description={
              (mapping.envio[v.chave] ?? true)
                ? `A coluna ${v.coluna} será preenchida com o valor da origem.`
                : `A coluna ${v.coluna} ficará em branco na planilha.`
            }
          />
        ))}
        {temCst && <CsosnPanel mapping={mapping} enabled={cstMapeado} onChange={onChange} />}
      </Stack>
    </Card>
  );
}

function CsosnPanel({ mapping, enabled, onChange }: { mapping: Mapping; enabled: boolean; onChange: (m: Mapping) => void }) {
  const csosn = useCsosn();
  const [marcados, setMarcados] = useState<Record<string, boolean>>({});
  const [destino, setDestino] = useState<Record<string, string>>({});

  useEffect(() => {
    if (!csosn.data) return;
    const d: Record<string, string> = {};
    const m: Record<string, boolean> = {};
    for (const e of csosn.data.encontrados) {
      d[e.csosn] = csosn.data.atual[e.csosn] ?? csosn.data.sugestao[e.csosn] ?? '00';
      m[e.csosn] = e.csosn in csosn.data.atual || Object.keys(csosn.data.atual).length === 0;
    }
    setDestino(d);
    setMarcados(m);
  }, [csosn.data]);

  const aplicar = () => {
    const mapa: Record<string, string> = {};
    for (const [c, ok] of Object.entries(marcados)) if (ok) mapa[c] = destino[c];
    onChange({ ...mapping, csosn_para_cst: mapa });
  };
  const aplicado = mapping.csosn_para_cst;

  return (
    <div>
      <Group justify="space-between" mb={6}>
        <div>
          <Text size="sm" fw={500}>
            Conversão de CSOSN para CST
          </Text>
          <Text size="xs" c="dimmed">
            Se a origem usar CSOSN (Simples Nacional), escolha o CST de cada código encontrado.
          </Text>
        </div>
        <Button size="xs" variant="light" leftSection={<IconSearch size={16} />} disabled={!enabled} loading={csosn.isPending} onClick={() => csosn.mutate()}>
          Verificar CSOSN
        </Button>
      </Group>
      {!enabled && (
        <Text size="xs" c="dimmed">
          Associe a variável CST a um campo do banco para verificar.
        </Text>
      )}
      {csosn.isError && <Alert color="red">{csosn.error.message}</Alert>}
      {csosn.data && csosn.data.encontrados.length === 0 && (
        <Alert color="teal" variant="light">
          Nenhum CSOSN encontrado em {csosn.data.campo}: os valores já são CST.
        </Alert>
      )}
      {csosn.data && csosn.data.encontrados.length > 0 && (
        <Stack gap="xs">
          <Text size="sm">
            CSOSNs encontrados em <b>{csosn.data.campo}</b>: {csosn.data.encontrados.map((e) => e.csosn).join(', ')}
          </Text>
          <Table withTableBorder fz="sm" maw={520}>
            <Table.Thead>
              <Table.Tr>
                <Table.Th w={40} />
                <Table.Th>CSOSN</Table.Th>
                <Table.Th>Mercadorias</Table.Th>
                <Table.Th>Converter para CST</Table.Th>
              </Table.Tr>
            </Table.Thead>
            <Table.Tbody>
              {csosn.data.encontrados.map((e) => (
                <Table.Tr key={e.csosn}>
                  <Table.Td>
                    <Checkbox
                      aria-label={`Converter CSOSN ${e.csosn}`}
                      checked={!!marcados[e.csosn]}
                      onChange={(ev) => setMarcados({ ...marcados, [e.csosn]: ev.currentTarget.checked })}
                    />
                  </Table.Td>
                  <Table.Td fw={600}>{e.csosn}</Table.Td>
                  <Table.Td>{formatNumber(e.quantidade)}</Table.Td>
                  <Table.Td>
                    <Select
                      size="xs"
                      w={100}
                      data={CST_OPCOES}
                      value={destino[e.csosn]}
                      onChange={(v) => v && setDestino({ ...destino, [e.csosn]: v })}
                      allowDeselect={false}
                      aria-label={`CST para o CSOSN ${e.csosn}`}
                    />
                  </Table.Td>
                </Table.Tr>
              ))}
            </Table.Tbody>
          </Table>
          <Group>
            <Button size="xs" onClick={aplicar}>
              Aplicar conversão
            </Button>
            {Object.keys(aplicado).length > 0 && (
              <Text size="xs" c="dimmed">
                Em uso: {Object.entries(aplicado).map(([c, t]) => `${c} → ${t}`).join(', ')}
              </Text>
            )}
          </Group>
          <Text size="xs" c="dimmed">
            A sugestão inicial é só um ponto de partida: confira com a regra fiscal do cliente. CSOSN desmarcado fica como
            inconsistência na prévia.
          </Text>
        </Stack>
      )}
    </div>
  );
}
