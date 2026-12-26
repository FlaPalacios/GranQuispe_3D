// La mesa en 3D: carga el escenario y los muñecos, y en cada cuadro los lleva a donde manda el
// estado de la partida. No decide reglas ni guarda nada del juego: lee el store y dibuja.
// Quién hace qué sale de table/director.js; aquí solo se ejecuta.
import {
  CanvasTexture,
  CircleGeometry,
  Color,
  DirectionalLight,
  DoubleSide,
  Group,
  HalfFloatType,
  HemisphereLight,
  Mesh,
  MeshBasicMaterial,
  NeutralToneMapping,
  PCFShadowMap,
  PointLight,
  Scene,
  ShadowMaterial,
  SpotLight,
  Vector2,
  Vector3,
  WebGLRenderer,
  WebGLRenderTarget,
} from 'three';
import { voiceDuration } from '../app/audio.js';
import { characterIndexFor } from '../app/characters.js';
import { needsPassScreen, viewerCanSeeDice } from '../app/gameStore.js';
import { getPreference } from '../app/preferences.js';
import { roundVoice } from '../app/reaction.js';
import { PHASES } from '../engine/rules.js';
import { CameraRig } from './table/CameraRig.js';
import { ContactShadows } from './table/ContactShadows.js';
import { Doll } from './table/Doll.js';
import { Drinks, MAX_GLASSES, drinkFor } from './table/Drinks.js';
import { NameTags } from './table/NameTags.js';
import { TABLE_Y, TableProps } from './table/TableProps.js';
import { fallView, pointOfView, seating, stageDirections } from './table/director.js';
import { CHARACTER_MODELS, forgetModel, loadModel } from './table/models.js';
import { COLORS } from './shared/theme.js';

// Luz de lo que se mueve. La del escenario ya viene horneada en su textura; esta la imita para
// que los muñecos parezcan estar ahí. point: [color, fuerza, x, y, z]
const LIGHTS = {
  cantina: {
    baked: 1.35, // aclara la textura horneada
    hemi: [0xffcf9a, 0x5a2c18, 1.15],
    key: { color: 0xffbf78, power: 19, spot: true },
    points: [[0xff3aa0, 9, 1.6, 2.1, -2.7], [0x3fd8ff, 7, 0, 2.2, 2.7], [0xff8a4a, 6, -2.5, 1.3, 1.6], [0xa8e4ff, 4, 2.4, 1.2, 1.6]],
  },
  bar: {
    baked: 1.2,
    neon: { white: 0, glow: 1.15 }, // naranja de verdad: con el blanco de siempre salía rosado
    hemi: [0xffe6cc, 0x5a4448, 1.2],
    key: { color: 0xffdcb4, power: 17, spot: true },
    points: [[0xff6a2a, 4, -1.4, 1.4, -3], [0x7a8cff, 3, 0.6, 1.8, 2.7], [0xffe8c8, 5, 2.4, 2.4, 0.6], [0xffe8c8, 5, -2.4, 2.4, 1.2]],
  },
  andino: {
    baked: 1.45,
    neon: { white: 0, glow: 2.4 }, // faroles y ventanas de luz cálida
    hemi: [0xe0a8c8, 0x6a5a2c, 2.3],
    key: { color: 0xffab62, power: 4, spot: false, from: [3.4, 2.4, -2.2] },
    points: [[0xffb050, 5, -2.6, 1.8, -1.4], [0xffb050, 4, 0.4, 2.0, -2.4], [0xffb050, 4, -0.4, 2.0, 2.4]],
  },
};
const TABLE_CENTER = new Vector3(0, 1.05, 0);
// Cuánto se quedan los dados a la vista antes de pasar a la cara de quien reacciona
const DICE_SHOT = 1.9;
const SHAKE_HOLD = 0.42;
// Quien queda fuera se lamenta un momento antes de desplomarse, y la cámara se queda a verlo
const LAMENT = 1.7;
const FALL_SHOT = 3.6;
const LIFT_TIME = 1.25; // lo que tarda en destapar, con su mano
// Estos se caen de espaldas al piso; los otros dos se desploman sobre la mesa
const FALLS_BACK = new Set([0, 2]);
// Lo que hay sobre la mesa, en metros: [qué, hacia la derecha de quien mira, hacia él, giro, sombra]
const CLUTTER = {
  cervezas: [
    ['botella', 0.52, 0.38, 0.4, 0.15],
    ['botella', 0.61, 0.25, -0.9, 0.15],
    ['botella', 0.48, 0.22, 2.2, 0.15],
    ['canchita', -0.05, -0.04, 0, 0.2],
  ],
  // El Bar uni: el bidón de turbo al medio, el balde de hielo y la tapa roja que alguien dejó
  turbo: [
    ['bidon', 0, 0, -0.5, 0.33],
    ['balde', 0.55, 0.3, 0.3, 0.2],
    ['tapa', 0.42, 0.43, 0, 0.12],
    ['canchita', 0.42, 0.14, 0, 0.2],
  ],
};
const lineOf = (seconds) => (seconds ? seconds / 1000 : 1);

export class GameScene {
  constructor({ parent, store, stage, onLoading = () => {} }) {
    this.store = store;
    this.stage = stage;
    this.onLoading = onLoading;
    this.parent = parent;
    // Celulares y equipos modestos: menos resolución y sin resplandor
    this.lite = matchMedia('(pointer: coarse)').matches || (navigator.hardwareConcurrency ?? 8) <= 4;
    this.calm = matchMedia('(prefers-reduced-motion: reduce)');

    const renderer = new WebGLRenderer({ antialias: this.lite, powerPreference: 'high-performance' });
    this.renderer = renderer;
    renderer.toneMapping = NeutralToneMapping;
    renderer.shadowMap.enabled = true;
    renderer.shadowMap.type = PCFShadowMap;
    renderer.shadowMap.autoUpdate = false;
    renderer.setClearColor(COLORS.fondo);
    this.maxRatio = Math.min(devicePixelRatio, this.lite ? 1.6 : 1.75);
    this.ratio = this.maxRatio;
    parent.append(renderer.domElement);

    this.scene = new Scene();
    this.rig = new CameraRig();
    this.tags = new NameTags(parent);
    this.dolls = new Map(); // id del jugador → { doll, seat, head }
    this.set = null;
    this.time = 0;
    this.last = null;
    this.lastShake = -10;
    this.povId = null;
    this.castKey = '';
    this.frames = { count: 0, time: 0 };

    this.addLights();
    this.ready = this.addTable();
    if (!this.lite) this.ready = Promise.all([this.ready, this.addGlow()]);

    store.subscribe(() => this.sync());
    store.onSignal((name) => name === 'cupShake' && this.onShake());
    stage.subscribe(() => this.resize());
    addEventListener('resize', () => this.resize());
    addEventListener('pointermove', (e) => {
      // El dedo tapa la mesa mientras toca botones: solo mira alrededor el mouse
      if (e.pointerType !== 'mouse') return;
      this.rig.pointer.x = (e.clientX / innerWidth) * 2 - 1;
      this.rig.pointer.y = (e.clientY / innerHeight) * 2 - 1;
    });
    this.sync();
    this.resize();
    renderer.setAnimationLoop((now) => this.frame(now / 1000));
  }

  // ---------- Montaje ----------

  addLights() {
    this.hemi = new HemisphereLight();
    this.spot = new SpotLight(0xffffff, 0, 6, 1.12, 0.7, 1.4);
    this.spot.position.set(0, 2.75, 0);
    this.spot.target.position.set(0, 0.6, 0);
    this.sun = new DirectionalLight();
    Object.assign(this.sun.shadow.camera, { left: -2, right: 2, top: 2, bottom: -2, near: 1, far: 9 });
    for (const light of [this.spot, this.sun]) {
      const size = this.lite ? 1024 : 2048;
      light.shadow.mapSize.set(size, size);
      light.shadow.radius = 5;
      light.shadow.normalBias = 0.012;
    }
    this.points = [0, 1, 2, 3].map(() => new PointLight(0xffffff, 0, 6, 1.6));
    this.scene.add(this.hemi, this.spot, this.spot.target, this.sun, this.sun.target, ...this.points);
  }

  async addTable() {
    const { scene } = await loadModel('objetos');
    // Dentro de un grupo: el compresor guarda en cada pieza su propio desplazamiento, y al colocarla
    // directo se lo pisábamos (las botellas quedaban medio hundidas en la mesa)
    const part = (name) => new Group().add(scene.getObjectByName(name).clone());
    const table = part('mesa').clone();
    table.traverse((o) => o.isMesh && Object.assign(o, { castShadow: true, receiveShadow: true }));
    this.stool = part('banco');
    this.props = new TableProps(part('cubilete'), part('dado'));
    this.drinks = new Drinks(part('botella'));
    this.contact = new ContactShadows(this.scene);
    // A la derecha de quien mira, donde no se sienta nadie: giran con él
    this.clutter = new Group();
    this.clutter.position.y = TABLE_Y;
    for (const [kind, things] of Object.entries(CLUTTER)) {
      const set = Object.assign(new Group(), { name: kind });
      for (const [name, x, z, turn, shade] of things) {
        const thing = part(name);
        thing.traverse((o) => o.isMesh && Object.assign(o, { castShadow: true, receiveShadow: true }));
        const placed = name === 'bidon' ? this.drinks.jug(thing) : thing;
        placed.position.set(x, 0, z);
        placed.rotation.y = turn;
        placed.userData.shade = shade;
        set.add(placed);
      }
      this.clutter.add(set);
    }
    const floor = new Mesh(new CircleGeometry(3, 40).rotateX(-Math.PI / 2), new ShadowMaterial({ opacity: 0.42 }));
    floor.position.y = 0.012;
    floor.receiveShadow = true;
    this.scene.add(table, floor, this.clutter, this.props.cup, ...this.props.dice);
    this.sync();
  }

  // Resplandor de los neones, solo en equipos que van sobrados
  async addGlow() {
    const [{ EffectComposer }, { RenderPass }, { UnrealBloomPass }, { OutputPass }, { FXAAPass }] = await Promise.all([
      import('three/addons/postprocessing/EffectComposer.js'),
      import('three/addons/postprocessing/RenderPass.js'),
      import('three/addons/postprocessing/UnrealBloomPass.js'),
      import('three/addons/postprocessing/OutputPass.js'),
      import('three/addons/postprocessing/FXAAPass.js'),
    ]);
    // Sin muestreo múltiple: en un gráfico integrado costaba 15 ms por cuadro. Los bordes los
    // suaviza el FXAA del final
    const target = new WebGLRenderTarget(1, 1, { type: HalfFloatType });
    const composer = new EffectComposer(this.renderer, target);
    this.bloom = new UnrealBloomPass(new Vector2(256, 256), 0.45, 0.55, 1.35);
    composer.addPass(new RenderPass(this.scene, this.rig.camera));
    composer.addPass(this.bloom);
    composer.addPass(new OutputPass());
    composer.addPass(new FXAAPass());
    this.composer = composer;
    this.resize();
  }

  async setScenario(name) {
    if (this.scenario === name) return;
    this.scenario = name;
    for (const set of this.clutter.children) set.visible = set.name === (name === 'bar' ? 'turbo' : 'cervezas');
    this.setLights(LIGHTS[name]);
    const file = this.lite ? `${name}-movil` : name;
    this.loading(1);
    try {
      const { scene } = await loadModel(file);
      if (this.scenario !== name) return; // cambió mientras bajaba
      this.dropSet();
      const { neon = { white: 0.35, glow: 2.4 } } = LIGHTS[name];
      scene.traverse((o) => {
        if (!o.isMesh) return;
        const kind = o.name.slice(name.length + 1);
        const { map } = o.material;
        o.material.dispose();
        if (kind === 'glow') whiten(o.geometry.attributes.color, neon.white);
        const baked = { side: DoubleSide, color: new Color().setScalar(LIGHTS[name].baked) };
        // `fino`: piezas menudas, con la luz horneada en los vértices en vez de en la textura
        if (kind === 'fino') o.material = new MeshBasicMaterial({ ...baked, vertexColors: true });
        else if (!kind) o.material = new MeshBasicMaterial({ ...baked, map });
        else if (kind === 'vidrio') o.material = new MeshBasicMaterial({ map: glassTexture(), transparent: true, depthWrite: false, side: DoubleSide });
        else o.material = new MeshBasicMaterial({ vertexColors: true, color: new Color().setScalar(kind === 'glow' ? (this.lite ? 1.15 : neon.glow) : 1), fog: false });
        o.matrixAutoUpdate = false;
        o.updateMatrix();
      });
      this.set = { scene, file };
      this.scene.add(scene);
      this.renderer.shadowMap.needsUpdate = true;
    } catch (error) {
      this.scenario = null; // sin escenario igual se juega: se reintenta en el próximo cambio
      console.error(error);
    } finally {
      this.loading(-1);
    }
  }

  setLights({ hemi, key, points }) {
    this.hemi.color.setHex(hemi[0]);
    this.hemi.groundColor.setHex(hemi[1]);
    this.hemi.intensity = hemi[2];
    for (const light of [this.spot, this.sun]) {
      const on = light === (key.spot ? this.spot : this.sun);
      light.visible = light.castShadow = on;
      light.color.setHex(key.color);
      light.intensity = key.power;
    }
    if (key.from) this.sun.position.set(...key.from);
    this.points.forEach((light, i) => {
      const [color, power, x, y, z] = points[i] ?? [0, 0, 0, 0, 0];
      light.visible = power > 0;
      light.color.setHex(color);
      light.intensity = power;
      light.position.set(x, y, z);
    });
  }

  dropSet() {
    if (!this.set) return;
    this.set.scene.removeFromParent();
    this.set.scene.traverse((o) => {
      if (!o.isMesh) return;
      o.geometry.dispose();
      o.material.map?.dispose();
      o.material.dispose();
    });
    forgetModel(this.set.file);
    this.set = null;
  }

  loading(change) {
    this.pending = (this.pending ?? 0) + change;
    this.onLoading(this.pending > 0);
  }

  // Sienta a los que juegan. Sin partida, los cuatro personajes esperan en la cantina
  cast(ids, characters, seats, key) {
    if (this.castKey === key) return;
    this.castKey = key;
    const old = this.dolls;
    this.dolls = new Map();
    ids.forEach((id, i) => {
      const reuse = old.get(id);
      const entry = reuse?.character === characters[i] ? reuse : { character: characters[i], group: new Group(), head: new Vector3() };
      old.delete(id);
      entry.id = id;
      entry.seat = seats[i];
      const { angle, radius } = seats[i];
      entry.group.position.set(Math.sin(angle) * radius, 0, Math.cos(angle) * radius);
      entry.group.rotation.y = angle + Math.PI;
      entry.head.copy(entry.group.position).setY(1.24);
      this.scene.add(entry.group);
      if (this.stool && !entry.stool) entry.group.add((entry.stool = this.stool.clone()));
      this.dolls.set(id, entry);
      if (!entry.requested) this.loadDoll(entry, ids.slice(0, i).filter((_, k) => characters[k] === characters[i]).length);
    });
    for (const { group, doll, drink } of old.values()) {
      doll?.dispose();
      drink?.group.removeFromParent();
      group.removeFromParent();
    }
    this.renderer.shadowMap.needsUpdate = true;
  }

  async loadDoll(entry, repeat) {
    entry.requested = true;
    const name = CHARACTER_MODELS[entry.character];
    this.loading(1);
    try {
      const gltf = await loadModel(name);
      if (this.dolls.get(entry.id) !== entry) return;
      entry.doll = new Doll(gltf, name, repeat);
      entry.group.add(entry.doll.root);
      this.sync(true);
    } catch (error) {
      entry.requested = false;
      console.error(error);
    } finally {
      this.loading(-1);
    }
  }

  // ---------- Estado de la partida → escena ----------

  sync(refresh = false) {
    if (!this.props) return;
    const snapshot = this.store.get();
    const { game } = snapshot;
    if (!game) {
      this.setScenario('cantina');
      this.povId = null;
      this.shot = { type: 'menu' };
      this.clutter.rotation.y = -1.3;
      const seats = seating(5, 0).slice(1).map((s) => ({ ...s, radius: 1.17 }));
      this.cast(['m0', 'm1', 'm2', 'm3'], [2, 0, 1, 3], seats, 'menu');
      this.dolls.forEach((entry) => this.dress(entry, false));
      this.props.place({ seat: { angle: 0.5, radius: 0.82 } }, { open: true, snap: true });
      this.props.showDice([2, 1], { angle: 0.5, radius: 0.82 });
      this.tags.sync(null);
      if (this.last?.game) this.rig.snap();
      this.last = snapshot;
      this.resize();
      return;
    }

    this.setScenario(LIGHTS[game.config.scenario] ? game.config.scenario : 'cantina');
    const before = this.last;
    const pov = pointOfView(snapshot, this.povId);
    const moved = pov !== this.povId || !before?.game;
    this.povId = pov;
    const ids = game.players.map((p) => p.id);
    const seats = seating(ids.length, ids.indexOf(pov));
    this.clutter.rotation.y = seats[ids.indexOf(pov)].angle;
    this.cast(ids, ids.map((_, i) => Math.max(0, characterIndexFor(i))), seats, `${pov}|${ids}`);

    const plan = stageDirections(snapshot);
    this.plan = plan;
    if (moved) this.fall = null;
    // Retomada, o recién sentado: lo destapado ya estaba destapado
    const settled = moved || refresh === true;
    for (const [id, entry] of this.dolls) {
      this.dress(entry, id === pov && !this.showsPov);
      if (entry.doll) this.act(entry, id, plan.roles[id], snapshot, before, settled);
    }

    const holder = this.dolls.get(plan.cupAt);
    this.props.place(holder, { suspense: snapshot.revealing, open: plan.open, snap: moved });
    if (plan.open) this.openedAt ??= before?.game ? this.time : -10;
    else this.openedAt = null;
    if (snapshot.revealing) this.revealAt ??= this.time;
    else this.revealAt = null;
    // Al tirar, los dados aparecen cuando el cubilete ya golpeó la mesa
    if (game.phase === PHASES.CALL && before?.game?.phase === PHASES.ROLL) this.rolledAt = this.time;

    this.syncTags();
    if (moved) this.rig.snap();
    this.last = snapshot;
    this.updateDice();
    this.resize();
  }

  // Quien mira no lleva cartel, salvo que la cámara haya salido de sus ojos
  syncTags() {
    const { game, playersBefore } = this.store.get();
    if (game) this.tags.sync(game, playersBefore ?? game.players, this.showsPov ? null : this.povId);
  }

  dress({ doll }, hideHead) {
    if (!doll) return;
    doll.hideHead(hideHead);
    doll.setSilhouette(getPreference('silhouettes') && !hideHead);
  }

  // La animación que toca cuando alguien cambia de papel
  act(entry, id, role, snapshot, before, quiet) {
    const { doll } = entry;
    const { game } = snapshot;
    const was = doll.role;
    const from = before?.game;
    if (role === 'out' && entry.outAt && !quiet) return; // todavía se está lamentando
    doll.setRole(role);
    const lastCall = game.round.calls.at(-1);
    const voice = (key) => lineOf(voiceDuration(entry.character, key));

    if (quiet) {
      // Recién sentado o recién cambiada la vista: directo a la pose, sin gestos
      doll.play({ idle: 'idle', think: 'think', peek: 'peekLoop', doubt: 'doubt', caught: 'caught', gloat: 'gloat', win: 'win', out: 'sleep' }[role], { fade: 0 });
      return;
    }
    const called = from && !game.round.result && game.round.calls.length > from.round.calls.length && lastCall?.playerId === id;
    if (called) {
      doll.play('call', { then: ['idle'] });
      doll.talk(voice(String(lastCall.value)));
      return;
    }
    // Creyó: sigue siendo su turno, ahora para tirar
    if (role === 'think' && from?.phase === PHASES.DECIDE && game.phase === PHASES.ROLL && from.currentPlayerId === id) {
      doll.play('believe', { then: ['think'] });
      doll.talk(voice('creo'));
      return;
    }
    if (role === was) return;
    // Quien desconfió levanta el cubilete con su propia mano, y recién después reacciona
    const lifts = this.plan.open && this.plan.cupAt === id && before?.revealing;
    const gesture = (name, options = {}) => (lifts ? doll.play('lift', { fade: 0.1, then: [name, ...(options.then ?? [])] }) : doll.play(name, options));
    const fallAt = this.time + LAMENT + (lifts ? LIFT_TIME : 0);
    switch (role) {
      case 'peek':
        doll.play('slam', { fade: 0.08, then: ['peek', 'peekLoop'] });
        break;
      case 'doubt':
        // En primera persona el brazo que señala taparía la vista
        doll.play(id === this.povId ? 'think' : 'doubt', { then: ['think'] });
        doll.talk(voice('desconfio'));
        break;
      case 'caught': {
        const out = game.players.find((p) => p.id === id)?.eliminated;
        gesture('caught');
        if (out) entry.outAt = fallAt;
        break;
      }
      case 'gloat':
        gesture('gloat', { then: ['idle'] });
        break;
      case 'out':
        // Quedó fuera en esta ronda: primero se lamenta y después se desploma
        doll.role = 'caught';
        gesture('caught');
        entry.outAt = fallAt;
        break;
      default:
        doll.play(role, { fade: 0.3 });
    }
    const line = roundVoice(game);
    if (line?.playerId === id && game.round.result && !snapshot.revealing) doll.talk(1.8);
  }

  onShake() {
    const holder = this.plan && this.dolls.get(this.plan.cupAt)?.doll;
    if (!holder || this.last?.game?.phase !== PHASES.ROLL) return;
    if (this.time - this.lastShake > SHAKE_HOLD * 2.5) holder.play('grab', { fade: 0.08, then: ['shake'] });
    else holder.play('shake');
    this.lastShake = this.time;
  }

  // ---------- Cámara ----------

  pickShot() {
    const snapshot = this.last;
    if (!snapshot?.game) return { type: 'menu' };
    const { game } = snapshot;
    const me = this.dolls.get(this.povId);
    const outside = me.doll?.role === 'out';
    // En el valle cuelgan banderines sobre la mesa: desde arriba se mira por debajo de ellos
    const base = { seat: me.seat, head: me.doll && me.head, count: game.players.length, outside, low: this.scenario === 'andino' };
    const { plan } = this;
    const focus = this.dolls.get(plan.focus);
    if (snapshot.revealing) return { ...base, type: 'suspense', cupSeat: this.dolls.get(plan.cupAt).seat, time: this.time - this.revealAt };
    const falling = this.fall && this.dolls.get(this.fall.id);
    const playing = game.currentPlayerId === this.povId && !game.round.result;
    if (falling && this.time - this.fall.at < FALL_SHOT && !playing) {
      return { ...base, type: 'fall', target: falling.seat, from: this.fall.from, floor: FALLS_BACK.has(falling.character), time: this.time - this.fall.at };
    }
    if (game.round.result) {
      const shown = plan.open ? this.time - this.openedAt : 99;
      if (shown < DICE_SHOT) return { ...base, type: 'reveal', cupSeat: this.dolls.get(plan.cupAt).seat };
      if (game.phase === PHASES.GAME_OVER) return { ...base, type: 'winner', target: this.dolls.get(game.winnerId).seat };
      // Si le pasó a quien mira, mira al otro que reacciona
      const other = plan.focus === this.povId ? [...this.dolls.values()].find((e) => e.id !== this.povId && plan.roles[e.id] !== 'idle' && plan.roles[e.id] !== 'out') : focus;
      if (other && other.id !== this.povId) return { ...base, type: 'face', target: other.head };
      return { ...base, type: outside ? 'spectate' : 'table' };
    }
    // Ya quedó fuera: mira cómo termina desde arriba, con su propio cuerpo a la vista
    if (outside) return { ...base, type: 'spectate' };
    if (game.phase === PHASES.CALL && plan.cupAt === this.povId && this.time - (this.rolledAt ?? -9) > 0.4) return { ...base, type: 'dice' };
    return { ...base, type: 'table', target: focus && focus.id !== this.povId ? focus.head : null };
  }

  resize() {
    const layout = this.stage.get();
    if (!layout) return;
    const inGame = Boolean(this.store.get().game);
    const W = innerWidth;
    const H = innerHeight;
    // En celular el panel de juego es opaco: no se gasta en dibujar detrás
    const canvas = { width: W, height: inGame && !layout.isDesktop ? layout.scene.y + layout.scene.height : H };
    const { scene } = layout;
    const zone = inGame
      ? layout.isDesktop
        ? { x: 0, y: 0, width: scene.x + scene.width, height: H }
        : { x: 0, y: scene.contentTop * 0.55, width: W, height: canvas.height - scene.contentTop * 0.55 }
      : layout.isDesktop
        ? { x: W * 0.36, y: 0, width: W * 0.64, height: H }
        : { x: 0, y: H * 0.24, width: W, height: H * 0.52 };
    const key = JSON.stringify([canvas, zone, this.ratio, Boolean(this.composer)]);
    if (key === this.sizeKey) return;
    this.sizeKey = key;
    this.canvas = canvas;
    this.tagTop = layout.isDesktop ? 0 : scene.contentTop;
    this.renderer.setPixelRatio(this.ratio);
    this.renderer.setSize(canvas.width, canvas.height);
    this.composer?.setPixelRatio(this.ratio);
    this.composer?.setSize(canvas.width, canvas.height);
    // El resplandor es borroso de por sí: a media resolución no se nota y cuesta la cuarta parte
    this.bloom?.setSize((canvas.width * this.ratio) / 2, (canvas.height * this.ratio) / 2);
    this.rig.resize(canvas, zone);
  }

  // ---------- Cuadro a cuadro ----------

  frame(now) {
    const dt = Math.max(0, Math.min(now - (this.now ?? now), 0.1));
    this.now = now;
    this.time += dt;
    if (!this.props || !this.canvas) return;
    // Detrás de la pantalla de pase no se ve nada: ni se dibuja
    if (this.last?.game && needsPassScreen(this.last)) return;

    const { game } = this.last ?? {};
    const quiet = this.time - this.lastShake;
    const holder = game?.phase === PHASES.ROLL && this.dolls.get(this.plan.cupAt)?.doll;
    // Dejó de sacudir: el cubilete se queda en alto y, si no tira, vuelve a la mesa
    if (holder && holder.currentName === 'shake') {
      holder.current.timeScale = quiet > SHAKE_HOLD ? 0 : 1;
      if (quiet > 1.6) holder.play('think', { fade: 0.35 });
    }

    let moved = false;
    for (const entry of this.dolls.values()) {
      const { doll } = entry;
      if (!doll) continue;
      if (entry.outAt && this.time > entry.outAt) {
        entry.outAt = null;
        if (this.last?.game?.players.find((p) => p.id === entry.id)?.eliminated) {
          doll.setRole('out');
          doll.play('out', { fade: 0.25, then: ['sleep'] });
          const others = [...this.dolls.values()].filter((e) => e !== entry).map((e) => e.seat);
          this.fall = { id: entry.id, at: this.time, from: fallView(entry.seat, others) };
        }
      }
      doll.lookTarget = this.gazeOf(entry);
      if (doll.update(dt)) {
        moved = true;
        entry.group.updateMatrixWorld(true);
      }
      const head = doll.bones.head?.bone;
      if (head) entry.head.lerp(HEAD.setFromMatrixPosition(head.matrixWorld), 1 - Math.exp(-dt * 7));
    }
    this.props.update(dt);
    const people = [...this.dolls.values()];
    people.forEach((entry, i) => this.drinks.serve(entry, people.length <= MAX_GLASSES ? drinkFor(this.scenario, i) : null));
    this.drinks.update(dt, people, (id) => id !== this.povId && id !== game?.currentPlayerId);
    this.groundShadows(people);

    if (game) this.updateDice();

    const shot = this.pickShot();
    // Fuera de los ojos de quien mira (ganó, se cayó o ya no juega) se le ve entero. Entrar y
    // salir de ahí, o de una caída, es un corte: un paseo de cámara atravesaría a la gente
    const showsPov = ['fall', 'spectate', 'winner'].includes(shot.type) || Boolean(shot.outside);
    if (showsPov !== Boolean(this.showsPov)) {
      this.showsPov = showsPov;
      this.dress(this.dolls.get(this.povId) ?? {}, !showsPov);
      this.syncTags();
      this.rig.snap();
    }
    if ((shot.type === 'fall') !== (this.shotType === 'fall')) this.rig.snap();
    this.shotType = shot.type;
    const calm = this.calm.matches || getPreference('calm');
    if (!getPreference('mouseLook')) this.rig.pointer.x = this.rig.pointer.y = 0;
    this.rig.update(dt, this.time, shot, calm);
    this.renderer.toneMappingExposure = getPreference('brightness');
    if (moved) this.renderer.shadowMap.needsUpdate = true;
    if (this.composer) this.composer.render(dt);
    else this.renderer.render(this.scene, this.rig.camera);

    const hidden = shot.type === 'reveal' || shot.type === 'winner' || shot.type === 'dice' || shot.type === 'fall';
    // Desde arriba, con mucha gente, los carteles se encimarían: solo a quien le toca y quien mira
    const crowded = shot.type === 'spectate' && people.length > MAX_GLASSES;
    for (const { id, head } of people) {
      const skip = crowded && id !== game.currentPlayerId && id !== this.povId;
      this.tags.place(id, head, this.rig.camera, this.canvas, this.tagTop, hidden || skip);
    }
    this.adapt(dt);
  }

  // La mancha oscura donde cada cosa toca la mesa o el piso
  groundShadows(people) {
    const { contact, props } = this;
    contact.begin();
    if (props.cup.visible) contact.add(props.cup.position, 0.22);
    for (const die of props.dice) if (die.visible) contact.add(SPOT.copy(die.position).setY(TABLE_Y), 0.075);
    const things = this.clutter.children.find((set) => set.visible)?.children ?? [];
    for (const thing of things) contact.add(thing.getWorldPosition(SPOT), thing.userData.shade);
    for (const { drink, group } of people) {
      if (drink) contact.add(drink.cup.position, 0.125);
      contact.add(SPOT.copy(group.position), 0.75, { y: 0.013, strength: 0.8 });
    }
    contact.end();
  }

  // Se llama también apenas cambia el estado, sin esperar al cuadro siguiente: nadie debe
  // alcanzar a ver los dados que ya no le tocan
  updateDice() {
    const { game } = this.last;
    const own = game.phase === PHASES.CALL;
    const landed = !own || this.time - (this.rolledAt ?? -9) > 0.45;
    const visible = landed && viewerCanSeeDice(this.last);
    this.props.showDice(visible ? game.round.dice : null, this.dolls.get(this.plan.cupAt).seat, own ? 0.034 : 0);
  }

  // A quién mira cada muñeco: a quien juega; quien juega, al cubilete o a quien le cantó
  gazeOf(entry) {
    if (!this.last?.game) return this.time % 9 < 5 ? this.rig.camera.position : TABLE_CENTER;
    const { plan } = this;
    if (entry.doll.role === 'peek') return null;
    const target = entry.id === plan.focus ? (this.last.game.round.calls.at(-1)?.playerId ?? null) : plan.focus;
    if (target == null || target === entry.id) return this.props.cup.position;
    // A quien mira la pantalla se le mira a los ojos
    return target === this.povId ? this.rig.camera.position : this.dolls.get(target)?.head;
  }

  // Si el equipo no llega, baja la resolución de a poco en vez de ir a tirones
  adapt(dt) {
    const f = this.frames;
    f.count++;
    f.time += dt;
    if (f.count < 90) return;
    const ms = (f.time / f.count) * 1000;
    f.count = f.time = 0;
    this.frameMs = ms;
    // Más de 120 ms no es un equipo lento: es la pestaña en segundo plano
    if (this.pending || ms > 120 || ms < 22) return;
    if (this.ratio > 1) this.ratio = Math.max(1, this.ratio * 0.85);
    else if (this.composer) {
      this.composer.dispose();
      this.composer = this.bloom = null;
    } else if (this.ratio > 0.75) this.ratio *= 0.9;
    else return;
    this.resize();
  }
}

// Un tubo de neón se ve casi blanco por dentro: el color lo pone el resplandor de alrededor
function whiten(colors, white) {
  for (let i = 0; i < colors.count; i++) {
    colors.setXYZ(i, ...[colors.getX(i), colors.getY(i), colors.getZ(i)].map((c) => white + c * (1 - white)));
  }
}

// Un paño de ventana: apenas azulado, con los destellos en diagonal que lo delatan como vidrio
function glassTexture() {
  const canvas = Object.assign(document.createElement('canvas'), { width: 64, height: 128 });
  const c = canvas.getContext('2d');
  c.fillStyle = 'rgba(150, 190, 220, 0.07)';
  c.fillRect(0, 0, 64, 128);
  c.rotate(-0.9);
  for (const [y, h, alpha] of [[52, 13, 0.09], [70, 4, 0.07], [104, 7, 0.06]]) {
    c.fillStyle = `rgba(225, 238, 255, ${alpha})`;
    c.fillRect(-120, y, 260, h);
  }
  return new CanvasTexture(canvas);
}

const HEAD = new Vector3();
const SPOT = new Vector3();
