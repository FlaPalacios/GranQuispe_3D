// Carga de modelos 3D. Cada archivo se baja una sola vez y solo cuando hace falta: el escenario
// de la partida y los personajes que juegan.
import { GLTFLoader } from 'three/addons/loaders/GLTFLoader.js';
import { MeshoptDecoder } from 'three/addons/libs/meshopt_decoder.module.js';

const files = import.meta.glob('../../assets/modelos/*.glb', { eager: true, query: '?url', import: 'default' });
const loader = new GLTFLoader().setMeshoptDecoder(MeshoptDecoder);
const cache = new Map();

export const CHARACTER_MODELS = ['alancito', 'buricia', 'cucho', 'dago'];

export function loadModel(name) {
  if (!cache.has(name)) {
    const url = files[`../../assets/modelos/${name}.glb`];
    const pending = url ? loader.loadAsync(url) : Promise.reject(new Error(`No existe el modelo ${name}`));
    // Si se cortó la conexión, el próximo intento vuelve a pedirlo
    pending.catch(() => cache.delete(name));
    cache.set(name, pending);
  }
  return cache.get(name);
}

// El escenario anterior se suelta: su textura es, de lejos, lo que más memoria ocupa
export function forgetModel(name) {
  cache.delete(name);
}
