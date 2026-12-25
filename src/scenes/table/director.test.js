import { describe, expect, it } from 'vitest';
import { applyAction, createGame } from '../../engine/rules.js';
import { resolveVariants } from '../../engine/variants.js';
import { fallView, pointOfView, seating, stageDirections } from './director.js';

const players = (n, bots = []) =>
  Array.from({ length: n }, (_, i) => ({ id: `p${i}`, name: `J${i}`, isBot: bots.includes(i), personality: bots.includes(i) ? 'honest' : null }));
const newGame = (n = 3, bots = [], config = {}) =>
  createGame({ config: { mode: 'lives', lives: 1, variants: resolveVariants(), ...config }, players: players(n, bots) }, { rng: () => 0 });
const snap = (game, extra = {}) => ({ game, viewerId: null, revealing: false, playersBefore: null, online: false, ...extra });
const act = (game, type, extra = {}) => applyAction(game, { type, playerId: game.currentPlayerId, ...extra }, { rng: () => 0 });

describe('asientos', () => {
  it('nadie se sienta encima de otro ni al lado de la cámara, de 2 a 8 jugadores', () => {
    for (let n = 2; n <= 8; n++) {
      for (let pov = 0; pov < n; pov++) {
        const seats = seating(n, pov).map((s) => [s.radius * Math.sin(s.angle), s.radius * Math.cos(s.angle)]);
        for (let a = 0; a < n; a++)
          for (let b = a + 1; b < n; b++) {
            const d = Math.hypot(seats[a][0] - seats[b][0], seats[a][1] - seats[b][1]);
            expect(d).toBeGreaterThan(0.66);
          }
      }
    }
  });

  it('con dos, el rival queda justo enfrente', () => {
    const [me, rival] = seating(2, 0);
    expect(Math.cos(rival.angle - me.angle)).toBeCloseTo(-1);
  });
});

describe('cámara de la caída', () => {
  it('nunca se pone encima de otro jugador, de 2 a 8', () => {
    for (let n = 2; n <= 8; n++) {
      const seats = seating(n, 0);
      for (const seat of seats) {
        const others = seats.filter((s) => s !== seat);
        const eye = fallView(seat, others);
        for (const o of others) {
          expect(Math.hypot(eye.x - Math.sin(o.angle) * o.radius, eye.z - Math.cos(o.angle) * o.radius)).toBeGreaterThan(0.6);
        }
      }
    }
  });
});

describe('punto de vista', () => {
  it('una sola persona contra bots mira siempre desde su sitio', () => {
    expect(pointOfView(snap(newGame(3, [0, 2])))).toBe('p1');
  });
  it('en línea, el dueño del celular', () => {
    expect(pointOfView(snap(newGame(3), { online: true, viewerId: 'p2' }))).toBe('p2');
  });
  it('en un celular que se pasan varios, quien lo tuvo por última vez', () => {
    expect(pointOfView(snap(newGame(3)), 'p2')).toBe('p2');
    expect(pointOfView(snap(newGame(3), { viewerId: 'p1' }), 'p2')).toBe('p1');
  });
});

describe('qué hace cada uno', () => {
  it('sigue el turno: piensa, mira sus dados y el cubilete pasa al siguiente', () => {
    let game = newGame();
    const first = game.currentPlayerId;
    expect(stageDirections(snap(game)).roles[first]).toBe('think');
    game = act(game, 'ROLL');
    expect(stageDirections(snap(game)).roles[first]).toBe('peek');
    game = act(game, 'CALL', { value: 42 });
    expect(stageDirections(snap(game))).toMatchObject({ cupAt: game.currentPlayerId, open: false });
    expect(stageDirections(snap(game)).roles[first]).toBe('idle');
  });

  it('mientras se destapa no se adelanta quién perdió', () => {
    const before = act(act(newGame(), 'ROLL'), 'CALL', { value: 42 });
    const doubter = before.currentPlayerId;
    const over = act(before, 'DOUBT');
    const { loserId } = over.round.result;
    const hidden = stageDirections(snap(over, { revealing: true, playersBefore: before.players }));
    expect(hidden.open).toBe(false);
    expect(Object.values(hidden.roles).sort()).toEqual(['doubt', 'idle', 'idle']);
    const shown = stageDirections(snap(over));
    expect(shown).toMatchObject({ open: true, cupAt: doubter });
    expect(Object.values(shown.roles).sort()).toEqual(['gloat', 'idle', loserId === null ? '' : 'out'].sort());
  });
});
