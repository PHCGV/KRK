import { describe, expect, it } from 'vitest';
import { activeJob, duration, stateLabel } from './domain';

describe('catálogo em português', () => {
  it('distingue publicação pronta de importação duplicada concluída', () => {
    expect(stateLabel('ready')).toBe('Pronta');
    expect(stateLabel('completed')).toBe('Importada');
    expect(activeJob({ state: 'completed' })).toBe(false);
    expect(activeJob({ state: 'awaiting-confirmation' })).toBe(true);
  });
  it('formata duração e preserva duração desconhecida', () => {
    expect(duration(179.77)).toBe('2:59');
    expect(duration(undefined)).toBe('—');
  });
});
