import { Alert, Button, Group, Progress, Stack, Text } from '@mantine/core';
import { IconShieldCheck } from '@tabler/icons-react';
import type { IntegrityStatus } from '../../types/api';
import { useStartIntegrity } from './hooks';

const LABELS: Record<IntegrityStatus['state'], string> = {
  inativa: 'Não iniciada',
  calculando_inicial: 'Calculando assinatura inicial do arquivo…',
  inicial_pronto: 'Assinatura inicial registrada. Ao desconectar, o arquivo será conferido de novo.',
  calculando_final: 'Conferindo o arquivo após a desconexão…',
  inalterado: 'O arquivo não foi alterado durante a sessão.',
  alterado: 'O arquivo mudou durante a sessão.',
  cancelada: 'Verificação cancelada.',
  erro: 'Erro na verificação.',
};

interface Props {
  database: string;
  integrity: IntegrityStatus | null;
  connected: boolean;
}

/**
 * Verificação opcional: SHA-256 do arquivo antes de conectar e depois de desconectar.
 * Só é confiável quando nenhum outro sistema está usando o banco.
 */
export function IntegrityPanel({ database, integrity, connected }: Props) {
  const start = useStartIntegrity();
  const sameFile = integrity && integrity.database === database;
  const running = integrity?.state === 'calculando_inicial' || integrity?.state === 'calculando_final';

  return (
    <Stack gap="xs">
      <Text size="sm" c="dimmed">
        Opcional. Calcula uma assinatura (SHA-256) do arquivo antes de conectar e confere de novo ao desconectar. Use
        apenas quando nenhum outro sistema (como o ERP) estiver usando o banco: se ele gravar no arquivo, a
        assinatura muda por causa dele. Em arquivos grandes leva alguns minutos.
      </Text>

      {integrity && sameFile && (
        <>
          {running && <Progress value={integrity.progress * 100} animated />}
          <Alert
            color={integrity.state === 'alterado' || integrity.state === 'erro' ? 'red' : integrity.state === 'inalterado' ? 'teal' : 'blue'}
            variant="light"
          >
            {integrity.error ?? LABELS[integrity.state]}
            {running && ` (${Math.round(integrity.progress * 100)}%)`}
          </Alert>
        </>
      )}

      {start.isError && <Alert color="red">{start.error.message}</Alert>}

      <Group>
        <Button
          variant="light"
          leftSection={<IconShieldCheck size={18} />}
          disabled={!database || connected || running}
          loading={start.isPending}
          onClick={() => start.mutate(database)}
        >
          Registrar assinatura inicial
        </Button>
      </Group>
    </Stack>
  );
}
