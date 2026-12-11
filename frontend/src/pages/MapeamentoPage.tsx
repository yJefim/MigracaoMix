import { ActionIcon, Alert, Button, Card, Group, List, Loader, Menu, Modal, Select, Stack, Switch, Text, TextInput, Title } from '@mantine/core';
import { IconAlertTriangle, IconArrowRight, IconCheck, IconDeviceFloppy, IconFolderOpen, IconRefresh, IconTrash, IconX } from '@tabler/icons-react';
import { useEffect, useMemo, useRef, useState } from 'react';
import { useNavigate } from 'react-router-dom';
import { useConnectionStatus } from '../features/connection/hooks';
import { CheckCard } from '../features/mapping/CheckCard';
import { FieldsCard } from '../features/mapping/FieldsCard';
import { FiltersCard } from '../features/mapping/FiltersCard';
import {
  useApplyPreset,
  useDeleteSaved,
  useLoadSaved,
  useMappingState,
  useSavedMappings,
  useSaveMapping,
  useSaveNamed,
  useSuggestions,
  useTablesDetail,
} from '../features/mapping/hooks';
import { JoinsCard } from '../features/mapping/JoinsCard';
import { EMPTY_MAPPING, includedTables, setMainTable } from '../features/mapping/mappingUtils';
import { OptionsCard } from '../features/mapping/OptionsCard';
import { useRelations } from '../features/schema/hooks';
import { useCurrentSession } from '../features/session/hooks';
import { useTemplate } from '../features/template/hooks';
import type { ColumnInfo, Mapping } from '../types/api';
import { formatDateTime } from '../utils/format';

export function MapeamentoPage() {
  const navigate = useNavigate();
  const session = useCurrentSession();
  const conn = useConnectionStatus();
  const database = conn.data?.connection?.database;
  const template = useTemplate(session.data?.id);
  const state = useMappingState();
  const save = useSaveMapping();
  const suggest = useSuggestions();
  const relations = useRelations(database);
  const applyPreset = useApplyPreset();
  const [todasTabelas, setTodasTabelas] = useState(false);
  const presetTried = useRef(false);

  // Rascunho local: a tela responde na hora e o agente recebe as mudanças logo em seguida.
  const [draft, setDraft] = useState<Mapping>(EMPTY_MAPPING);
  const [suggested, setSuggested] = useState<Set<string>>(new Set());
  const loaded = useRef(false);
  const timer = useRef<ReturnType<typeof setTimeout>>(undefined);

  useEffect(() => {
    if (state.data && !loaded.current) {
      setDraft(state.data.mapeamento);
      loaded.current = true;
    }
  }, [state.data]);

  // Sistema com mapeamento pronto (ex.: SysPDV × Mercadorias): aplica sozinho na primeira vez.
  const aplicarPadrao = () =>
    applyPreset.mutate(undefined, {
      onSuccess: (d) => {
        setDraft(d.mapeamento);
        setSuggested(new Set());
      },
    });
  useEffect(() => {
    const d = state.data;
    if (!d || !d.pronto || presetTried.current) return;
    if (d.preset && !d.preset.aplicado && !d.mapeamento.tabela_principal) {
      presetTried.current = true;
      aplicarPadrao();
    }
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [state.data]);

  const change = (m: Mapping, touched?: string) => {
    setDraft(m);
    if (touched) setSuggested((s) => (s.has(touched) ? new Set([...s].filter((x) => x !== touched)) : s));
    clearTimeout(timer.current);
    timer.current = setTimeout(() => save.mutate(m), 350);
  };

  const tables = includedTables(draft);
  const details = useTablesDetail(database, tables);
  const columns = useMemo(
    () => Object.fromEntries(tables.map((t) => [t, details[t]?.columns])) as Record<string, ColumnInfo[] | undefined>,
    [tables, details],
  );

  if (session.isLoading || conn.isLoading || template.isLoading || state.isLoading) return <Loader />;

  const faltando = [];
  if (!conn.data?.connection) faltando.push({ label: 'Conectar o banco', path: '/conexao' });
  if (!template.data) faltando.push({ label: 'Escolher o template', path: '/template' });
  if (faltando.length) {
    return (
      <Stack maw={720}>
        <Title order={2}>Mapeamento</Title>
        <Alert color="blue" title="Antes de mapear">
          Para associar as variáveis aos campos, é preciso ter um banco conectado e um template escolhido.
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

  const variables = template.data!.variables;
  const preset = state.data?.preset;
  const relatorio = applyPreset.data?.relatorio;
  // Com mapeamento pronto, mostra só as tabelas que o sistema usa (sem varrer o banco todo).
  const todas = relations.data?.relations ?? [];
  const relacoes = preset && !todasTabelas ? todas.filter((r) => preset.tabelas.includes(r.name)) : todas;
  const problems = save.data?.problemas ?? state.data?.problemas ?? [];
  const erros = problems.filter((p) => p.nivel === 'erro');
  const gerais = problems.filter((p) => !p.variavel);

  const applyFieldSuggestions = () =>
    suggest.mutate(undefined, {
      onSuccess: (s) => {
        if (!s.campos.length) return;
        const campos = { ...draft.campos };
        for (const c of s.campos) campos[c.variavel] = { tipo: 'campo', tabela: c.tabela, coluna: c.coluna };
        setSuggested(new Set([...suggested, ...s.campos.map((c) => c.variavel)]));
        change({ ...draft, campos });
      },
    });

  return (
    <Stack maw={1280}>
      <Group justify="space-between" align="flex-end">
        <div>
          <Title order={2}>Mapeamento</Title>
          <Text c="dimmed" size="sm">
            {conn.data!.connection!.file_name} → {template.data!.file.file_name.replace(/\.xlsx$/i, '')} · as alterações são
            guardadas automaticamente nesta importação
          </Text>
        </div>
        <SavedMenu onLoaded={(m) => setDraft(m)} />
      </Group>

      {preset && (
        <Alert
          color={relatorio?.some((r) => r.nivel === 'erro') ? 'yellow' : 'teal'}
          variant="light"
          title={`Mapeamento padrão do ${preset.sistema}`}
          icon={applyPreset.isPending ? <Loader size={16} /> : <IconCheck size={18} />}
        >
          <Stack gap={6}>
            <Text size="sm">
              {applyPreset.isPending
                ? 'Montando o mapeamento com as tabelas do sistema…'
                : `Usa só as tabelas ${preset.tabelas.join(', ')}. Confira e ajuste o que precisar.`}
            </Text>
            {relatorio && (
              <List size="xs" spacing={2}>
                {relatorio.map((r, i) => (
                  <List.Item
                    key={i}
                    icon={
                      r.nivel === 'ok' ? (
                        <IconCheck size={14} color="var(--mantine-color-teal-7)" />
                      ) : r.nivel === 'aviso' ? (
                        <IconAlertTriangle size={14} color="var(--mantine-color-yellow-7)" />
                      ) : (
                        <IconX size={14} color="var(--mantine-color-red-7)" />
                      )
                    }
                  >
                    {r.mensagem}
                  </List.Item>
                ))}
              </List>
            )}
            {applyPreset.isError && <Text c="red" size="sm">{applyPreset.error.message}</Text>}
            <Group gap="md">
              <Button size="xs" variant="white" leftSection={<IconRefresh size={14} />} loading={applyPreset.isPending} onClick={aplicarPadrao}>
                Reaplicar mapeamento padrão
              </Button>
              <Switch
                size="xs"
                label="Mostrar todas as tabelas do banco"
                checked={todasTabelas}
                onChange={(e) => setTodasTabelas(e.currentTarget.checked)}
              />
            </Group>
          </Stack>
        </Alert>
      )}

      {gerais.length > 0 && (
        <Alert color={gerais.some((p) => p.nivel === 'erro') ? 'red' : 'yellow'} variant="light">
          <List size="sm">
            {gerais.map((p, i) => (
              <List.Item key={i}>{p.mensagem}</List.Item>
            ))}
          </List>
        </Alert>
      )}

      <Card withBorder>
        <Text fw={600}>1. Tabela principal</Text>
        <Text size="xs" c="dimmed" mb="xs">
          Cada registro desta tabela vira uma linha da planilha (para Mercadorias, a tabela de produtos).
        </Text>
        <Group align="flex-end">
          <Select
            w={360}
            searchable
            placeholder="Escolha a tabela"
            data={relacoes.map((r) => ({ value: r.name, label: `${r.name}${r.description ? ` — ${r.description}` : ''}` }))}
            value={draft.tabela_principal}
            onChange={(v) => change(setMainTable(draft, v))}
            aria-label="Tabela principal"
          />
        </Group>
      </Card>

      {draft.tabela_principal && (
        <>
          <JoinsCard
            mapping={draft}
            relations={relacoes}
            columns={columns}
            suggestions={suggest.data?.juncoes}
            loadingSuggestions={suggest.isPending}
            onSuggest={() => suggest.mutate()}
            onChange={change}
          />
          <FiltersCard mapping={draft} columns={columns} onChange={change} />
          <FieldsCard
            mapping={draft}
            variables={variables}
            columns={columns}
            problems={problems}
            suggested={suggested}
            loadingSuggestions={suggest.isPending}
            onSuggest={applyFieldSuggestions}
            onChange={change}
          />
          <OptionsCard mapping={draft} variables={variables} onChange={change} />
          <CheckCard hasErrors={erros.length > 0 || save.isPending} />
          <Group justify="flex-end">
            {erros.length > 0 && (
              <Text size="sm" c="red">
                Resolva {erros.length} pendência(s) do mapeamento para continuar.
              </Text>
            )}
            <Button
              size="md"
              rightSection={<IconArrowRight size={18} />}
              disabled={erros.length > 0 || save.isPending}
              onClick={() => navigate('/processamento')}
            >
              Próximo: processamento
            </Button>
          </Group>
        </>
      )}
      {save.isError && <Alert color="red">{save.error.message}</Alert>}
    </Stack>
  );
}

function SavedMenu({ onLoaded }: { onLoaded: (m: Mapping) => void }) {
  const saved = useSavedMappings();
  const saveNamed = useSaveNamed();
  const load = useLoadSaved();
  const del = useDeleteSaved();
  const [open, setOpen] = useState(false);
  const [nome, setNome] = useState('');

  return (
    <Group gap="xs">
      <Menu width={340} position="bottom-end" withArrow>
        <Menu.Target>
          <Button size="xs" variant="default" leftSection={<IconFolderOpen size={16} />}>
            Mapeamentos salvos ({saved.data?.length ?? 0})
          </Button>
        </Menu.Target>
        <Menu.Dropdown>
          {(saved.data ?? []).length === 0 && <Menu.Label>Nenhum mapeamento salvo.</Menu.Label>}
          {(saved.data ?? []).map((s) => (
            <Menu.Item
              key={s.id}
              onClick={() => load.mutate(s.id, { onSuccess: (d) => onLoaded(d.mapeamento) })}
              rightSection={
                <ActionIcon
                  size="sm"
                  variant="subtle"
                  color="red"
                  aria-label={`Excluir ${s.nome}`}
                  onClick={(e) => {
                    e.stopPropagation();
                    del.mutate(s.id);
                  }}
                >
                  <IconTrash size={14} />
                </ActionIcon>
              }
            >
              <Text size="sm">{s.nome}</Text>
              <Text size="xs" c="dimmed">
                {s.template ?? 'template'} · {s.salvo_em ? formatDateTime(s.salvo_em) : ''}
              </Text>
            </Menu.Item>
          ))}
        </Menu.Dropdown>
      </Menu>
      <Button size="xs" leftSection={<IconDeviceFloppy size={16} />} onClick={() => setOpen(true)}>
        Salvar mapeamento
      </Button>
      <Modal opened={open} onClose={() => setOpen(false)} title="Salvar mapeamento para reutilizar">
        <Stack>
          <Text size="sm" c="dimmed">
            Guarda tabelas, relacionamentos, filtros, associações e conversões. Não guarda senha, caminho do banco nem
            dados extraídos.
          </Text>
          <TextInput label="Nome" placeholder="Ex.: SysPDV — Mercadorias" value={nome} onChange={(e) => setNome(e.currentTarget.value)} data-autofocus />
          {saveNamed.isError && <Alert color="red">{saveNamed.error.message}</Alert>}
          <Group justify="flex-end">
            <Button
              disabled={!nome.trim()}
              loading={saveNamed.isPending}
              onClick={() => saveNamed.mutate(nome.trim(), { onSuccess: () => setOpen(false) })}
            >
              Salvar
            </Button>
          </Group>
        </Stack>
      </Modal>
    </Group>
  );
}
