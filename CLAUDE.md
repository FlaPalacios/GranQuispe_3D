# Gran Quispe 3D

El Gran Quispe (juego de dados y faroleo cusqueño) en 3D para el navegador. Nace de `../GranQuispe-Game`, la versión 2D: mismas reglas, modos, variantes, bots, sonidos y modo en línea. **Las reglas del juego y sus decisiones están en el `CLAUDE.md` de ese proyecto**; no se inventan reglas aquí. Esa carpeta es solo de consulta: no se modifica, y su `recursos-fv/ignorar/` no se abre nunca.

Responder y comentar en español; nombres del código en inglés; textos visibles solo en `src/i18n/es.json`.

## Comandos

```bash
npm run dev      # desarrollo
npm test         # motor, app, servidor y director de escena
npm run build    # producción en dist/
npm run online   # compila y levanta juego + salas en el puerto 3000
npm run modelos  # comprime recursos/modelos hacia src/assets/modelos
```

## Qué es igual al 2D y qué es nuevo

- Copiado: `src/engine`, `src/storage`, `server` y casi todo `src/app` y `src/ui`. Una corrección de reglas hay que llevarla a los dos proyectos.
- Nuevo: `src/scenes` (Three.js en vez de Phaser), `blender/` (scripts que generan los modelos) y `herramientas/`.
- `recursos/modelos` guarda los modelos sin comprimir y `recursos/creditos.md` el origen de cada cosa.

## Decisiones propias del 3D

- Se juega en primera persona, con las manos propias a la vista y los rivales alrededor. Si gana quien mira, la cámara sale de sus ojos.
- Los personajes están en los tres escenarios (en el 2D, solo en la cantina).
- El menú es la misma mesa vista desde fuera. La interfaz sigue siendo HTML.
- Quien queda fuera se desploma y sus ojos pasan a ser botones.

## Skills

`codigo-limpio-quispe` para cualquier código, `escena-3d-quispe` para `src/scenes/` y `modelado-blender-quispe` para los modelos.
