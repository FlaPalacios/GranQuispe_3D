// La cerveza de la mesa: el vaso de cada uno, la botella con la que se sirven y las que quedan a
// un lado. Vaso y botella siguen los huesos `vaso` y `botella` del muñeco; las animaciones `drink`
// y `pour` ya vienen con las manos puestas, y aquí solo sube o baja lo que hay en el vaso.
import { CylinderGeometry, Group, LatheGeometry, MathUtils, Matrix4, Mesh, MeshStandardMaterial, TorusGeometry, Vector2, Vector3 } from 'three';
import { TABLE_Y } from './TableProps.js';

// Medidas de blender/rig.py
const GLASS_H = 0.118;
const GLASS_R0 = 0.028;
const GLASS_R1 = 0.035;
const BOTTLE_H = 0.285;
const SPOT = { left: 0.29, reach: 0.5 };
// Con más gente los vasos chocarían con el cubilete del vecino
export const MAX_GLASSES = 5;
// Segundos dentro de cada animación
const SIP = [1.1, 1.95];
const FILL = [1.45, 2.15];
const BOTTLE_OUT = [0.42, 3.0];
const SIP_SIZE = 0.3;
const FULL = 0.86; // hasta dónde llega la cerveza en el vaso
const UP = new Vector3(0, 1, 0);

const profile = (...points) => points.map(([r, y]) => new Vector2(r, y));

export class Drinks {
  constructor(bottleModel) {
    this.bottleModel = bottleModel;
    this.glass = new LatheGeometry(
      profile([0, 0], [GLASS_R0 - 0.002, 0], [GLASS_R0, 0.002], [GLASS_R1, GLASS_H - 0.001], [GLASS_R1 - 0.001, GLASS_H], [GLASS_R1 - 0.0025, GLASS_H - 0.001], [GLASS_R0 - 0.003, 0.01], [0, 0.009]),
      28,
    );
    // El labio y la base gruesa: sin ellos, un vaso casi vacío parecía una moneda sobre la mesa
    this.lip = new TorusGeometry(GLASS_R1 - 0.0012, 0.0013, 6, 28).rotateX(Math.PI / 2).translate(0, GLASS_H - 0.001, 0);
    this.base = new CylinderGeometry(GLASS_R0 + 0.0006, GLASS_R0, 0.009, 28).translate(0, 0.0047, 0);
    // Un cilindro de alto 1 desde el fondo del vaso: el nivel es su escala
    this.beer = new CylinderGeometry(GLASS_R1 - 0.0034, GLASS_R0 - 0.0034, 1, 24).translate(0, 0.5, 0);
    this.foam = new CylinderGeometry(GLASS_R1 - 0.0032, GLASS_R1 - 0.0036, 0.013, 24).translate(0, 0.0055, 0);
    this.stream = new CylinderGeometry(0.0028, 0.002, 1, 8).translate(0, -0.5, 0);
    this.materials = {
      // Casi negro: del vidrio solo se ven los brillos; con color claro, la lámpara lo volvía leche
      glass: new MeshStandardMaterial({ color: 0x1c2624, transparent: true, opacity: 0.17, roughness: 0.12, depthWrite: false }),
      edge: new MeshStandardMaterial({ color: 0xa9bdb2, transparent: true, opacity: 0.32, roughness: 0.2, depthWrite: false }),
      beer: new MeshStandardMaterial({ color: 0xb85e08, emissive: 0xa04c00, emissiveIntensity: 0.5, roughness: 0.4 }),
      foam: new MeshStandardMaterial({ color: 0xd9c8a4, roughness: 1 }),
    };
    // De canto el vidrio se ve más claro que de frente: eso dibuja el contorno del vaso
    this.materials.glass.onBeforeCompile = (shader) => {
      shader.fragmentShader = shader.fragmentShader.replace(
        '#include <opaque_fragment>',
        `float side = pow(1.0 - abs(dot(normal, normalize(vViewPosition))), 2.5);
        outgoingLight += vec3(0.20, 0.23, 0.20) * side;
        diffuseColor.a = mix(0.12, 0.62, side);
        #include <opaque_fragment>`,
      );
    };
    this.time = 0;
    this.nextSip = 3;
  }

  /** Le pone (o le quita) su vaso a un sitio de la mesa. */
  serve(entry, wanted) {
    if (!wanted) {
      entry.drink?.group.removeFromParent();
      entry.drink = null;
      return;
    }
    if (entry.drink) return;
    const { glass, edge, beer, foam } = this.materials;
    const group = new Group();
    const drink = {
      group,
      level: 0.45 + Math.random() * 0.55,
      cup: new Group(),
      beer: new Mesh(this.beer, beer),
      foam: new Mesh(this.foam, foam),
      bottle: this.bottleModel.clone(),
      stream: new Mesh(this.stream, beer),
    };
    const outer = new Mesh(this.glass, glass);
    outer.renderOrder = 2;
    outer.add(new Mesh(this.lip, edge), new Mesh(this.base, edge));
    drink.beer.castShadow = true;
    drink.beer.position.y = 0.01;
    drink.bottle.traverse((o) => (o.castShadow = o.isMesh));
    drink.bottle.visible = drink.stream.visible = false;
    drink.cup.add(outer, drink.beer, drink.foam);
    group.add(drink.cup, drink.bottle, drink.stream);
    entry.drink = drink;
    entry.group.parent.add(group);
  }

  update(dt, entries, quietIds) {
    this.time += dt;
    for (const entry of entries) if (entry.drink) this.animate(entry, dt);

    // De la nada, alguien que no está jugando se toma un trago o se sirve
    if (this.time < this.nextSip) return;
    this.nextSip = this.time + 2.5 + Math.random() * 5;
    const idle = entries.filter((e) => e.drink && quietIds(e.id) && e.doll?.role === 'idle' && e.doll.currentName === 'idle');
    const who = idle[Math.floor(Math.random() * idle.length)];
    who?.doll.play(who.drink.level < 0.32 ? 'pour' : 'drink', { fade: 0.25, then: ['idle'] });
  }

  animate({ drink, doll, seat }, dt) {
    const bone = doll?.bones.vaso?.bone;
    if (bone) M.copy(bone.matrixWorld).decompose(drink.cup.position, drink.cup.quaternion, S);
    else {
      drink.cup.position.set(Math.sin(seat.angle), 0, Math.cos(seat.angle)).multiplyScalar(seat.radius - SPOT.reach).setY(TABLE_Y);
      drink.cup.position.x -= Math.cos(seat.angle) * SPOT.left;
      drink.cup.position.z += Math.sin(seat.angle) * SPOT.left;
    }

    const clip = doll?.currentName;
    const t = doll?.current?.time ?? 0;
    const pouring = clip === 'pour' && t > FILL[0] && t < FILL[1];
    if (clip === 'drink' && t > SIP[0] && t < SIP[1]) drink.level -= (SIP_SIZE / (SIP[1] - SIP[0])) * dt;
    if (pouring) drink.level += dt / (FILL[1] - FILL[0]);
    // Volcado al desplomarse: se derrama todo
    if ((clip === 'out' || clip === 'sleep') && V.copy(UP).applyQuaternion(drink.cup.quaternion).y < 0.6) drink.level -= dt * 4;
    drink.level = MathUtils.clamp(drink.level, 0, 1);
    drink.beer.visible = drink.foam.visible = drink.level > 0.03;
    const height = Math.max(0.001, (GLASS_H - 0.012) * FULL * drink.level);
    const wide = MathUtils.lerp(GLASS_R0 / GLASS_R1, 1, height / GLASS_H);
    drink.beer.scale.set(MathUtils.lerp(1, 0.96, 1 - drink.level), height, MathUtils.lerp(1, 0.96, 1 - drink.level));
    drink.foam.position.y = 0.008 + height;
    drink.foam.scale.set(wide, 0.45 + drink.level * 0.75, wide);

    drink.bottle.visible = clip === 'pour' && t > BOTTLE_OUT[0] && t < BOTTLE_OUT[1];
    if (drink.bottle.visible) M.copy(doll.bones.botella.bone.matrixWorld).decompose(drink.bottle.position, drink.bottle.quaternion, S);
    drink.stream.visible = pouring;
    if (pouring) {
      // El chorro cae a plomo del pico de la botella a la cerveza
      drink.stream.position.set(0, BOTTLE_H, 0).applyQuaternion(drink.bottle.quaternion).add(drink.bottle.position);
      drink.stream.scale.y = Math.max(0.01, drink.stream.position.y - (drink.cup.position.y + 0.01 + height));
    }
  }
}

const M = new Matrix4();
const S = new Vector3();
const V = new Vector3();
