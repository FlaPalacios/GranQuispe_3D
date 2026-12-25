import { describe, expect, it } from 'vitest';
import { applyAction, createGame } from '../engine/rules.js';
import { roundReaction, roundSounds, roundVoice } from './reaction.js';

// rng que devuelve los valores en orden; para un dado d se usa (d - 1) / 6
const dieValue = (d) => (d - 1) / 6;
const rngFrom = (...values) => () => values.shift() ?? 0;

const PLAYERS = [
  { id: 'ana', name: 'Ana' },
  { id: 'beto', name: 'Beto' },
  { id: 'cata', name: 'Cata' },
];

// Abre siempre 'ana'
function newGame(config = {}, players = PLAYERS) {
  return createGame({ config: { mode: 'classic', ...config }, players }, { rng: rngFrom(0) });
}

const roll = (state, playerId, dice) =>
  applyAction(state, { type: 'ROLL', playerId }, { rng: rngFrom(dieValue(dice[0]), dieValue(dice[1])) });
const act = (state, type, playerId, value) => applyAction(state, { type, playerId, value });

describe('roundReaction', () => {
  it('no hay reacción mientras la ronda sigue en juego', () => {
    expect(roundReaction(null)).toBe(null);
    const game = newGame();
    expect(roundReaction(game)).toBe(null);
    expect(roundReaction(act(roll(game, 'ana', [4, 2]), 'CALL', 'ana', 42))).toBe(null);
  });

  it('mientras sube el cubilete se queda quien desconfió, sin reacción todavía', () => {
    const called = act(roll(newGame(), 'ana', [3, 1]), 'CALL', 'ana', 65);
    const over = act(called, 'DOUBT', 'beto');
    expect(roundReaction(over, { revealing: true })).toEqual({
      playerId: 'beto',
      pose: 'neutral',
    });
    // Y al terminar, la reacción de siempre
    expect(roundReaction(over).pose).toBe('caught');
  });

  it('al pillar a un mentiroso se queda él, avergonzado', () => {
    const called = act(roll(newGame(), 'ana', [3, 1]), 'CALL', 'ana', 65);
    expect(roundReaction(act(called, 'DOUBT', 'beto'))).toEqual({
      playerId: 'ana',
      pose: 'caught',
    });
  });

  it('si quien desconfió se equivocó, se queda quien cantó, riéndose', () => {
    // Cantó justo lo que tenía, así que quien desconfió se equivocó
    const called = act(roll(newGame(), 'ana', [6, 5]), 'CALL', 'ana', 65);
    expect(roundReaction(act(called, 'DOUBT', 'beto'))).toEqual({
      playerId: 'ana',
      pose: 'gloating',
    });
  });

  it('creer un Quispe deja al que creyó con cara de derrota', () => {
    const called = act(roll(newGame(), 'ana', [3, 1]), 'CALL', 'ana', 21);
    const over = act(called, 'BELIEVE', 'beto');
    expect(roundReaction(over)).toEqual({ playerId: 'beto', pose: 'caught' });
  });

  it('en una Cholada se queda el perdedor', () => {
    const called = act(roll(newGame(), 'ana', [4, 2]), 'CALL', 'ana', 62);
    const cholada = act(roll(act(called, 'BELIEVE', 'beto'), 'beto', [4, 2]), 'CALL', 'beto', 54);
    expect(roundReaction(cholada)).toEqual({ playerId: 'beto', pose: 'caught' });
  });

  it('quedar eliminado manda sobre el resultado de la ronda', () => {
    const start = newGame({ mode: 'lives', lives: 1 });
    const called = act(roll(start, 'ana', [3, 1]), 'CALL', 'ana', 65);
    const out = act(called, 'DOUBT', 'beto');
    expect(roundReaction(out)).toEqual({ playerId: 'ana', pose: 'caught' });
  });

  it('ganar la partida manda sobre todo: se queda el ganador, riéndose', () => {
    const start = newGame({ mode: 'lives', lives: 1 }, PLAYERS.slice(0, 2));
    const called = act(roll(start, 'ana', [3, 1]), 'CALL', 'ana', 65);
    const over = act(called, 'DOUBT', 'beto');
    expect(over.winnerId).toBe('beto');
    expect(roundReaction(over)).toEqual({ playerId: 'beto', pose: 'gloating' });
  });
});

describe('roundVoice', () => {
  const called = (dice, call) => act(roll(newGame(), 'ana', dice), 'CALL', 'ana', call);

  it('pillar al mentiroso lo dice quien desconfió; equivocarse al desconfiar, el que perdió', () => {
    expect(roundVoice(called([4, 3], 43))).toBe(null);
    expect(roundVoice(act(called([3, 1], 65), 'DOUBT', 'beto'))).toEqual({ playerId: 'beto', key: 'pille' });
    expect(roundVoice(act(called([6, 5], 65), 'DOUBT', 'beto'))).toEqual({ playerId: 'beto', key: 'pierdo' });
  });

  it('creer un Quispe es perder; la Cholada tiene su frase', () => {
    expect(roundVoice(act(called([3, 1], 21), 'BELIEVE', 'beto'))).toEqual({ playerId: 'beto', key: 'pierdo' });
    const s = act(roll(act(called([4, 2], 62), 'BELIEVE', 'beto'), 'beto', [4, 2]), 'CALL', 'beto', 31);
    expect(roundVoice(s)).toEqual({ playerId: 'beto', key: 'cholada' });
  });

  it('quedar fuera y ganar la partida no llevan voz', () => {
    const out = act(act(roll(newGame({ mode: 'lives', lives: 1 }), 'ana', [3, 1]), 'CALL', 'ana', 65), 'DOUBT', 'beto');
    expect(roundVoice(out)).toBe(null);
    const duel = newGame({ mode: 'lives', lives: 1 }, PLAYERS.slice(0, 2));
    const won = act(act(roll(duel, 'ana', [3, 1]), 'CALL', 'ana', 65), 'DOUBT', 'beto');
    expect(roundVoice(won)).toBe(null);
  });
});

describe('roundSounds', () => {
  const called = (dice, call, config) => act(roll(newGame(config), 'ana', dice), 'CALL', 'ana', call);

  it('el título suena según cómo terminó la ronda; el golpe, al perder', () => {
    expect(roundSounds(called([4, 3], 43))).toBe(null);
    expect(roundSounds(act(called([3, 1], 65), 'DOUBT', 'beto'))).toEqual({ headline: 'caught', hit: 'lossHit', eliminated: false });
    expect(roundSounds(act(called([6, 5], 65), 'DOUBT', 'beto'))).toEqual({ headline: 'wrongDoubt', hit: 'lossHit', eliminated: false });
    expect(roundSounds(act(called([3, 1], 21), 'BELIEVE', 'beto'))).toEqual({ headline: null, hit: 'lossHit', eliminated: false });
    const s = act(roll(act(called([4, 2], 62), 'BELIEVE', 'beto'), 'beto', [4, 2]), 'CALL', 'beto', 31);
    expect(roundSounds(s).headline).toBe('cholada');
  });

  it('en el modo castigo suena el castigo y nadie dice su frase; quedar fuera suena tras el golpe', () => {
    const penalty = act(called([3, 1], 65, { mode: 'penalty', penaltyText: 'Un trago' }), 'DOUBT', 'beto');
    expect(roundSounds(penalty)).toEqual({ headline: 'caught', hit: 'penalty', eliminated: false });
    expect(roundVoice(penalty)).toBe(null);
    const out = act(called([3, 1], 65, { mode: 'lives', lives: 1 }), 'DOUBT', 'beto');
    expect(roundSounds(out)).toMatchObject({ hit: 'lossHit', eliminated: true });
  });
});
