import { Alert, List, Stack, Text, Title } from '@mantine/core';
import { IconClockHour4 } from '@tabler/icons-react';
import { useAgentStatus } from '../features/session/hooks';
import type { StepKey } from '../types/api';

interface Props {
  step: StepKey;
  title: string;
  description: string;
  /** O que a etapa fará quando estiver disponível. */
  planned: string[];
}

/**
 * Exibida por uma etapa que o agente ainda não oferece. Não mostra dados simulados:
 * informa em qual fase a etapa passa a funcionar.
 */
export function StepUnavailable({ step, title, description, planned }: Props) {
  const status = useAgentStatus();
  const phase = status.data?.capabilities[step]?.phase;

  return (
    <Stack maw={720}>
      <div>
        <Title order={2}>{title}</Title>
        <Text c="dimmed">{description}</Text>
      </div>
      <Alert color="blue" icon={<IconClockHour4 size={18} />} title="Etapa ainda não disponível">
        {phase ? `Esta etapa será implementada na Fase ${phase}.` : 'Esta etapa ainda não está disponível no agente.'}
      </Alert>
      <div>
        <Text fw={500} mb="xs">
          O que esta etapa fará:
        </Text>
        <List spacing={4} size="sm">
          {planned.map((item) => (
            <List.Item key={item}>{item}</List.Item>
          ))}
        </List>
      </div>
    </Stack>
  );
}
