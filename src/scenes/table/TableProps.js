// El cubilete y los dos dados. El cubilete siempre está con alguien: sigue el hueso `cup` de
// quien lo tiene, así que cuando el muñeco sacude, golpea, espía o destapa, se mueve con su mano.
import { Group, MathUtils, Matrix4, Quaternion, Vector3 } from 'three';

export const TABLE_Y = 0.74;
// Dónde se apoya el cubilete frente a cada uno, medido desde su asiento
const CUP_REACH = 0.48;
// Al destapar queda parado a un lado: ASIDE de blender/rig.py, que es donde lo suelta la mano
const ASIDE = { right: 0.205, forward: 0.075 };
const PASS_DELAY = 0.3;
const PASS_TIME = 0.55;
// Si su camino pasa por el centro, se abre hacia un lado para no llevarse el plato de canchita
// (o el bidón de turbo, que es más ancho)
const DETOUR = 0.21;
const OPEN_TIME = 0.78; // cuándo lo apoya la animación `lift`
// Medio dado más un pelo: apoyado sobre el paño, no hundido
const DIE_Y = TABLE_Y + 0.0222;

// Hacia dónde apunta cada cara del dado (la opuesta suma 7)
const FACE = { 1: [0, 1, 0], 6: [0, -1, 0], 2: [0, 0, 1], 5: [0, 0, -1], 3: [1, 0, 0], 4: [-1, 0, 0] };
const UP = new Vector3(0, 1, 0);

/** El sitio del cubilete frente a un asiento, y sus ejes: hacia el centro y hacia su derecha. */
export function cupSpot(seat) {
  const out = new Vector3(Math.sin(seat.angle), 0, Math.cos(seat.angle));
  return {
    position: out.clone().multiplyScalar(seat.radius - CUP_REACH).setY(TABLE_Y),
    forward: out.clone().negate(),
    right: new Vector3(Math.cos(seat.angle), 0, -Math.sin(seat.angle)),
    yaw: seat.angle + Math.PI,
  };
}

export class TableProps {
  constructor(cupModel, dieModel) {
    this.cup = new Group().add(cupModel.clone());
    this.dice = [0, 1].map(() => new Group().add(dieModel.clone()));
    for (const o of [this.cup, ...this.dice]) {
      o.traverse((m) => m.isMesh && Object.assign(m, { castShadow: true, receiveShadow: true }));
    }
    this.dice.forEach((d) => (d.visible = false));
    this.cup.visible = false;
    this.holder = null;
    this.openedAt = null;
    this.slide = null;
    this.time = 0;
  }

  /**
   * Quién tiene el cubilete ({ seat, doll }) y cómo está. suspense: tiembla antes de levantarse.
   * open: ya se destapó. snap: sin deslizarse (al empezar o al cambiar de punto de vista).
   */
  place(holder, { suspense = false, open = false, snap = false } = {}) {
    const closing = this.openedAt !== null && !open;
    if (snap) this.slide = null;
    else if (closing) this.slide = { at: this.time, position: this.cup.position.clone(), quaternion: this.cup.quaternion.clone() };
    else if (this.holder && this.holder.seat !== holder.seat) this.slide = { at: this.time, holder: this.holder };
    this.holder = holder;
    this.cup.visible = true;
    if (suspense && !this.suspense) this.suspenseAt = this.time;
    this.suspense = suspense;
    if (!open) this.openedAt = null;
    // Al retomar una partida ya destapada, el cubilete aparece directo a un lado
    else if (this.openedAt === null) this.openedAt = snap ? -10 : this.time;
  }

  // Los dados solo existen en la escena cuando quien mira puede verlos
  showDice(values, seat, toward = 0) {
    const key = values ? `${values}|${seat.angle}|${toward}` : '';
    if (key === this.diceKey) return;
    this.diceKey = key;
    this.dice.forEach((die, i) => {
      die.visible = Boolean(values);
      if (!values) return;
      const spot = cupSpot(seat);
      const side = i ? 1 : -1;
      die.position
        .copy(spot.position)
        .addScaledVector(spot.right, side * 0.029)
        .addScaledVector(spot.forward, side * 0.006 - toward)
        .setY(DIE_Y);
      const lie = new Quaternion().setFromUnitVectors(new Vector3(...FACE[values[i]]), UP);
      die.quaternion.setFromAxisAngle(UP, spot.yaw + side * 0.35 + values[i] * 0.21).multiply(lie);
    });
  }

  follow(holder, position, quaternion) {
    const bone = holder.doll?.bones.cup?.bone;
    if (bone) {
      M.copy(bone.matrixWorld).decompose(position, quaternion, S);
      return;
    }
    const spot = cupSpot(holder.seat);
    position.copy(spot.position);
    quaternion.setFromAxisAngle(UP, spot.yaw);
  }

  update(dt) {
    this.time += dt;
    if (!this.holder) return;
    const { cup, slide } = this;
    this.follow(this.holder, cup.position, cup.quaternion);

    if (this.openedAt !== null) {
      const t = (this.time - this.openedAt) / OPEN_TIME;
      // Mientras la mano lo lleva, manda su hueso; después se queda donde lo dejó
      if (t < 1 && this.holder.doll?.currentName === 'lift') return;
      const spot = cupSpot(this.holder.seat);
      const k = MathUtils.smoothstep(t, 0, 1);
      cup.position.copy(spot.position).addScaledVector(spot.right, ASIDE.right * k).addScaledVector(spot.forward, ASIDE.forward * k);
      cup.position.y += t < 1 ? Math.sin(Math.max(0, t) * Math.PI) * 0.2 : 0;
      cup.quaternion.setFromAxisAngle(UP, spot.yaw);
      return;
    }

    if (slide) {
      const t = (this.time - slide.at - PASS_DELAY) / PASS_TIME;
      if (t >= 1) this.slide = null;
      else {
        // Se desliza tapado por el paño: los dados no se ven
        if (slide.holder) this.follow(slide.holder, P, Q);
        else {
          P.copy(slide.position);
          Q.copy(slide.quaternion);
        }
        const k = MathUtils.smootherstep(t, 0, 1);
        const [dx, dz] = [cup.position.x - P.x, cup.position.z - P.z];
        const length = Math.hypot(dx, dz) || 1;
        const miss = (P.x * dz - P.z * dx) / length; // a qué distancia del centro pasa, y por qué lado
        const bow = Math.sin(Math.PI * k) * Math.max(0, DETOUR - Math.abs(miss)) * (miss < 0 ? -1 : 1);
        cup.position.lerpVectors(P, cup.position, k);
        cup.position.x += (dz / length) * bow;
        cup.position.z -= (dx / length) * bow;
        cup.quaternion.slerpQuaternions(Q, cup.quaternion, k);
      }
    }

    if (this.suspense) {
      const t = this.time - this.suspenseAt;
      const force = MathUtils.smoothstep(t, 0.7, 2.1);
      Q.setFromAxisAngle(UP, Math.sin(t * 31) * 0.07 * force);
      cup.quaternion.multiply(Q);
      cup.position.y += Math.abs(Math.sin(t * 23)) * 0.007 * force;
    }
  }
}

const M = new Matrix4();
const P = new Vector3();
const S = new Vector3();
const Q = new Quaternion();
