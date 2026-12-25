# Cómo está armado

La idea central: **el motor de reglas no sabe que existe el 3D**. Recibe un estado y una jugada, y devuelve el estado nuevo. Por eso el mismo motor sirve en el juego 2D, en este y en el servidor.

```
Botones (src/ui) ── jugada ──▶ gameStore (src/app) ──▶ motor (src/engine)
                                   │   ▲
                        estado ────┤   └── bots, o el servidor si es en línea
                                   ▼
                   escena 3D (src/scenes) y sonidos
```

## Carpetas

| Carpeta | Contenido |
| --- | --- |
| `src/engine/` | reglas, modos, variantes y bots; código puro, con pruebas |
| `src/app/` | une todo: partida en curso, sonido, preferencias, conexión en línea |
| `src/ui/` | menús, botones, Configuración y el panel de Opciones |
| `src/scenes/` | la escena en Three.js |
| `src/i18n/es.json` | todos los textos que se ven |
| `src/assets/` | modelos comprimidos, sonidos, voces e imágenes |
| `server/` | salas en línea; también sirve el juego compilado |
| `blender/` | los scripts que fabrican los modelos |
| `recursos/` | texturas originales, modelos sin comprimir y créditos |
| `herramientas/` | el compresor de modelos |

## La escena, por dentro

- `GameScene.js` carga todo y lo mueve cuadro a cuadro.
- `table/director.js` decide qué hace cada personaje según la partida (sacude, espía, canta, desconfía) y a dónde mira la cámara.
- `table/Doll.js` es un personaje; `TableProps.js`, el cubilete y los dados; `Drinks.js`, los vasos, la frutillada y el bidón de turbo; `CameraRig.js`, los planos de cámara.

## Dónde cambiar cosas comunes

| Quiero cambiar | Archivo |
| --- | --- |
| Un texto | `src/i18n/es.json` |
| El volumen de fábrica u otra preferencia | `src/app/preferences.js` |
| El volumen de un sonido suelto | tabla `SFX` de `src/app/audio.js` |
| Quién toma qué, colores y medidas de los vasos | `DRINKS` y `drinkFor` en `src/scenes/table/Drinks.js` |
| Qué hay sobre la mesa | `CLUTTER` en `src/scenes/GameScene.js` |
| Luces de cada escenario sobre los personajes | `LIGHTS` en `src/scenes/GameScene.js` |
| Colores y tipografía de los menús | `src/ui/styles.css` |

## En línea

El servidor guarda la partida y le manda a cada celular solo lo que esa persona puede ver: los dados ajenos nunca viajan. Si alguien se desconecta, se le guarda el sitio 60 segundos y después juega un bot por esa persona hasta que vuelva.
