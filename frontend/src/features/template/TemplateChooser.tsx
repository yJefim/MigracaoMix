import { Alert, Badge, Button, Card, Collapse, FileInput, Group, Loader, SimpleGrid, Stack, Text } from '@mantine/core';
import {
  IconCash,
  IconChevronDown,
  IconFileSpreadsheet,
  IconPackage,
  IconReceipt,
  IconUpload,
  IconUsers,
  type Icon,
} from '@tabler/icons-react';
import { useState } from 'react';
import { useLibrary, useLibraryTemplate, useUploadTemplate } from './hooks';

const ICONS: Record<string, Icon> = {
  mercadorias: IconPackage,
  clientes: IconUsers,
  contas_a_pagar: IconReceipt,
  contas_a_receber: IconCash,
};

/** Escolha do template: os da biblioteca do agente e, como alternativa, envio de arquivo. */
export function TemplateChooser({ sessionId }: { sessionId: string | undefined }) {
  const library = useLibrary();
  const use = useLibraryTemplate(sessionId);
  const [showUpload, setShowUpload] = useState(false);

  return (
    <Stack>
      <Text fw={600}>Escolha o template</Text>
      {library.isLoading && <Loader size="sm" />}
      {library.isError && <Alert color="red">{library.error.message}</Alert>}
      {use.isError && <Alert color="red">{use.error.message}</Alert>}

      <SimpleGrid cols={{ base: 1, sm: 2, lg: 4 }}>
        {library.data?.map((t) => {
          const Icon = ICONS[t.id] ?? IconFileSpreadsheet;
          const loading = use.isPending && use.variables === t.id;
          return (
            <Card key={t.id} withBorder padding="lg">
              <Stack gap="sm" h="100%" justify="space-between">
                <div>
                  <Group gap="xs" mb={6}>
                    <Icon size={24} stroke={1.5} color="var(--mantine-color-indigo-6)" />
                    <Text fw={600}>{t.nome}</Text>
                  </Group>
                  <Text size="sm" c="dimmed">
                    {t.descricao}
                  </Text>
                </div>
                <div>
                  <Group gap={6} mb="sm">
                    {t.perfil ? (
                      <Badge color="teal" variant="light">
                        {t.variaveis} variáveis com regras
                      </Badge>
                    ) : (
                      <Badge color="gray" variant="light">
                        variáveis pelos cabeçalhos
                      </Badge>
                    )}
                    {!t.disponivel && (
                      <Badge color="red" variant="light">
                        arquivo alterado
                      </Badge>
                    )}
                  </Group>
                  <Button
                    fullWidth
                    variant={t.perfil ? 'filled' : 'light'}
                    disabled={!t.disponivel || (use.isPending && !loading)}
                    loading={loading}
                    onClick={() => use.mutate(t.id)}
                  >
                    Usar este template
                  </Button>
                </div>
              </Stack>
            </Card>
          );
        })}
      </SimpleGrid>

      <div>
        <Button
          variant="subtle"
          size="xs"
          rightSection={<IconChevronDown size={14} style={{ transform: showUpload ? 'rotate(180deg)' : undefined }} />}
          onClick={() => setShowUpload((v) => !v)}
        >
          Usar outro arquivo (.xlsx)
        </Button>
        <Collapse expanded={showUpload}>
          <UploadOther sessionId={sessionId} />
        </Collapse>
      </div>
    </Stack>
  );
}

function UploadOther({ sessionId }: { sessionId: string | undefined }) {
  const [file, setFile] = useState<File | null>(null);
  const upload = useUploadTemplate(sessionId);
  return (
    <Card withBorder maw={720} mt="xs">
      <Stack>
        <FileInput
          label="Planilha modelo (.xlsx)"
          placeholder="Clique para escolher o arquivo"
          accept=".xlsx,application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"
          leftSection={<IconFileSpreadsheet size={18} />}
          value={file}
          onChange={setFile}
          clearable
        />
        {upload.isError && <Alert color="red">{upload.error.message}</Alert>}
        <Group justify="flex-end">
          <Button
            leftSection={<IconUpload size={18} />}
            disabled={!file}
            loading={upload.isPending}
            onClick={() => file && upload.mutate(file)}
          >
            Carregar arquivo
          </Button>
        </Group>
      </Stack>
    </Card>
  );
}
