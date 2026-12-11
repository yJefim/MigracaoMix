import { AppShell, Badge, Burger, Button, Group, NavLink, Text, Title } from '@mantine/core';
import { useDisclosure } from '@mantine/hooks';
import { IconLogout } from '@tabler/icons-react';
import { NavLink as RouterLink, Outlet, useLocation } from 'react-router-dom';
import { api } from '../api/client';
import { useAgentStatus } from '../features/session/hooks';
import { TOKEN_AUTOMATICO, useAppStore } from '../store/app';
import { STEPS } from './steps';

export function Layout() {
  const [opened, { toggle, close }] = useDisclosure();
  const location = useLocation();
  const status = useAgentStatus();
  const clearToken = useAppStore((s) => s.clearToken);

  const disconnect = async () => {
    try {
      await api.unpair();
    } finally {
      clearToken();
    }
  };

  return (
    <AppShell header={{ height: 56 }} navbar={{ width: 260, breakpoint: 'sm', collapsed: { mobile: !opened } }} padding="lg">
      <AppShell.Header>
        <Group h="100%" px="md" justify="space-between">
          <Group gap="sm">
            <Burger opened={opened} onClick={toggle} hiddenFrom="sm" size="sm" />
            <Title order={4}>Migração Mix</Title>
            <Text size="sm" c="dimmed" visibleFrom="sm">
              Firebird → Excel
            </Text>
          </Group>
          <Group gap="sm">
            <Badge color={status.isSuccess ? 'teal' : 'red'} variant="light">
              {status.isSuccess ? `Agente v${status.data.version}` : 'Agente indisponível'}
            </Badge>
            {!TOKEN_AUTOMATICO && (
            <Button variant="subtle" size="xs" leftSection={<IconLogout size={16} />} onClick={disconnect}>
              Desparear
            </Button>
            )}
          </Group>
        </Group>
      </AppShell.Header>

      <AppShell.Navbar p="sm">
        {STEPS.map((step, index) => (
          <NavLink
            key={step.path}
            component={RouterLink}
            to={step.path}
            label={index === 0 ? step.label : `${index}. ${step.label}`}
            description={step.description}
            leftSection={<step.icon size={20} stroke={1.5} />}
            active={location.pathname === step.path}
            onClick={close}
          />
        ))}
      </AppShell.Navbar>

      <AppShell.Main>
        <Outlet />
      </AppShell.Main>
    </AppShell>
  );
}
