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
- Quien queda fuera se cae borracho dormido y se ve en tercera persona. Unos se van de espaldas y otros se desploman sobre la mesa (`FALLS_BACK` en `GameScene.js`). Si es quien mira, sigue la partida desde arriba, con su propio cuerpo a la vista.
- Pedido de Flavio: en la cantina y el valle unos toman cerveza Cusqueña y otros frutillada en vaso caporal; en el Bar uni (clave interna `bar`) todos toman turbo y el bidón va al centro de la mesa. Quien no juega a veces toma o se sirve. Con más de 5 jugadores no hay vasos: chocarían con el cubilete del vecino.

- Escenarios (pedido de Flavio): el valle es una casa de campo del Valle Sagrado con el cerro detrás (-X en Blender), la pampa de cultivos al otro lado y las cordilleras muy lejos. El Bar uni copia el plano de uno real: segundo piso, barra pegada a los baños y ventanales a la calle.
- Los personajes se modelan sentados a propósito: nunca se paran y las animaciones están calculadas sobre esa pose. De los nuevos se piden los bocetos en pose A.

## Publicación

`wrangler.jsonc` publica `dist/` en Cloudflare, sin servidor: ahí "Jugar en línea" avisa que no hay conexión. `render.yaml` publica juego y salas juntos en Render. `SITE_URL` al compilar pone la dirección en la vista previa del enlace; el dominio previsto es granquispe.com.

## Interfaz

Estilo Liar's Bar: letras sueltas sobre la escena, sin cajas crema, bordes negros ni píldoras.

- Bebas Neue para títulos y botones, Barlow Condensed para el texto. Se cambian en `--font-display` y `--font-ui` de `src/ui/styles.css` y en el enlace de `index.html`.
- Color de brasa (`--color-acento`) para lo que toca tocar; el botón principal es un brochazo rojo a naranja (`--brocha`). Títulos con línea fina.
- `OptionsMenu.js` (engranaje o Esc, en cualquier pantalla): volumen de efectos y de música, silencio, brillo, menos movimiento, texto más grande y salir de la partida. Los mismos controles (`optionRows`) están en Configuración, con las variantes. Al lado del engranaje, un botón apaga la música de un toque.
- Teclas en PC: un botón con `data-key` responde a esa tecla (`app.js`) y la enseña con `keycap`. Con pantalla táctil no se muestran.

## Documentos

`assets_fv/Docs` explica el proyecto para Flavio (de qué trata, tecnologías, arte, cómo correrlo): al cambiar algo grande, ponerlo al día. El resto de `assets_fv` son sus referencias y no se sube: hay fotos con personas.

## Skills

`codigo-limpio-quispe` para cualquier código, `escena-3d-quispe` para `src/scenes/` y `modelado-blender-quispe` para los modelos.
