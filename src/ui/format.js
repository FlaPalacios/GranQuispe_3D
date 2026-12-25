// Formatos de presentación compartidos por las pantallas.
import { QUISPE } from '../engine/dice.js';
import { t } from '../i18n/index.js';

export const formatCall = (value) => (value === QUISPE ? t('call.quispe') : String(value));

export const modeName = (mode) => t(`mode.${mode}`);

export function lossUnit(mode, cost) {
  if (mode === 'lives') return t(cost === 1 ? 'unit.life' : 'unit.lives');
  if (mode === 'penalty') return t(cost === 1 ? 'unit.penalty' : 'unit.penalties');
  return t(cost === 1 ? 'unit.letter' : 'unit.letters');
}

// El castigo del modo castigo: el que se escribió al configurar o, si no, "Castigo"
export const penaltyWord = (text) => text || t('mode.penalty');

export const playerName = (game, id) => game.players.find((p) => p.id === id)?.name ?? '';
