import { describe, expect, it } from 'vitest';
import { formatBytes } from './format';

describe('formatBytes', () => {
  it('formata tamanhos de arquivo', () => {
    expect(formatBytes(512)).toBe('512 B');
    expect(formatBytes(7813406720)).toBe('7,3 GB');
    expect(formatBytes(null)).toBe('—');
  });
});
