# Créditos de assets

## Modelos 3D

Todo lo 3D (`src/assets/modelos/*.glb`) está modelado, pintado y animado por código en Blender
con los scripts de `blender/`, tomando como referencia los dibujos de Flavio del juego 2D. No se usó
ningún modelo, textura ni generador externo. Las marcas de letreros y ropa son inventadas.
La cerveza de la mesa lleva el nombre Cusqueña (marca de Backus) con una etiqueta dibujada por código,
no la original: cambiarla por una inventada antes de aceptar donaciones.
Los avatares `images/cantina/cantina-avatar-1..4.webp` son capturas de esos mismos personajes.
Los mantos (`manto-*.png`) están dibujados por código a partir de fotos de tejidos cusqueños y de un manto Paracas; no son copias.
El cuadro del Bar uni (`cuadro-raaa.png`) es un dibujo que pasó Flavio. Las placas y letreros de ese bar, y los de la calle que se ve por sus ventanas (`fachada-*.png`), son inventados.
Algunas texturas de `recursos/texturas/` (ventana del Cusco, afiches) salen de los fondos de Flavio.

Lo que sigue viene del juego 2D. Las rutas `recursos-fv/` y `scripts/` son de `GranQuispe-Game`.

## Gráficos

| Archivo | Origen | Licencia |
| --- | --- | --- |
| `images/shared/logo.webp` | Logo en 3D renderizado con `blender/logo.py`, a partir del logo dibujado de Flavio | Propio |
| `images/shared/reaccion-*.webp` | Hoja de stickers generada por Flavio (`recursos-fv/graficos/reacciones/reacciones-hoja.png`), recortada con `recortar-reacciones.py` | Propio |
| `images/shared/banner.webp` | Generado por Flavio (`recursos-fv/graficos/escenarios/banner - Dados andina bajo luz de cantina.png`), escalado a 1600 px | Propio |
| `images/shared/icono.png`, `icono-apple.png` | El cubilete del logo, con `recortar-logo.py` | Propio |

Los PNG originales de los personajes, avatares y objetos están en `recursos-fv/graficos/png-originales/`. En `src/assets/` se usan en WebP: pesan 307 KB en vez de 2 MB, sin diferencia visible.

## Sonidos

Quitados del juego por pedido de Flavio (los archivos están en `recursos-fv/papelera/sonidos-quitados/`): `sfx-destapar`, `sfx-gana-partida`, la risa de la Cholada (el nombre `sfx-cholada` ahora lo lleva el pedo) y las tres risas. Sus filas siguen abajo como registro.

Todos en `src/assets/audio/`, en OGG y MP3, normalizados de volumen.

| Archivo | Origen | Licencia |
| --- | --- | --- |
| `sfx-agitar-cubilete` | Kenney, "Casino Audio" 1.1: `dice-shake-1` | CC0 |
| `sfx-golpe-cubilete` | Kenney, "Impact Sounds": `impactWood_heavy_000` | CC0 |
| `sfx-destapar` | Kenney, "Casino Audio" 1.1: `dice-grab-1` | CC0 |
| `sfx-cholada` | Sintetizado por Claude (trombón triste de 4 notas) | Propio |
| `sfx-boton` | Kenney, "Impact Sounds": `impactWood_light_001` | CC0 |
| `sfx-creo` | BigSoundBank 1323 (choque de vasos) | CC0 |
| `sfx-empezar` | Grabado por Flavio: "sonido cerveza empezar juego" | Propio |
| `sfx-destapar` | Grabado por Flavio: "Sonido revelar dadoss" | Propio |
| `sfx-cholada` | Grabado por Flavio: "Risa Cholada" | Propio |
| `sfx-risa-hombre`, `sfx-risa-hombre-2`, `sfx-risa-abuela` | Grabadas por Flavio: las tres risas de "Descubierto" | Propio |
| `sfx-cerveza-ganar` | Grabado por Flavio: "Sonido Cerveza ganar" | Propio |
| `sfx-gana-partida` | Grabado por Flavio: "Sonido de Ganar" | Propio |
| `sfx-eliminado` | Grabado por Flavio: "Sonido de Perder" | Propio |
| `sfx-mentiste-mal`, `sfx-te-equivocaste`, `sfx-te-equivocaste-golpe`, `sfx-cholada` (el pedo), `sfx-perder-vida`, `sfx-tomaaas` | Conseguidos por Flavio (2026-11-26); varios son audios de memes sacados de videos | Sin confirmar: revisar antes de publicar o aceptar donaciones |

Kenney (www.kenney.nl) no exige crédito, pero lo agradece: se puede nombrar en la pantalla de créditos.

Los de Kenney y BigSoundBank conservan su OGG original (no se recodifica para no perder
calidad) y su MP3 se sacó de ahí. Los de Flavio salen de `recursos-fv/sonidos/efectos-grabados/` con
`recursos-fv/scripts/convertir-sonidos.py`, que los normaliza y genera el OGG (Opus) y el MP3.
Cuál suena más fuerte que cuál se ajusta en la tabla `SFX` de `src/app/audio.js`, no en el archivo.
Los del final de ronda (desde "mentiste mal" hasta "tomaaas") salen de la misma carpeta con
`recursos-fv/scripts/convertir-momentos.py`, que los recorta y los nivela en sonoridad (LUFS).

Los que fueron reemplazados quedan en `recursos-fv/papelera/sonidos-alternativos/` (destapar, cholada,
descubierto, pierde-ronda, eliminado y gana-partida, todos con sufijo `-A`), y las otras opciones que no
llegaron a entrar (`sonidos-candidatos/`) se borraron; siguen en el historial de git.

## Voces

En `src/assets/audio/voces/`, en OGG (Opus) y MP3, una por jugada o frase. Hechas por Flavio
con ElevenLabs (una voz diseñada por personaje) y cortadas con `recursos-fv/scripts/cortar-voces.py`
desde `recursos-fv/sonidos/voces/`. Licencia según el plan de ElevenLabs: revisar antes de
publicar o aceptar donaciones.

| Personaje | Archivos |
| --- | --- |
| 1 Alancito | `voz-1-*`: las 21 jugadas y las 7 frases |
| 2 Doña Buricia | `voz-2-*`: las 21 jugadas y las 7 frases |
| 3 Don Cucho | `voz-3-*`: las 21 jugadas y 6 frases (sin la de quedar fuera) |
| 4 Don Dago | `voz-4-*`: las 21 jugadas y las 7 frases |

## Música

En `src/assets/audio/`, en OGG (Opus) y MP3. Salen de `recursos-fv/sonidos/musica/` con
`recursos-fv/scripts/convertir-musica.sh`, que les recorta el silencio del principio y del final
para que el bucle no tenga hueco. El volumen de cada pista va en la tabla `MUSIC` de `src/app/audio.js`.

| Archivo | Origen | Licencia |
| --- | --- | --- |
| `musica-menu` | "Cantina de Noche", hecha por Flavio con Suno (70 bpm) | Según el plan de Suno con que se generó: revisar antes de publicar o aceptar donaciones |
| `musica-partida` | Hecha por Flavio con ElevenLabs Music (70 bpm) | Según el plan de ElevenLabs: revisar antes de publicar o aceptar donaciones |
| `musica-ganador` | "granqsuipeganador": versión corta de la cumbia del ganador, con arreglos de Flavio en FL Studio 21 | Según la herramienta con que se generó la cumbia original: revisar antes de publicar o aceptar donaciones |

## Íconos de sonido y música

`icono-sonido`, `icono-sonido-off`, `icono-musica` e `icono-musica-off` en `src/assets/images/shared/`, hechos por Flavio con IA de imágenes (lámina en `recursos-fv/graficos/iconos/sonido-musica.png`, recortada con `recursos-fv/scripts/recortar-iconos-sonido.py`). Propios.

## Íconos de contacto

`images/shared/icono-gmail.webp` e `icono-instagram.webp`: los íconos blancos que pasó Flavio (`recursos-fv/graficos/iconos/`), recortados y reducidos a 96 px.
