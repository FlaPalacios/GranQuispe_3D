// Lo que se toma en la mesa: el vaso de cada uno, la botella con la que se sirven y el bidón de
// turbo del Bar uni. Unos toman cerveza; otros, frutillada en caporal; en el Bar uni, todos turbo. Vaso y botella siguen los huesos `vaso` y `botella` del muñeco; las animaciones `drink`
// y `pour` ya vienen con las manos puestas, y aquí solo sube o baja lo que hay en el vaso.
import { CatmullRomCurve3, CylinderGeometry, Group, LatheGeometry, MathUtils, Matrix4, Mesh, MeshStandardMaterial, TorusGeometry, TubeGeometry, Vector2, Vector3 } from 'three';
import { mergeGeometries } from 'three/addons/utils/BufferGeometryUtils.js';
import { TABLE_Y } from './TableProps.js';

// Medidas de blender/rig.py
const BOTTLE_H = 0.285;
const BOTTLE_R = 0.036;
// h: alto; r0 y r1: radio de la base y de la boca (a media altura todos miden lo que cierra la
// mano). flutes: gajos tallados en la parte baja, hasta `cut` del alto. foam: 0 es sin espuma.
const DRINKS = {
  beer: { h: 0.118, r0: 0.028, r1: 0.035, color: 0xb85e08, glow: 0xa04c00, foam: 1, foamColor: 0xd9c8a4 },
  // El caporal de las chicherías
  frutillada: { h: 0.13, r0: 0.0245, r1: 0.0415, flutes: 10, cut: 0.42, color: 0x8f2a3c, glow: 0x661a2a, foam: 0.8, foamColor: 0xf0dcdc },
  turbo: { h: 0.116, r0: 0.0265, r1: 0.0365, flutes: 14, cut: 0.34, color: 0xc4b52a, glow: 0x9a8a10, foam: 0, foamColor: 0xffffff },
};
const JUG = { h: 0.275, r: 0.108, level: 0.55 };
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

/** Qué toma cada quien: depende del escenario y del asiento. */
export const drinkFor = (scenario, index) => (scenario === 'bar' ? 'turbo' : index % 2 ? 'frutillada' : 'beer');

// El vaso: pared, labio, base gruesa y, si es tallado, los gajos hundidos con su arco arriba
function glassGeometry({ h, r0, r1, flutes, cut }) {
  const at = (y) => MathUtils.lerp(r0, r1, y / h);
  const rows = Array.from({ length: 15 }, (_, i) => [at((h * (i + 0.1)) / 14.1), (h * (i + 0.1)) / 14.1]);
  const wall = new LatheGeometry(
    profile([0, 0], [r0 - 0.002, 0], ...rows, [r1 - 0.001, h], [r1 - 0.0025, h - 0.001], [r0 - 0.003, 0.01], [0, 0.009]),
    flutes ? flutes * 8 : 28,
  );
  const edges = [
    new TorusGeometry(r1 - 0.0012, 0.0013, 6, 28).rotateX(Math.PI / 2).translate(0, h - 0.001, 0),
    new CylinderGeometry(r0 + 0.0006, r0, 0.009, 28).translate(0, 0.0047, 0),
  ];
  if (flutes) {
    const step = (Math.PI * 2) / flutes;
    const top = (u) => h * cut * (0.72 + 0.28 * Math.sqrt(Math.max(0, 1 - u * u))); // u: -1 a 1 dentro del gajo
    const { position } = wall.attributes;
    for (let i = 0; i < position.count; i++) {
      const [x, y, z] = [position.getX(i), position.getY(i), position.getZ(i)];
      const r = Math.hypot(x, z);
      if (r < at(y) - 0.0008 || y < 0.004) continue; // solo la cara de afuera
      const u = (((Math.atan2(x, z) / step) % 1) + 1.5) % 1 * 2 - 1;
      const dent = 0.0022 * (1 - u * u) * (1 - MathUtils.smoothstep(y, top(u) - 0.006, top(u)));
      position.setXYZ(i, x * (1 - dent / r), y, z * (1 - dent / r));
    }
    wall.computeVertexNormals();
    // Los filos entre gajos: es lo que se reconoce de un caporal
    for (let i = 0; i < flutes; i++) {
      const points = Array.from({ length: 13 }, (_, k) => {
        const t = k / 12;
        const u = MathUtils.clamp((t - 0.5) * 3.4, -1, 1);
        const y = Math.abs(u) < 1 ? top(u) : MathUtils.lerp(0.008, top(1), 1 - (Math.abs(t - 0.5) - 0.294) / 0.206);
        const a = (i + u * 0.47) * step;
        return new Vector3(Math.sin(a) * at(y), y, Math.cos(a) * at(y));
      });
      edges.push(new TubeGeometry(new CatmullRomCurve3(points), 20, 0.00065, 4));
    }
  }
  return { wall, edge: mergeGeometries(edges) };
}

// Lo que hay en el vaso, hasta `height`: sus paredes siguen las del vidrio, que se abre hacia arriba
function fillTo(mesh, height, { h, r0, r1, thick }) {
  if (Math.abs(height - mesh.userData.height) < 0.0004) return;
  mesh.userData.height = height;
  mesh.geometry.dispose();
  const bottom = 0.01;
  const at = (y) => MathUtils.lerp(r0, r1, y / h) - thick;
  mesh.geometry = new CylinderGeometry(at(bottom + height), at(bottom), height, 24).translate(0, height / 2, 0);
}

/** Nada más que el perfil de una botella sin etiqueta, para lo que no viene embotellado. */
const flask = () =>
  new LatheGeometry(
    profile([0, 0], [BOTTLE_R - 0.002, 0], [BOTTLE_R, 0.006], [BOTTLE_R, 0.15], [BOTTLE_R * 0.9, 0.178], [BOTTLE_R * 0.52, 0.207], [BOTTLE_R * 0.4, 0.23], [BOTTLE_R * 0.38, BOTTLE_H - 0.01], [BOTTLE_R * 0.44, BOTTLE_H - 0.008], [BOTTLE_R * 0.44, BOTTLE_H]),
    24,
  );

export class Drinks {
  constructor(bottleModel) {
    this.bottleModel = bottleModel;
    this.flask = flask();
    this.stream = new CylinderGeometry(0.0028, 0.002, 1, 8).translate(0, -0.5, 0);
    this.materials = {
      // Casi negro: del vidrio solo se ven los brillos; con color claro, la lámpara lo volvía leche
      glass: new MeshStandardMaterial({ color: 0x1c2624, transparent: true, opacity: 0.17, roughness: 0.12, depthWrite: false }),
      edge: new MeshStandardMaterial({ color: 0xa9bdb2, transparent: true, opacity: 0.32, roughness: 0.2, depthWrite: false }),
    };
    this.kinds = {};
    for (const [kind, spec] of Object.entries(DRINKS)) {
      const { h, r0, r1, color, glow, foamColor } = spec;
      const thick = spec.flutes ? 0.0045 : 0.0034;
      this.kinds[kind] = {
        ...spec,
        ...glassGeometry(spec),
        thick,
        head: new CylinderGeometry(r1 - thick + 0.0002, r1 - thick - 0.0002, 0.013, 24).translate(0, 0.0055, 0),
        fill: new MeshStandardMaterial({ color, emissive: glow, emissiveIntensity: 0.5, roughness: 0.4 }),
        foamy: new MeshStandardMaterial({ color: foamColor, roughness: 1 }),
        rise: (h - 0.012) * FULL,
      };
    }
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

  /** El bidón de vidrio del Bar uni, a medio llenar. `metal`: su tapa y su caño, de objetos.glb. */
  jug(metal) {
    const { h, r, level } = JUG;
    const { fill } = this.kinds.turbo;
    const top = h * level;
    const glass = new Mesh(
      new LatheGeometry(profile([0, 0.004], [r * 0.86, 0.004], [r * 0.95, 0], [r, 0.012], [r, h * 0.66], [r * 0.95, h * 0.77], [r * 0.8, h * 0.87], [r * 0.66, h * 0.92], [r * 0.64, h]), 44),
      this.materials.glass,
    );
    const rims = [[r * 0.97, 0.004], [r * 1.002, h * 0.66], [r * 0.8, h * 0.87], [r * 0.66, h * 0.93]].map(([radius, y]) => new TorusGeometry(radius, 0.0016, 6, 44).rotateX(Math.PI / 2).translate(0, y, 0));
    const liquid = new Mesh(new LatheGeometry(profile([0, 0.009], [r * 0.93, 0.009], [r - 0.004, 0.016], [r - 0.004, top], [0, top]), 44), fill);
    glass.renderOrder = 2;
    // Vidrio grueso: dos capas, o la tapa parecía flotar
    const inner = glass.clone();
    inner.scale.set(0.975, 1, 0.975);
    liquid.castShadow = true;
    return new Group().add(glass, inner, new Mesh(mergeGeometries(rims), this.materials.edge), liquid, metal);
  }

  // Con qué se sirve: la cerveza de su botella; lo demás, de una botella sin etiqueta
  bottleOf(kind) {
    if (kind === 'beer') return this.bottleModel.clone();
    const { fill } = this.kinds[kind];
    const inside = new Mesh(this.flask, fill);
    inside.scale.set(0.93, 0.74, 0.93);
    const outside = new Mesh(this.flask, this.materials.glass);
    outside.renderOrder = 2;
    return new Group().add(inside, outside);
  }

  /** Le pone (o le quita, sin `kind`) su vaso a un sitio de la mesa. */
  serve(entry, kind) {
    if (entry.drink?.kind === kind) return;
    entry.drink?.group.removeFromParent();
    entry.drink?.beer.geometry.dispose();
    entry.drink = null;
    if (!kind) return;
    const { glass, edge } = this.materials;
    const { wall, edge: ridges, head, fill, foamy } = this.kinds[kind];
    const group = new Group();
    const drink = {
      kind,
      group,
      level: 0.45 + Math.random() * 0.55,
      cup: new Group(),
      beer: Object.assign(new Mesh(undefined, fill), { userData: { height: -1 } }),
      foam: new Mesh(head, foamy),
      bottle: this.bottleOf(kind),
      stream: new Mesh(this.stream, fill),
    };
    const outer = new Mesh(wall, glass);
    outer.renderOrder = 2;
    // Labio, base y filos: sin ellos, un vaso casi vacío parecía una moneda sobre la mesa
    outer.add(new Mesh(ridges, edge));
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
    const spec = this.kinds[drink.kind];
    const { h, r0, r1, foam, rise } = spec;
    drink.beer.visible = drink.level > 0.03;
    drink.foam.visible = foam > 0 && drink.beer.visible;
    const height = Math.max(0.001, rise * drink.level);
    // El vaso se angosta hacia abajo: con menos trago, la superficie es más chica
    const wide = MathUtils.lerp(r0 / r1, 1, (0.01 + height) / h);
    fillTo(drink.beer, height, spec);
    drink.foam.position.y = 0.008 + height;
    drink.foam.scale.set(wide, foam * (0.45 + drink.level * 0.75), wide);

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
