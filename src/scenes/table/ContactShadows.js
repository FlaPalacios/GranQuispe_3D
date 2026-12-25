// Sombras de contacto: una mancha suave bajo cada cosa apoyada. Es una sola textura en planos
// sueltos, así que no cuesta casi nada, y es lo que hace que un vaso no parezca flotar.
import { CanvasTexture, Mesh, MeshBasicMaterial, PlaneGeometry } from 'three';
import { TABLE_Y } from './TableProps.js';

const FADE_HEIGHT = 0.16; // levantada a esta altura, la sombra ya no está

export class ContactShadows {
  constructor(scene) {
    this.scene = scene;
    this.geometry = new PlaneGeometry(1, 1).rotateX(-Math.PI / 2);
    const canvas = Object.assign(document.createElement('canvas'), { width: 64, height: 64 });
    const paint = canvas.getContext('2d');
    const fade = paint.createRadialGradient(32, 32, 4, 32, 32, 32);
    fade.addColorStop(0, 'rgba(8,4,2,.85)');
    fade.addColorStop(0.45, 'rgba(8,4,2,.5)');
    fade.addColorStop(1, 'rgba(8,4,2,0)');
    paint.fillStyle = fade;
    paint.fillRect(0, 0, 64, 64);
    this.map = new CanvasTexture(canvas);
    this.pool = [];
    this.used = 0;
  }

  begin() {
    this.used = 0;
  }

  /** Una mancha de `size` metros bajo un punto. `y`: la superficie donde cae. */
  add(position, size, { strength = 1, y = TABLE_Y } = {}) {
    const lifted = Math.max(0, position.y - y);
    if (lifted > FADE_HEIGHT) return;
    let blob = this.pool[this.used];
    if (!blob) {
      blob = new Mesh(this.geometry, new MeshBasicMaterial({ map: this.map, transparent: true, depthWrite: false, polygonOffset: true, polygonOffsetFactor: -2 }));
      blob.renderOrder = 1;
      this.pool.push(blob);
      this.scene.add(blob);
    }
    this.used++;
    blob.visible = true;
    blob.position.set(position.x, y + 0.0012, position.z);
    blob.scale.setScalar(size * (1 + lifted * 3));
    blob.material.opacity = strength * (1 - lifted / FADE_HEIGHT);
  }

  end() {
    for (let i = this.used; i < this.pool.length; i++) this.pool[i].visible = false;
  }
}
