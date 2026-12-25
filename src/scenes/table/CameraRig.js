// La cámara: los ojos de quien juega. Se inclina a mirar sus dados, se acerca cuando destapan
// y sigue a quien reacciona. Todo cambio de plano es un movimiento suave, nunca un corte,
// salvo que se pida (snap) al cambiar de asiento.
import { MathUtils, PerspectiveCamera, Vector3 } from 'three';
import { cupSpot } from './TableProps.js';

const CENTER = new Vector3(0, 0.98, 0);

export class CameraRig {
  constructor() {
    this.camera = new PerspectiveCamera(50, 1, 0.06, 90);
    this.eye = new Vector3(0, 1.5, 2.4);
    this.aim = CENTER.clone();
    this.width = 70; // grados que se ven a lo ancho
    this.pointer = { x: 0, y: 0 };
    this.sway = { x: 0, y: 0 };
    this.snapNext = true;
    this.view = null;
  }

  // El lienzo y la parte de él que queda libre de paneles: ahí se centra lo que se mira
  resize(canvas, zone) {
    this.view = { canvas, zone };
    this.camera.aspect = canvas.width / canvas.height;
    const dx = canvas.width / 2 - (zone.x + zone.width / 2);
    const dy = canvas.height / 2 - (zone.y + zone.height / 2);
    this.camera.setViewOffset(canvas.width, canvas.height, dx, dy, canvas.width, canvas.height);
  }

  snap() {
    this.snapNext = true;
  }

  /** shot: { type, seat, head, cupSeat, target }, lo decide GameScene */
  update(dt, time, shot, calm) {
    if (!this.view) return;
    const { zone, canvas } = this.view;
    const aspect = zone.width / zone.height;
    let width = 74;
    let speed = 5;
    let tall = 36; // y a lo alto, desde el centro
    let look = 1; // cuánto mueve el puntero

    if (shot.type === 'menu') {
      const a = calm ? 0.2 : Math.sin(time * 0.11) * 0.55;
      const far = aspect < 1 ? 2.55 : 2.35;
      E.set(Math.sin(a) * far, 1.5 + (calm ? 0 : Math.sin(time * 0.17) * 0.06), Math.cos(a) * far);
      A.set(0, 0.98, -0.25);
      width = 58;
      look = 0.5;
    } else {
      const out = O.set(Math.sin(shot.seat.angle), 0, Math.cos(shot.seat.angle));
      // En vertical entra menos a lo ancho: la cámara se echa un poco hacia atrás
      const back = MathUtils.clamp(1.15 - aspect, 0, 0.6) * 0.45;
      if (shot.head) E.copy(shot.head);
      else E.copy(out).multiplyScalar(shot.seat.radius).setY(1.24);
      E.addScaledVector(out, back - 0.03);
      E.y += 0.15 + back * 0.55;
      // Quien ya cayó no mira desde el piso
      if (shot.outside) E.copy(out).applyAxisAngle(UP, 0.72).multiplyScalar(1.6).setY(1.75);

      if (shot.type === 'dice') {
        const spot = cupSpot(shot.seat);
        // Bajo y por delante: se mira por la boca del cubilete, que está inclinado hacia uno
        A.copy(spot.position).addScaledVector(spot.forward, -0.03);
        A.y += 0.045;
        E.copy(spot.position).addScaledVector(spot.forward, -0.25);
        E.y += 0.27;
        width = 44;
        look = 0.25;
      } else if (shot.type === 'reveal' || shot.type === 'suspense') {
        const spot = cupSpot(shot.cupSeat);
        const near = shot.type === 'reveal' ? 1 : MathUtils.smoothstep(shot.time, 0.5, 2.1) * 0.75;
        A.copy(spot.position);
        A.y += 0.2 * (1 - near) + 0.03;
        // Desde el lado de quien mira, en picado sobre los dados
        P.copy(E).sub(spot.position).setY(0).normalize().multiplyScalar(0.36).add(spot.position);
        P.y += 0.46;
        E.lerp(P, near);
        width = MathUtils.lerp(62, 40, near);
        speed = shot.type === 'reveal' ? 7 : 4;
        look = 0;
      } else if (shot.type === 'face') {
        A.copy(shot.target);
        E.lerp(A, 0.24);
        E.y = Math.max(E.y, 1.3);
        width = 46;
        speed = 6;
        look = 0.3;
      } else if (shot.type === 'winner') {
        // De frente al ganador, aunque sea quien mira
        P.set(Math.sin(shot.target.angle), 0, Math.cos(shot.target.angle));
        const turn = calm ? 0.3 : Math.sin(time * 0.4) * 0.35;
        O.copy(P).applyAxisAngle(UP, turn);
        A.copy(P).multiplyScalar(shot.target.radius).setY(1.15);
        E.copy(A).addScaledVector(O, -1.25).setY(1.32);
        width = 62;
        speed = 2.5;
        look = 0.2;
      } else if (shot.type === 'fall') {
        // Tercera persona, de costado: se le ve tambalearse y acabar en el piso (o en la mesa)
        const drop = calm ? 1 : MathUtils.smoothstep(shot.time, 0.9, 2.2);
        P.set(Math.sin(shot.target.angle), 0, Math.cos(shot.target.angle));
        A.copy(P).multiplyScalar(shot.target.radius + (shot.floor ? 0.28 : -0.3) * drop).setY(shot.floor ? MathUtils.lerp(1.0, 0.5, drop) : 0.92);
        E.set(shot.from.x, 1.5 + 0.25 * drop, shot.from.z);
        width = 64;
        tall = 34;
        speed = 6;
        look = 0.15;
      } else if (shot.type === 'spectate') {
        // Desde arriba y de lado: la mesa entera y su propio cuerpo, que ya no juega
        // En vertical, más por detrás: el cuerpo queda abajo y la mesa arriba, y entran los dos
        const tallView = aspect < 1;
        const turn = (tallView ? 0.3 : 0.72) + (calm ? 0 : Math.sin(time * 0.09) * 0.12);
        E.copy(out).applyAxisAngle(UP, turn).multiplyScalar(tallView ? 2.75 : 2.2).setY(shot.low ? 1.85 : 2.45);
        A.copy(out).multiplyScalar(tallView ? 0.75 : 0.6).setY(0.5);
        width = 92;
        tall = 44;
        speed = 2;
        look = 0.35;
      } else {
        A.copy(CENTER).addScaledVector(out, -0.1);
        A.y -= shot.count > 2 ? 0.12 : 0.08;
        // Sigue con la mirada a quien juega
        const crowd = shot.count > 4;
        if (shot.target) A.lerp(shot.target, crowd ? 0.38 : 0.22);
        if (crowd) E.addScaledVector(out, 0.1);
        tall = crowd ? 42 : aspect < 1 ? 40 : 36;
        width = shot.count > 5 ? 92 : shot.count > 2 ? 80 : 68;
      }
    }

    const k = this.snapNext ? 1 : 1 - Math.exp(-dt * speed);
    this.snapNext = false;
    this.eye.lerp(E, k);
    this.aim.lerp(A, k);
    this.width += (width - this.width) * k;
    const s = 1 - Math.exp(-dt * 4);
    this.sway.x += (this.pointer.x * look - this.sway.x) * s;
    this.sway.y += (this.pointer.y * look - this.sway.y) * s;

    const { camera } = this;
    camera.position.copy(this.eye);
    // Respiración: un vaivén mínimo para que la vista no quede clavada
    if (!calm) camera.position.y += Math.sin(time * 1.4) * 0.004;
    camera.lookAt(this.aim);
    camera.rotateOnWorldAxis(UP, -this.sway.x * 0.42);
    // Hacia arriba gira más que hacia abajo: el techo también tiene lo suyo
    camera.rotateX(-this.sway.y * (this.sway.y < 0 ? 0.5 : 0.16));

    // El ancho pedido se cumple dentro de la zona libre; en vertical se limita el alto
    const half = Math.tan(MathUtils.degToRad(this.width / 2)) / aspect;
    const zoneHalf = MathUtils.clamp(half, Math.tan(MathUtils.degToRad(15)), Math.tan(MathUtils.degToRad(shot.type === 'dice' || shot.type === 'reveal' ? 27 : tall)));
    const fov = 2 * MathUtils.radToDeg(Math.atan((zoneHalf * canvas.height) / zone.height));
    if (Math.abs(fov - camera.fov) > 0.01) {
      camera.fov = Math.min(fov, 100);
      camera.updateProjectionMatrix();
    }
  }
}

const UP = new Vector3(0, 1, 0);
const E = new Vector3();
const A = new Vector3();
const O = new Vector3();
const P = new Vector3();
