// Un personaje sentado a la mesa: el muñeco, sus animaciones y su cara. No sabe nada del juego;
// GameScene le dice qué papel hace (setRole) y hacia dónde mira.
import { AnimationMixer, Color, LoopOnce, LoopRepeat, MathUtils, MeshBasicMaterial, Quaternion, Vector3 } from 'three';
import { clone as cloneRigged } from 'three/addons/utils/SkeletonUtils.js';

// Cuadros por segundo de los muñecos: a saltitos, como una película hecha foto a foto
const FPS = 24;
const X = new Vector3(1, 0, 0);
const Y = new Vector3(0, 1, 0);
const SHADOW = new MeshBasicMaterial({ color: 0x120a08 });
// Con más de cuatro jugadores los personajes se repiten: un tinte los distingue
const TINTS = [0xffffff, 0xffc9a8, 0xb8d4ff];

// Cara de cada papel: formas de la boca, cejas (grados, + tristes) y párpados (0 abiertos, 1 cerrados)
const FACES = {
  idle: { sonrisa: 0.25, brow: 0, lid: 0.12 },
  think: { mueca: 0.35, brow: -5, lid: 0.22 },
  peek: { mueca: 0.2, brow: 4, lid: 0 },
  doubt: { mueca: 0.8, brow: -14, lid: 0.3 },
  caught: { triste: 1, abierta: 0.25, brow: 16, lid: 0 },
  gloat: { sonrisa: 1, abierta: 0.35, brow: -7, lid: 0.35, laugh: true },
  win: { sonrisa: 1, abierta: 0.4, brow: 8, lid: 0.3, laugh: true },
  // Borracho: primero se le cierran los ojos y después ronca con la boca abierta
  out: { mueca: 0.4, abierta: 0.2, brow: 9, lid: 0.72 },
  sleep: { abierta: 0.35, brow: 5, lid: 1, snore: true },
};
const LOOPS = new Set(['idle', 'think', 'shake', 'peekLoop', 'win', 'sleep']);

export class Doll {
  constructor(gltf, name, repeat = 0) {
    this.root = cloneRigged(gltf.scene);
    this.parts = {};
    this.root.traverse((o) => {
      if (!o.isMesh) return;
      const part = o.name.slice(name.length + 1);
      this.parts[part] = o;
      o.castShadow = part === 'cuerpo' || part === 'cabeza';
      o.receiveShadow = o.castShadow;
      o.frustumCulled = false; // la animación lo saca de su caja original
      if (repeat && o.castShadow) {
        o.material = o.material.clone();
        o.material.color = new Color(TINTS[repeat % TINTS.length]);
      }
      o.userData.lit = o.material;
    });
    this.lidOpen = 60;
    this.root.traverse((o) => (this.lidOpen = o.userData.parpado ?? this.lidOpen));
    this.root.updateMatrixWorld(true);
    this.bones = {};
    const rootInverse = this.root.getWorldQuaternion(new Quaternion()).invert();
    for (const key of ['head', 'neck', 'eyeL', 'eyeR', 'lidL', 'lidR', 'browL', 'browR', 'cup', 'vaso', 'botella']) {
      const bone = this.root.getObjectByName(key);
      if (!bone) continue;
      // Para girar un hueso en ejes del muñeco y no en los suyos, que apuntan a cualquier lado
      const parent = rootInverse.clone().multiply(bone.parent.getWorldQuaternion(new Quaternion()));
      this.bones[key] = { bone, parent, parentInverse: parent.clone().invert(), rest: bone.quaternion.clone() };
    }

    this.lookBones = [this.bones.head, this.bones.neck].filter(Boolean);

    this.mixer = new AnimationMixer(this.root);
    this.actions = Object.fromEntries(gltf.animations.map((clip) => [clip.name, this.mixer.clipAction(clip)]));
    this.queue = [];
    this.role = null;
    this.face = { ...FACES.idle };
    this.look = { yaw: 0, pitch: 0, eyeYaw: 0, eyePitch: 0 };
    this.lookTarget = null;
    this.clock = Math.random();
    this.time = Math.random() * 4;
    this.nextBlink = 1 + Math.random() * 3;
    this.talkUntil = 0;
    this.play('idle', { fade: 0 });
    this.mixer.update(this.time);
  }

  // Encadena animaciones: play('slam', { then: ['peek', 'peekLoop'] })
  play(name, { fade = 0.14, then = [], speed = 1 } = {}) {
    const next = this.actions[name];
    this.queue = then;
    if (!next) return;
    const same = this.current === next;
    if (same && LOOPS.has(name)) {
      next.timeScale = speed;
      return;
    }
    next.reset();
    next.setLoop(LOOPS.has(name) ? LoopRepeat : LoopOnce, Infinity);
    next.clampWhenFinished = true;
    next.timeScale = speed;
    next.setEffectiveWeight(1).play();
    if (this.current && !same) {
      if (fade) next.crossFadeFrom(this.current, fade, false);
      else this.current.stop();
    }
    this.current = next;
    this.currentName = name;
  }

  setRole(role) {
    if (role === this.role) return;
    this.role = role;
  }

  // En primera persona se ve el propio cuerpo, pero no la cabeza por dentro
  hideHead(hidden) {
    this.headHidden = hidden;
    this.parts.cabeza.visible = this.parts.boca.visible = !hidden;
  }

  setSilhouette(on) {
    for (const mesh of Object.values(this.parts)) mesh.material = on ? SHADOW : mesh.userData.lit;
  }

  talk(seconds) {
    this.talkUntil = this.time + seconds;
  }

  // A saltos de 1/24 s. Devuelve si hubo cuadro nuevo, para no recalcular sombras de más
  update(dt) {
    this.clock += dt;
    const frame = 1 / FPS;
    if (this.clock < frame) return false;
    const step = Math.min(this.clock - (this.clock % frame), 0.25);
    this.clock %= frame;
    this.time += step;
    // El mixer solo escribe los huesos cuya animación cambió: sin devolverlos a su sitio, el giro
    // de la mirada se iría sumando cuadro tras cuadro
    for (const b of this.lookBones) if (b.clean) b.bone.quaternion.copy(b.clean);
    this.mixer.update(step);
    for (const b of this.lookBones) b.clean = (b.clean ?? new Quaternion()).copy(b.bone.quaternion);
    const { current } = this;
    if (this.queue.length && current.time >= current.getClip().duration - 0.02) {
      const [next, ...rest] = this.queue;
      this.play(next, { fade: 0.12, then: rest });
    }
    if (!this.headHidden) this.animateFace(step);
    return true;
  }

  turn(key, yaw, pitch, base) {
    const b = this.bones[key];
    if (!b) return;
    Q1.setFromAxisAngle(Y, yaw).multiply(Q2.setFromAxisAngle(X, pitch));
    b.bone.quaternion.copy(Q3.copy(b.parentInverse).multiply(Q1).multiply(b.parent).multiply(base ?? b.bone.quaternion));
  }

  animateFace(dt) {
    const asleep = this.role === 'out';
    const face = FACES[this.currentName === 'sleep' ? 'sleep' : this.role] ?? FACES.idle;
    const k = 1 - Math.exp(-dt * 11);
    const talking = this.time < this.talkUntil;
    const t = this.time;
    const speech = talking ? 0.35 + 0.65 * Math.abs(Math.sin(t * 13) * Math.sin(t * 7.3 + 1)) : 0;
    const laugh = face.laugh ? 0.5 * Math.abs(Math.sin(t * 13)) : face.snore ? 0.3 * Math.max(0, Math.sin(t * 1.57)) : 0;
    const { boca } = this.parts;
    for (const [shape, i] of Object.entries(boca.morphTargetDictionary ?? {})) {
      const goal = shape === 'abierta' ? Math.min(1, (face.abierta ?? 0) + speech + laugh) : (face[shape] ?? 0) * (talking ? 0.5 : 1);
      boca.morphTargetInfluences[i] += (goal - boca.morphTargetInfluences[i]) * (shape === 'abierta' ? Math.min(1, k * 1.8) : k);
    }

    // Mirada: los ojos llegan primero y la cabeza acompaña a medias
    let yaw = 0.12 * Math.sin(t * 0.7);
    let pitch = 0;
    if (this.lookTarget && !asleep) {
      const local = this.root.worldToLocal(V1.copy(this.lookTarget));
      yaw = MathUtils.clamp(Math.atan2(local.x, local.z), -1.25, 1.25);
      pitch = MathUtils.clamp(-Math.atan2(local.y - 1.25, Math.hypot(local.x, local.z)), -0.5, 0.7);
    }
    // Con el vaso en la boca o sirviendo, la cabeza ya va donde la lleva la animación
    const busy = this.currentName === 'drink' || this.currentName === 'pour';
    const free = asleep || this.role === 'caught' || busy ? 0 : this.role === 'win' ? 0.4 : 1;
    const { look } = this;
    look.yaw += (yaw * 0.55 * free - look.yaw) * k * 0.55;
    look.pitch += (pitch * 0.35 * free - look.pitch) * k * 0.55;
    look.eyeYaw += (MathUtils.clamp(yaw * 0.5, -0.42, 0.42) * free - look.eyeYaw) * k;
    look.eyePitch += (MathUtils.clamp(pitch * 0.6, -0.25, 0.35) * free - look.eyePitch) * k;
    this.turn('neck', look.yaw * 0.4, look.pitch * 0.4);
    this.turn('head', look.yaw * 0.6, look.pitch * 0.6);

    // Parpadeo
    if (t > this.nextBlink && !asleep) {
      this.blinkAt = t;
      this.nextBlink = t + 1.6 + Math.random() * 3.6;
    }
    const blinking = t - (this.blinkAt ?? -1) < 0.13;
    this.face.lid += ((blinking ? 1 : face.lid) - this.face.lid) * (blinking ? 1 : Math.min(1, k * 2));
    this.face.brow += (face.brow + speech * 5 - this.face.brow) * k;
    const lid = MathUtils.degToRad((this.lidOpen + 8) * this.face.lid);
    for (const side of ['L', 'R']) {
      this.turn(`eye${side}`, look.eyeYaw, look.eyePitch, this.bones[`eye${side}`]?.rest);
      this.turn(`lid${side}`, 0, lid, this.bones[`lid${side}`]?.rest);
      this.tilt(`brow${side}`, MathUtils.degToRad(this.face.brow) * (side === 'L' ? -1 : 1));
    }
  }

  // Cejas: giran sobre el eje que sale de la cara
  tilt(key, angle) {
    const b = this.bones[key];
    if (!b) return;
    Q1.setFromAxisAngle(Z, angle);
    b.bone.quaternion.copy(Q3.copy(b.parentInverse).multiply(Q1).multiply(b.parent).multiply(b.rest));
  }

  dispose() {
    this.mixer.stopAllAction();
    this.root.removeFromParent();
  }
}

const Z = new Vector3(0, 0, 1);
const V1 = new Vector3();
const Q1 = new Quaternion();
const Q2 = new Quaternion();
const Q3 = new Quaternion();
