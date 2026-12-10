import {
  Alert,
  Badge,
  Button,
  Card,
  Code,
  FileInput,
  Group,
  List,
  Loader,
  NumberInput,
  Popover,
  Select,
  SimpleGrid,
  Stack,
  Text,
  Title,
  Tooltip,
} from '@mantine/core';
import {
  IconAlertTriangle,
  IconCircleCheck,
  IconFileSpreadsheet,
  IconInfoCircle,
  IconLock,
  IconPlus,
  IconReplace,
  IconUpload,
} from '@tabler/icons-react';
import { useState } from 'react';
import { useCurrentSession, useNewSession } from '../features/session/hooks';
import { useChooseSheet, useRemoveTemplate, useTemplate, useUploadTemplate } from '../features/template/hooks';
import { VariablesTable } from '../features/template/VariablesTable';
import type { TemplateLayout, TemplateState } from '../types/api';
import { formatBytes, formatDateTime } from '../utils/format';

export function TemplatePage() {
  const session = useCurrentSession();
  const newSession = useNewSession();
  const sid = session.data?.id;
  const template = useTemplate(sid);

  if (session.isLoading || template.isLoading) return <Loader />;

  if (!session.data) {
    return (
      <Stack maw={720}>
        <Title order={2}>Template</Title>
        <Alert color="blue" title="Nenhuma importação em andamento">
          Inicie uma nova importação para carregar o template.
        </Alert>
        <Group>
          <Button leftSection={<IconPlus size={18} />} loading={newSession.isPending} onClick={() => newSession.mutate()}>
            Nova importação
          </Button>
        </Group>
      </Stack>
    );
  }

  return (
    <Stack maw={1280}>
      <div>
        <Title order={2}>Template</Title>
        <Text c="dimmed">Planilha Excel modelo. O arquivo original nunca é alterado: o sistema trabalha com cópias.</Text>
      </div>
      {template.data ? <Loaded state={template.data} sessionId={sid} /> : <Upload sessionId={sid} />}
    </Stack>
  );
}

function Upload({ sessionId }: { sessionId: string | undefined }) {
  const [file, setFile] = useState<File | null>(null);
  const upload = useUploadTemplate(sessionId);
  return (
    <Card withBorder maw={720}>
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
            Carregar template
          </Button>
        </Group>
      </Stack>
    </Card>
  );
}

function Loaded({ state, sessionId }: { state: TemplateState; sessionId: string | undefined }) {
  const choose = useChooseSheet(sessionId);
  const remove = useRemoveTemplate(sessionId);
  const { sheet } = state;

  return (
    <>
      <Card withBorder>
        <Group justify="space-between" align="flex-start">
          <div>
            <Group gap="xs">
              <IconFileSpreadsheet size={22} color="var(--mantine-color-teal-7)" />
              <Text fw={600}>{state.file.file_name}</Text>
              {state.original_intact ? (
                <Tooltip label="O original fica guardado somente leitura e é conferido pela assinatura SHA-256" withArrow>
                  <Badge color="teal" variant="light" leftSection={<IconLock size={12} />}>
                    original preservado
                  </Badge>
                </Tooltip>
              ) : (
                <Badge color="red">original alterado</Badge>
              )}
            </Group>
            <Text size="xs" c="dimmed" mt={4}>
              {formatBytes(state.file.size)} · carregado em {formatDateTime(state.file.uploaded_at)} · SHA-256{' '}
              <Code>{state.file.sha256.slice(0, 16)}…</Code>
            </Text>
          </div>
          <Group gap="xs">
            {state.sheets.length > 1 && (
              <Select
                size="xs"
                aria-label="Aba"
                data={state.sheets.map((s) => ({ value: s.name, label: `${s.name} (${s.columns} colunas)` }))}
                value={sheet.name}
                onChange={(v) => v && choose.mutate({ sheet: v })}
                allowDeselect={false}
              />
            )}
            <Button
              size="xs"
              variant="default"
              leftSection={<IconReplace size={16} />}
              loading={remove.isPending}
              onClick={() => remove.mutate()}
            >
              Trocar template
            </Button>
          </Group>
        </Group>
      </Card>

      {state.profile ? (
        <Alert
          color={state.profile.exato ? 'teal' : 'yellow'}
          icon={<IconCircleCheck size={18} />}
          title={`Template reconhecido: ${state.profile.nome} — ${state.variables.length} variáveis`}
        >
          {state.profile.exato ? (
            <Text size="sm">As colunas batem exatamente com o perfil cadastrado. Variáveis e regras já definidas.</Text>
          ) : (
            <>
              <Text size="sm">O template tem diferenças em relação ao perfil cadastrado:</Text>
              <List size="sm">
                {state.profile.diferencas.map((d) => (
                  <List.Item key={d}>{d}</List.Item>
                ))}
              </List>
            </>
          )}
          {state.profile_notes.length > 0 && (
            <List size="sm" mt="xs" icon={<IconInfoCircle size={14} />} spacing={2}>
              {state.profile_notes.map((n) => (
                <List.Item key={n}>{n}</List.Item>
              ))}
            </List>
          )}
        </Alert>
      ) : (
        <Alert color="blue" icon={<IconInfoCircle size={18} />} title="Template sem perfil cadastrado">
          As variáveis foram criadas a partir dos cabeçalhos da aba, todas como texto. Regras específicas podem ser
          cadastradas depois.
        </Alert>
      )}

      {state.unsupported_features.length > 0 && (
        <Alert color="orange" icon={<IconAlertTriangle size={18} />} title="Recursos que podem não ser preservados">
          Esta planilha tem: {state.unsupported_features.join(', ')}. A planilha gerada pode não trazer esses itens.
        </Alert>
      )}
      {state.warnings.map((w) => (
        <Alert key={w} color="yellow" icon={<IconAlertTriangle size={18} />}>
          {w}
        </Alert>
      ))}
      {choose.isError && <Alert color="red">{choose.error.message}</Alert>}

      <LayoutCard layout={sheet.layout} sheetName={sheet.name} onChange={(b) => choose.mutate({ sheet: sheet.name, ...b })} loading={choose.isPending} />

      <Card withBorder>
        <Text fw={600} mb="xs">
          Variáveis da aba "{sheet.name}"
        </Text>
        <VariablesTable variables={state.variables} />
      </Card>
    </>
  );
}

function LayoutCard({
  layout,
  sheetName,
  onChange,
  loading,
}: {
  layout: TemplateLayout;
  sheetName: string;
  onChange: (b: { header_row?: number; data_start_row?: number }) => void;
  loading: boolean;
}) {
  const [header, setHeader] = useState<number | string>(layout.header_row);
  const [start, setStart] = useState<number | string>(layout.data_start_row);
  const item = (label: string, value: number | null) => (
    <div>
      <Text size="xs" c="dimmed">
        {label}
      </Text>
      <Text size="sm" fw={500}>
        {value ? `linha ${value}` : '—'}
      </Text>
    </div>
  );

  return (
    <Card withBorder>
      <Group justify="space-between" mb="xs">
        <Group gap="xs">
          <Text fw={600}>Estrutura da aba "{sheetName}"</Text>
          <Badge variant="light" size="sm">
            {layout.pattern === 'padrao_mix' ? 'padrão de importação' : layout.pattern === 'manual' ? 'ajustada manualmente' : 'detecção genérica'}
          </Badge>
        </Group>
        <Popover width={300} position="bottom-end" withArrow shadow="md">
          <Popover.Target>
            <Button size="xs" variant="subtle">
              Ajustar linhas
            </Button>
          </Popover.Target>
          <Popover.Dropdown>
            <Stack gap="xs">
              <NumberInput label="Linha de cabeçalho" min={1} value={header} onChange={setHeader} />
              <NumberInput label="Primeira linha de dados" min={2} value={start} onChange={setStart} />
              <Group justify="space-between">
                <Button size="xs" variant="subtle" onClick={() => onChange({})} loading={loading}>
                  Voltar ao automático
                </Button>
                <Button size="xs" loading={loading} onClick={() => onChange({ header_row: Number(header), data_start_row: Number(start) })}>
                  Aplicar
                </Button>
              </Group>
            </Stack>
          </Popover.Dropdown>
        </Popover>
      </Group>
      <SimpleGrid cols={{ base: 2, sm: 3, md: 6 }}>
        {item('Cabeçalhos', layout.header_row)}
        {item('Descrições', layout.description_row)}
        {item('Obrigatório (SIM/NÃO)', layout.required_row)}
        {item('Exemplo', layout.example_row)}
        {item('Dados a partir da', layout.data_start_row)}
        <div>
          <Text size="xs" c="dimmed">
            Coluna de rótulos
          </Text>
          <Text size="sm" fw={500}>
            {layout.label_column ? 'A (não recebe dados)' : '—'}
          </Text>
        </div>
      </SimpleGrid>
    </Card>
  );
}
