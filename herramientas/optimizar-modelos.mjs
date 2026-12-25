// Pasa los GLB que exporta Blender (recursos/modelos) a la versión liviana que usa el juego
// (src/assets/modelos): geometría comprimida con meshopt y texturas en WebP.
//   npm run modelos            todos
//   npm run modelos cantina    solo ese
import { execFile } from 'node:child_process';
import { mkdirSync, readdirSync, statSync } from 'node:fs';
import { basename, join } from 'node:path';
import { fileURLToPath } from 'node:url';
import { promisify } from 'node:util';

const root = fileURLToPath(new URL('..', import.meta.url));
const from = join(root, 'recursos/modelos');
const to = join(root, 'src/assets/modelos');
const cli = join(root, 'node_modules/@gltf-transform/cli/bin/cli.js');
const SCENARIOS = ['cantina', 'bar', 'andino'];
const only = process.argv.slice(2);
const run = promisify(execFile);
mkdirSync(to, { recursive: true });

async function optimize(name, size, suffix = '') {
  const out = join(to, `${name}${suffix}.glb`);
  // Sin unir ni simplificar: el código busca las mallas y los huesos por su nombre
  const keep = ['flatten', 'join', 'instance', 'palette', 'simplify'].flatMap((o) => [`--${o}`, 'false']);
  await run(process.execPath, [cli, 'optimize', join(from, `${name}.glb`), out, '--compress', 'meshopt', '--texture-compress', 'webp', '--texture-size', String(size), ...keep]);
  console.log(`${name}${suffix}: ${(statSync(join(from, `${name}.glb`)).size / 1e6).toFixed(1)} MB -> ${(statSync(out).size / 1e6).toFixed(2)} MB`);
}

const names = readdirSync(from).map((f) => basename(f, '.glb')).filter((n) => !only.length || only.includes(n));
await Promise.all(
  names.flatMap((n) => (SCENARIOS.includes(n) ? [optimize(n, 4096), optimize(n, 2048, '-movil')] : [optimize(n, n === 'objetos' ? 2048 : 1024)])),
);
