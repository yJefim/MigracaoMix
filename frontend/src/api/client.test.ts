import { afterEach, describe, expect, it, vi } from 'vitest';
import { useAppStore } from '../store/app';
import { api, ApiError, normalizePairingCode } from './client';

afterEach(() => {
  vi.unstubAllGlobals();
  useAppStore.getState().clearToken();
});

describe('normalizePairingCode', () => {
  it('remove hífen e espaços e passa para maiúsculas', () => {
    expect(normalizePairingCode(' abcd-ef23 ')).toBe('ABCDEF23');
  });
});

describe('cliente da API', () => {
  it('envia o token de pareamento', async () => {
    useAppStore.getState().setToken('tok123');
    const fetchMock = vi.fn().mockResolvedValue(new Response(JSON.stringify({ session: null }), { status: 200 }));
    vi.stubGlobal('fetch', fetchMock);

    await api.currentSession();
    const headers = fetchMock.mock.calls[0][1].headers as Headers;
    expect(headers.get('Authorization')).toBe('Bearer tok123');
  });

  it('descarta o token quando o agente responde 401', async () => {
    useAppStore.getState().setToken('expirado');
    vi.stubGlobal(
      'fetch',
      vi.fn().mockResolvedValue(new Response(JSON.stringify({ detail: 'Interface não pareada' }), { status: 401 })),
    );

    await expect(api.status()).rejects.toBeInstanceOf(ApiError);
    expect(useAppStore.getState().token).toBeNull();
  });

  it('informa quando o agente está fora do ar', async () => {
    vi.stubGlobal('fetch', vi.fn().mockRejectedValue(new TypeError('Failed to fetch')));
    await expect(api.health()).rejects.toMatchObject({ status: 0 });
  });
});

describe('pareamento pelo endereço', () => {
  it('lê o código após #codigo=', async () => {
    const { readCodeFromHash } = await import('../features/pairing/PairingScreen');
    expect(readCodeFromHash('#codigo=ABCD-EF23')).toBe('ABCD-EF23');
    expect(readCodeFromHash('#outro=1&codigo=XYZ')).toBe('XYZ');
    expect(readCodeFromHash('')).toBeNull();
  });
});
