// Modos de juego: Clásico QUISPE, Por vidas, Castigo personalizado.
// Cada modo define cómo arranca el marcador de un jugador, cómo le afecta perder y cuándo queda eliminado.

export const LETTERS = 'QUISPE';

export const DEFAULT_LIVES = 3;
export const MIN_LIVES = 1;
export const MAX_LIVES = 10;

const letterMode = {
  initPlayer: () => ({ letters: 0 }),
  applyLoss: (player, cost) => ({ ...player, letters: Math.min(player.letters + cost, LETTERS.length) }),
  isOut: (player) => player.letters >= LETTERS.length,
};

const livesMode = {
  initPlayer: (config) => ({ lives: config.lives }),
  applyLoss: (player, cost) => ({ ...player, lives: Math.max(player.lives - cost, 0) }),
  isOut: (player) => player.lives <= 0,
};

// Castigo: no termina nunca (pedido de Flavio, 2026-11-30). Cada ronda perdida muestra
// config.penaltyText y suma lo que costó a la cuenta de castigos; nadie queda fuera.
const penaltyMode = {
  initPlayer: () => ({ penalties: 0 }),
  applyLoss: (player, cost) => ({ ...player, penalties: (player.penalties ?? 0) + cost }),
  isOut: () => false,
};

export const MODES = Object.freeze({
  classic: letterMode,
  lives: livesMode,
  penalty: penaltyMode,
});

// Lo que lleva cada jugador en su marcador según el modo: vidas, letras o castigos
export const scoreOf = (mode, player) => (mode === 'lives' ? player.lives : mode === 'penalty' ? (player.penalties ?? 0) : player.letters);

export function getMode(id) {
  const mode = MODES[id];
  if (!mode) throw new RangeError(`Modo desconocido: ${id}`);
  return mode;
}
