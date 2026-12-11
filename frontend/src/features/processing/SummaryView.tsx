import { Accordion, Alert, Badge, Group, List, SimpleGrid, Stack, Text } from '@mantine/core';
import type { ProcessingSummary } from '../../types/api';
import { formatNumber } from '../../utils/format';

function Stat({ label, value, color }: { label: string; value: string; color?: string }) {
  return (
    <div>
      <Text size="xs" c="dimmed">
        {label}
      </Text>
      <Text fw={700} size="lg" c={color}>
        {value}
      </Text>
    </div>
  );
}

/** Resumo da verificação: linhas, inconsistências por coluna (com exemplos) e repetidos. */
export function SummaryView({ resumo }: { resumo: ProcessingSummary }) {
  const comProblema = resumo.por_variavel.filter((v) => v.erros || v.avisos);
  const ajustadas = resumo.por_variavel.filter((v) => v.ajustes && !v.erros && !v.avisos);

  return (
    <Stack>
      <SimpleGrid cols={{ base: 2, sm: 4 }}>
        <Stat label="Linhas na planilha" value={formatNumber(resumo.linhas)} />
        <Stat
          label="Linhas com erro"
          value={formatNumber(resumo.linhas_com_erro)}
          color={resumo.linhas_com_erro ? 'red' : 'teal'}
        />
        <Stat
          label="Linhas só com aviso"
          value={formatNumber(resumo.linhas_com_aviso)}
          color={resumo.linhas_com_aviso ? 'yellow.8' : undefined}
        />
        <Stat label="Colunas preenchidas" value={`${resumo.colunas_preenchidas} de ${resumo.colunas_template}`} />
      </SimpleGrid>

      {resumo.duplicados.length > 0 && (
        <Alert color="red" variant="light" title="Valores repetidos em campos que não podem repetir">
          <List size="sm">
            {resumo.duplicados.map((d) => (
              <List.Item key={d.chave}>
                {d.cabecalho}: {formatNumber(d.valores_repetidos)} valor(es) repetido(s), em {formatNumber(d.linhas)} linhas
              </List.Item>
            ))}
          </List>
        </Alert>
      )}

      {comProblema.length === 0 ? (
        <Alert color="teal" variant="light">
          Nenhuma inconsistência encontrada.
        </Alert>
      ) : (
        <div>
          <Text fw={600} size="sm" mb={6}>
            Inconsistências por coluna
          </Text>
          <Accordion variant="separated" multiple>
            {comProblema.map((v) => (
              <Accordion.Item key={v.chave} value={v.chave}>
                <Accordion.Control>
                  <Group gap="xs">
                    <Text fw={600} size="sm" w={36}>
                      {v.coluna}
                    </Text>
                    <Text size="sm">{v.cabecalho}</Text>
                    {v.erros > 0 && (
                      <Badge color="red" variant="light">
                        {formatNumber(v.erros)} com erro
                      </Badge>
                    )}
                    {v.avisos > 0 && (
                      <Badge color="yellow" variant="light">
                        {formatNumber(v.avisos)} com aviso
                      </Badge>
                    )}
                  </Group>
                </Accordion.Control>
                <Accordion.Panel>
                  <Text size="xs" c="dimmed" mb={4}>
                    Exemplos (até 5):
                  </Text>
                  <List size="sm" spacing={2}>
                    {v.exemplos.map((e, i) => (
                      <List.Item key={i}>
                        Linha {e.linha} · <b>{e.registro}</b> — {e.mensagem}
                      </List.Item>
                    ))}
                  </List>
                </Accordion.Panel>
              </Accordion.Item>
            ))}
          </Accordion>
        </div>
      )}

      {ajustadas.length > 0 && (
        <Text size="xs" c="dimmed">
          Ajustados pelas regras do template:{' '}
          {ajustadas.map((v) => `${v.cabecalho} (${formatNumber(v.ajustes)})`).join(', ')}.
        </Text>
      )}
    </Stack>
  );
}
