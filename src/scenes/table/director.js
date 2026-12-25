// Lee el estado de la partida y decide qué se ve en la mesa 3D: dónde se sienta cada uno, qué
// está haciendo, quién tiene el cubilete y a qué mira la cámara. Son funciones puras, sin
// Three.js, para poder probarlas; GameScene.js solo ejecuta lo que sale de aquí.
import { momentViewer } from '../../app/moment.js';
import { roundReaction } from '../../app/reaction.js';
import { PHASES, RESULTS } from '../../engine/rules.js';

// Separación entre rivales (en grados) según cuántos se sientan. Quien mira tiene su lado de
// la mesa para él solo y los demás se reparten al frente, para que siempre se vean todos.
const SPACING = { 2: 0, 3: 74, 4: 58, 5: 49, 6: 42, 7: 37, 8: 33 };

/**
 * Asientos alrededor de la mesa, vistos desde quien mira.
 * @returns {{index: number, angle: number, radius: number}[]} en el orden de game.players.
 *   El ángulo 0 es hacia +Z. Cada jugador mira desde un lado distinto del cuarto.
 */
export function seating(count, povIndex) {
  const base = (povIndex * 2 * Math.PI) / count;
  const radius = count > 6 ? 1.24 : 1.17;
  return Array.from({ length: count }, (_, index) => {
    const k = (index - povIndex + count) % count;
    // El turno pasa hacia la izquierda de quien mira
    const phi = k === 0 ? 0 : 180 + (k - count / 2) * (SPACING[count] ?? 33);
    return { index, angle: base - (phi * Math.PI) / 180, radius };
  });
}

/**
 * Desde los ojos de quién se mira. En un celular que se pasan varios, los de quien confirmó
 * el pase por última vez (`previous`), que es quien lo tiene en la mano.
 */
export function pointOfView(snapshot, previous = null) {
  const { game, viewerId } = snapshot;
  const has = (id) => id != null && game.players.some((p) => p.id === id);
  const fixed = momentViewer(snapshot);
  if (has(fixed)) return fixed;
  if (has(viewerId)) return viewerId;
  if (has(previous)) return previous;
  return (game.players.find((p) => !p.isBot && !p.eliminated) ?? game.players[0]).id;
}

/**
 * Desde dónde se ve caer a alguien: al costado de la mesa que tenga más despejado.
 * @returns {{x: number, z: number}} el sitio de la cámara, en metros desde el centro
 */
export function fallView(seat, others) {
  const at = (angle, radius) => ({ x: Math.sin(angle) * radius, z: Math.cos(angle) * radius });
  const target = at(seat.angle, 1.45);
  const clear = (eye) =>
    Math.min(
      9,
      ...others.map((o) => {
        // Distancia de la cabeza de cada uno a la línea entre la cámara y quien cae
        const p = at(o.angle, o.radius);
        const [dx, dz] = [target.x - eye.x, target.z - eye.z];
        const k = Math.min(0.8, Math.max(0, ((p.x - eye.x) * dx + (p.z - eye.z) * dz) / (dx * dx + dz * dz)));
        return Math.hypot(eye.x + dx * k - p.x, eye.z + dz * k - p.z);
      }),
    );
  const options = [0.62, -0.62, 0.9, -0.9, 1.15, -1.15].map((turn) => at(seat.angle + turn, 2.05));
  return options.reduce((best, eye) => (clear(eye) > clear(best) + 0.05 ? eye : best));
}

/**
 * Qué hace cada jugador ahora mismo.
 * @returns {{roles: Record<string, string>, cupAt: string|null, open: boolean, focus: string|null}}
 *   roles: idle, think (le toca), peek (mira sus dados), doubt (destapando), caught, gloat,
 *   win o out. cupAt: quién tiene el cubilete delante. open: si ya se destapó.
 */
export function stageDirections(snapshot) {
  const { game, revealing, playersBefore } = snapshot;
  const { result } = game.round;
  const players = playersBefore ?? game.players;
  const roles = Object.fromEntries(players.map((p) => [p.id, p.eliminated ? 'out' : 'idle']));
  if (!result) {
    const current = game.currentPlayerId;
    roles[current] = game.phase === PHASES.CALL ? 'peek' : 'think';
    return { roles, cupAt: current, open: false, focus: current };
  }

  const cupAt = result.doubterId ?? result.loserId;
  if (revealing) {
    roles[cupAt] = result.type === RESULTS.DOUBT ? 'doubt' : 'think';
    return { roles, cupAt, open: false, focus: cupAt };
  }

  // El que perdió se lamenta y, si hubo desconfianza, el otro se burla
  roles[result.loserId] = roles[result.loserId] === 'out' && game.phase !== PHASES.GAME_OVER ? 'out' : 'caught';
  if (result.type === RESULTS.DOUBT) {
    roles[result.loserId === result.callerId ? result.doubterId : result.callerId] = 'gloat';
  }
  if (game.phase === PHASES.GAME_OVER) roles[game.winnerId] = 'win';
  return { roles, cupAt, open: result.revealed, focus: roundReaction(game).playerId };
}
