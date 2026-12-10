import { Alert, Button, Center, Paper, Stack, Text, TextInput, Title } from '@mantine/core';
import { IconAlertCircle, IconPlugConnected } from '@tabler/icons-react';
import { useMutation, useQuery } from '@tanstack/react-query';
import { useState, type FormEvent } from 'react';
import { api } from '../../api/client';
import { useAppStore } from '../../store/app';

/** Tela exibida enquanto a interface não está pareada com o agente local. */
export function PairingScreen() {
  const setToken = useAppStore((s) => s.setToken);
  const [code, setCode] = useState('');
  const health = useQuery({ queryKey: ['health'], queryFn: api.health, retry: false, refetchInterval: 5000 });
  const pair = useMutation({ mutationFn: api.pair, onSuccess: (r) => setToken(r.token) });

  const submit = (e: FormEvent) => {
    e.preventDefault();
    if (code.trim()) pair.mutate(code);
  };

  return (
    <Center mih="100vh" bg="gray.0" p="md">
      <Paper withBorder shadow="sm" radius="md" p="xl" w={420}>
        <form onSubmit={submit}>
          <Stack>
            <div>
              <Title order={2}>Migração Mix</Title>
              <Text c="dimmed" size="sm">
                Firebird → Excel
              </Text>
            </div>

            {health.isError ? (
              <Alert color="red" icon={<IconAlertCircle size={18} />} title="Agente local não encontrado">
                Inicie o agente Migração Mix neste computador. Esta tela tenta novamente a cada 5 segundos.
              </Alert>
            ) : (
              <Text size="sm">
                Digite o código de pareamento exibido na janela do agente local
                {health.data ? ` (versão ${health.data.version})` : ''}.
              </Text>
            )}

            <TextInput
              label="Código de pareamento"
              placeholder="XXXX-XXXX"
              value={code}
              onChange={(e) => setCode(e.currentTarget.value)}
              autoComplete="off"
              autoFocus
              styles={{ input: { letterSpacing: 2, textTransform: 'uppercase', fontFamily: 'monospace' } }}
              error={pair.isError ? pair.error.message : undefined}
              disabled={!health.isSuccess}
            />
            <Button
              type="submit"
              leftSection={<IconPlugConnected size={18} />}
              loading={pair.isPending}
              disabled={!health.isSuccess}
            >
              Parear
            </Button>
          </Stack>
        </form>
      </Paper>
    </Center>
  );
}
