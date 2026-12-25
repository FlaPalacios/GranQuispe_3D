---
name: escena-3d-quispe
description: Cómo está armada la escena Three.js de Gran Quispe 3D (muñecos, cubilete, cámara, luces, rendimiento). Usar al tocar cualquier archivo de src/scenes/.
---

# Escena 3D de Gran Quispe

## Quién decide qué

- `table/director.js` es puro y tiene tests: del estado de la partida saca el papel de cada jugador, dónde está el cubilete y a quién se mira. Un comportamiento nuevo empieza aquí.
- `GameScene.js` lo ejecuta: carga, luces, animaciones, plano de cámara y calidad.
- `Doll.js` un personaje; `TableProps.js` cubilete y dados; `CameraRig.js` los planos; `NameTags.js` los nombres en HTML.

## Reglas que no se rompen

- **Los dados solo existen en la escena si `viewerCanSeeDice` lo permite.** `updateDice` se llama también en `sync`, sin esperar al cuadro siguiente.
- La escena lee el estado y nunca lo cambia. La geometría de pantalla sale de `shared/layout.js`.
- El muñeco de quien mira no tiene cabeza, salvo cuando gana y la cámara sale de sus ojos.
- Medidas: mesa a 0,74 m; Blender +Y es -Z en Three.

## Rendimiento

- El escenario trae la luz horneada y se dibuja sin iluminar. Solo muñecos, cubilete y dados reciben luz real.
- Los muñecos se animan a 24 cuadros (aire de stop motion) y la sombra se recalcula solo entonces.
- Nada de MSAA en el `EffectComposer`: costaba 15 ms por cuadro en un gráfico integrado. Los bordes los suaviza FXAA.
- `adapt` baja la resolución, después quita el resplandor. El celular usa los escenarios `-movil` y nunca resplandor.
- Para medir: `gl.readPixels` después de `__scene.frame()`. Contar cuadros miente si la pestaña está oculta.

## Probar

`npm run dev` y en la consola `__store` (partida) y `__scene`. Revisar 1440x900 y 375x812, con 2, 4 y 8 jugadores y en los tres escenarios.
