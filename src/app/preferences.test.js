import { describe, expect, it } from 'vitest';
import { getPreference, migrate } from './preferences.js';

describe('preferencias', () => {
  it('de fábrica: volúmenes al 70 % y teclado simple', () => {
    expect(getPreference('sfxVolume')).toBe(0.7);
    expect(getPreference('musicVolume')).toBe(0.7);
    expect(getPreference('simpleKeypad')).toBe(true);
  });

  it('lo guardado por versiones viejas pierde solo los valores que cambiaron de fábrica', () => {
    const old = { sfxVolume: 1, musicVolume: 1, simpleKeypad: false, calm: true };
    expect(migrate(old)).toEqual({ calm: true, version: 2 });
  });

  it('lo que el jugador elige después se respeta', () => {
    const chosen = { version: 2, musicVolume: 1, simpleKeypad: false };
    expect(migrate(chosen)).toBe(chosen);
  });
});
