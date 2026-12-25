// Carteles que flotan sobre cada rival: nombre, cómo va y el globo con lo que cantó.
// Son HTML colocado encima del lienzo, para que el texto se lea nítido en cualquier pantalla.
import { Vector3 } from 'three';
import { LETTERS } from '../../engine/modes.js';
import { getLastCall } from '../../engine/rules.js';
import { h } from '../../ui/dom.js';
import { formatCall } from '../../ui/format.js';

const V = new Vector3();

// Cuenta corta, como el "0|6" de las mesas: letras de QUISPE, vidas o castigos
function score(game, player) {
  if (player.eliminated) return '✕';
  if (game.config.mode === 'lives') return `♥ ${player.lives}`;
  if (game.config.mode === 'penalty') return String(player.penalties ?? 0);
  return `${player.letters}|${LETTERS.length}`;
}

export class NameTags {
  constructor(parent) {
    // Lo mismo ya está en las tarjetas del HUD: aquí es solo para la vista
    this.layer = parent.appendChild(h('div', { class: 'tags', 'aria-hidden': 'true' }));
    this.tags = new Map();
  }

  // povId: de quién son los ojos (no lleva cartel); null si se mira la mesa desde fuera
  sync(game, players, povId) {
    this.layer.replaceChildren();
    this.tags.clear();
    if (!game) return;
    const last = getLastCall(game);
    for (const p of players) {
      if (p.id === povId) continue;
      const called = last?.playerId === p.id && !game.round.result;
      const el = h(
        'div',
        { class: ['tag3d', p.id === game.currentPlayerId && 'is-turn', p.eliminated && 'is-out'].filter(Boolean).join(' ') },
        called && h('span', { class: 'tag3d__call' }, formatCall(last.value)),
        h('span', { class: 'tag3d__name' }, p.name, ' ', h('b', {}, score(game, p))),
      );
      this.layer.append(el);
      this.tags.set(p.id, el);
    }
  }

  place(id, head, camera, canvas, top, hidden) {
    const el = this.tags.get(id);
    if (!el) return;
    V.copy(head);
    V.y += 0.36;
    V.project(camera);
    const visible = !hidden && V.z < 1 && Math.abs(V.x) < 1.05;
    el.style.opacity = visible ? '1' : '0';
    if (!visible) return;
    const x = ((V.x + 1) / 2) * canvas.width;
    const y = Math.max(((1 - V.y) / 2) * canvas.height, top + el.offsetHeight);
    el.style.transform = `translate(${x.toFixed(1)}px, ${y.toFixed(1)}px) translate(-50%, -100%)`;
  }
}
