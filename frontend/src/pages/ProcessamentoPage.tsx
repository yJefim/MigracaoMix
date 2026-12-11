import { Alert, Button, Card, Checkbox, Group, Loader, Progress, SimpleGrid, Stack, Text, Title } from '@mantine/core';
import { IconFileSpreadsheet, IconPlayerStop, IconSearch } from '@tabler/icons-react';
import { useEffect, useState } from 'react';
import { useNavigate } from 'react-router-dom';
import { useConnectionStatus } from '../features/connection/hooks';
import { useMappingState } from '../features/mapping/hooks';
import { isRunning, useCancelProcessing, useProcessing, useStartProcessing } from '../features/processing/hooks';
import { SummaryView } from '../features/processing/SummaryView';
import { useCurrentSession, useCurrentSystem } from '../features/session/hooks';
import { useTemplate } from '../features/template/hooks';
import { formatNumber } from '../utils/format';

export function ProcessamentoPage() {
  const navigate = useNavigate();
  const session = useCurrentSession();
  const sistema = useCurrentSystem();
  const conn = useConnectionStatus();
  const template = useTemplate(session.data?.id);
  const mapping = useMappingState();
  const proc = useProcessing();
  const start = useStartProcessing();
  const cancel = useCancelProcessing();
  const [pular, setPular] = useState(false);

  const p = proc.data;
  const rodando = isRunning(p?.estado);

  // Terminou de gerar: vai para o Resultado.
  useEffect(() => {
    if (p?.modo === 'gerar' && p.estado === 'concluido') navigate('/resultado');
  }, [p?.modo, p?.estado, navigate]);

  if (session.isLoading || conn.isLoading || template.isLoading || mapping.isLoading || proc.isLoading) return <Loader />;

  const m = mapping.data?.mapeamento;
  const erros = (mapping.data?.problemas ?? []).filter((x) => x.nivel === 'erro');
  const faltando = [];
  if (!conn.data?.connection) faltando.push({ label: 'Conectar o banco', path: '/conexao' });
  if (!template.data) faltando.push({ label: 'Escolher o template', path: '/template' });
  if (template.data && conn.data?.connection && (!m?.tabela_principal || erros.length))
    faltando.push({ label: 'Concluir o mapeamento', path: '/mapeamento' });

  if (faltando.length) {
    return (
      <Stack maw={720}>
        <Title order={2}>Processamento</Title>
        <Alert color="blue" title="Antes de processar">
          É preciso ter o banco conectado, o template escolhido e o mapeamento sem pendências.
          {erros.length > 0 && ` O mapeamento tem ${erros.length} pendência(s).`}
        </Alert>
        <Group>
          {faltando.map((f) => (
            <Button key={f.path} onClick={() => navigate(f.path)}>
              {f.label}
            </Button>
          ))}
        </Group>
      </Stack>
    );
  }

  const preenchidas = Object.values(m!.campos).filter((o) => o.tipo !== 'vazio').length;
  const analise = p?.modo === 'analisar' && p.estado === 'concluido' ? p.resumo : null;

  return (
    <Stack maw={1100}>
      <div>
        <Title order={2}>Processamento</Title>
        <Text c="dimmed">Confira os dados antes de gerar. Nada é gravado até você clicar em "Gerar planilha".</Text>
      </div>

      <Card withBorder>
        <SimpleGrid cols={{ base: 2, sm: 4 }}>
          <Info label="Sistema" value={sistema?.nome ?? '—'} />
          <Info label="Banco" value={conn.data!.connection!.file_name} />
          <Info label="Template" value={template.data!.file.file_name.replace(/\.xlsx$/i, '')} />
          <Info label="Tabela principal" value={`${m!.tabela_principal} · ${preenchidas} campos mapeados`} />
          <Info label="Estoque" value={m!.envio.estoque === false ? 'não será enviado' : 'será enviado'} />
          <Info
            label="Conversão CSOSN → CST"
            value={Object.keys(m!.csosn_para_cst).length ? Object.entries(m!.csosn_para_cst).map(([a, b]) => `${a}→${b}`).join(', ') : 'nenhuma'}
          />
        </SimpleGrid>
      </Card>

      <Card withBorder>
        <Group justify="space-between" align="flex-end">
          <div>
            <Text fw={600}>1. Verificar os dados</Text>
            <Text size="xs" c="dimmed">
              Lê todos os registros, aplica as regras e lista as inconsistências por coluna.
            </Text>
          </div>
          <Button
            variant="light"
            leftSection={<IconSearch size={18} />}
            disabled={rodando}
            loading={start.isPending && start.variables?.modo === 'analisar'}
            onClick={() => start.mutate({ modo: 'analisar' })}
          >
            Verificar dados
          </Button>
        </Group>
      </Card>

      {rodando && p && (
        <Card withBorder>
          <Group justify="space-between" mb="xs">
            <Text fw={500}>
              {p.etapa}… {p.total ? `${formatNumber(p.processados)} de ${formatNumber(p.total)}` : ''}
            </Text>
            <Button
              size="xs"
              variant="subtle"
              color="red"
              leftSection={<IconPlayerStop size={14} />}
              loading={cancel.isPending}
              onClick={() => cancel.mutate()}
            >
              Cancelar
            </Button>
          </Group>
          <Progress value={p.progresso * 100} animated size="lg" />
        </Card>
      )}

      {p?.estado === 'erro' && <Alert color="red" title="O processamento falhou">{p.erro}</Alert>}
      {p?.estado === 'cancelado' && <Alert color="gray">Processamento cancelado. Nenhum arquivo foi gerado.</Alert>}
      {start.isError && <Alert color="red">{start.error.message}</Alert>}

      {analise && (
        <Card withBorder>
          <Text fw={600} mb="sm">
            Resultado da verificação
          </Text>
          <SummaryView resumo={analise} />
        </Card>
      )}

      <Card withBorder>
        <Group justify="space-between" align="flex-end">
          <div>
            <Text fw={600}>2. Gerar a planilha</Text>
            <Text size="xs" c="dimmed">
              Grava numa cópia do template, a partir da linha {template.data!.sheet.layout.data_start_row}. O template
              original não é alterado.
            </Text>
            <Checkbox
              mt="sm"
              size="sm"
              label="Não incluir as linhas com erro"
              checked={pular}
              onChange={(e) => setPular(e.currentTarget.checked)}
            />
          </div>
          <Button
            size="md"
            leftSection={<IconFileSpreadsheet size={20} />}
            disabled={rodando}
            loading={start.isPending && start.variables?.modo === 'gerar'}
            onClick={() => start.mutate({ modo: 'gerar', pular })}
          >
            Gerar planilha
          </Button>
        </Group>
        {analise && analise.linhas_com_erro > 0 && !pular && (
          <Alert color="yellow" variant="light" mt="sm">
            {formatNumber(analise.linhas_com_erro)} linha(s) têm erro e serão gravadas assim mesmo. Corrija no mapeamento
            ou marque "Não incluir as linhas com erro".
          </Alert>
        )}
      </Card>
    </Stack>
  );
}

function Info({ label, value }: { label: string; value: string }) {
  return (
    <div>
      <Text size="xs" c="dimmed">
        {label}
      </Text>
      <Text size="sm" fw={500}>
        {value}
      </Text>
    </div>
  );
}
