// El cubilete y los dos dados. El cubilete siempre está con alguien: sigue el hueso `cup` de
// quien lo tiene, así que cuando el muñeco sacude, golpea o espía, se mueve con sus manos.
import { Group, MathUtils, Matrix4, Quaternion, Vector3 } from 'three';

export const TABLE_Y = 0.74;
// Dónde se apoya el cubilete frente a cada uno, medido desde su asiento
const CUP_REACH = 0.46;
const PASS_DELAY = 0.3;
const PASS_TIME = 0.55;
const OPEN_TIME = 0.55;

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
    this.time = 0;
  }

  // holder: { seat, doll }. snap: sin deslizarse (al empezar, al cambiar de punto de vista)
  give(holder, { snap = false } = {}) {
    if (!snap && this.holder?.seat === holder.seat) {
      this.holder = holder;
      return;
    }
    this.previous = snap ? null : this.holder;
    this.holder = holder;
    this.givenAt = this.time;
    this.cup.visible = true;
  }

  // suspense: el cubilete tiembla antes de levantarse. open: ya se levantó
  setReveal({ suspense, open }) {
    if (suspense && !this.suspense) this.suspenseAt = this.time;
    this.suspense = suspense;
    if (open && this.openedAt === null) this.openedAt = this.time;
    if (!open) this.openedAt = null;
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
        .addScaledVector(spot.forward, side * 0.006 - toward);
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
    const { cup } = this;
    this.follow(this.holder, cup.position, cup.quaternion);

    if (this.previous) {
      const t = (this.time - this.givenAt - PASS_DELAY) / PASS_TIME;
      if (t >= 1) this.previous = null;
      else {
        // Se desliza tapado por el paño: los dados no se ven
        this.follow(this.previous, P, Q);
        const k = MathUtils.smootherstep(t, 0, 1);
        cup.position.lerpVectors(P, cup.position, k);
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

    if (this.openedAt !== null) {
      const t = Math.min(1, (this.time - this.openedAt) / OPEN_TIME);
      const spot = cupSpot(this.holder.seat);
      const lay = MathUtils.smoothstep(t, 0.3, 1);
      cup.position.copy(spot.position).addScaledVector(spot.right, 0.15 * lay).addScaledVector(spot.forward, 0.1 * lay);
      cup.position.y += Math.sin(Math.min(1, t * 1.05) * Math.PI) * 0.2 + 0.062 * lay;
      Q.setFromAxisAngle(spot.forward, (Math.PI / 2) * lay);
      cup.quaternion.setFromAxisAngle(UP, spot.yaw).premultiply(Q);
    }
  }
}

const M = new Matrix4();
const P = new Vector3();
const S = new Vector3();
const Q = new Quaternion();
