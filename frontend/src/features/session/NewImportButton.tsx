import { Alert, Badge, Button, Card, Group, Modal, SimpleGrid, Stack, Text, UnstyledButton, type ButtonProps } from '@mantine/core';
import { IconDatabase, IconPlus } from '@tabler/icons-react';
import { useState } from 'react';
import { useNavigate } from 'react-router-dom';
import { useNewSession, useSistemas } from './hooks';
import classes from './NewImportButton.module.css';

/** "Nova importação": primeiro escolhe de qual sistema os dados virão. */
export function NewImportButton({ label = 'Nova importação', ...props }: ButtonProps & { label?: string }) {
  const [open, setOpen] = useState(false);
  const sistemas = useSistemas();
  const create = useNewSession();
  const navigate = useNavigate();

  const escolher = (id: string) =>
    create.mutate(id, {
      onSuccess: () => {
        setOpen(false);
        navigate('/conexao');
      },
    });

  return (
    <>
      <Button leftSection={<IconPlus size={18} />} onClick={() => setOpen(true)} {...props}>
        {label}
      </Button>
      <Modal opened={open} onClose={() => setOpen(false)} title="De qual sistema você vai migrar?" size="lg" centered>
        <Stack>
          <SimpleGrid cols={{ base: 1, sm: 2 }}>
            {(sistemas.data ?? []).map((s) => (
              <UnstyledButton
                key={s.id}
                className={classes.card}
                data-disabled={!s.disponivel || undefined}
                disabled={!s.disponivel || create.isPending}
                onClick={() => escolher(s.id)}
                aria-label={`Migrar do ${s.nome}`}
              >
                <Card withBorder padding="md" h="100%">
                  <Group justify="space-between" mb={4}>
                    <Group gap="xs">
                      <IconDatabase size={20} stroke={1.5} />
                      <Text fw={600}>{s.nome}</Text>
                    </Group>
                    {!s.disponivel && (
                      <Badge color="gray" variant="light">
                        em breve
                      </Badge>
                    )}
                    {s.disponivel && s.templates_com_mapeamento.length > 0 && (
                      <Badge color="teal" variant="light">
                        mapeamento pronto
                      </Badge>
                    )}
                  </Group>
                  <Text size="sm" c="dimmed">
                    {s.descricao}
                  </Text>
                </Card>
              </UnstyledButton>
            ))}
          </SimpleGrid>
          {create.isError && <Alert color="red">{create.error.message}</Alert>}
          <Text size="xs" c="dimmed">
            Iniciar uma nova importação encerra a atual e apaga seus arquivos temporários.
          </Text>
        </Stack>
      </Modal>
    </>
  );
}
