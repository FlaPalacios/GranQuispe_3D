---
name: modelado-blender-quispe
description: Cómo se generan los modelos 3D de Gran Quispe 3D con scripts de Blender (personajes, animaciones, objetos, escenarios) y cómo llevarlos al juego. Usar al cambiar blender/, un .glb o el aspecto de algo 3D.
---

# Modelos de Gran Quispe 3D

Los modelos no se editan a mano: salen de los scripts de `blender/`. Blender corre en segundo plano, sin abrir su ventana.

| Script | Hace |
| --- | --- |
| `personajes.py`, `cuerpo.py` | los cuatro personajes |
| `rig.py` | esqueleto, pesos y animaciones |
| `objetos.py` | cubilete, dados y utilería |
| `escenarios.py` | cantina, bar y valle, con luz horneada |
| `logo.py` | el logo de la portada (imagen, no modelo) |
| `texturas.py`, `materiales.py`, `lib.py` | texturas pintadas, materiales y utilidades |

```bash
BL="/c/Program Files/Blender Foundation/Blender 5.2/blender.exe"
cd blender
"$BL" -b --factory-startup --python personajes.py -- <1-4> <carpeta temporal> [anima]
"$BL" -b --factory-startup --python objetos.py -- <carpeta temporal> [vista]
"$BL" -b --factory-startup --python escenarios.py -- <cantina|bar|andino> <carpeta temporal> [vista]
"$BL" -b --factory-startup --python logo.py -- <carpeta temporal> [ancho] [muestras]   # después de objetos.py
cd .. && npm run modelos [nombres]   # recursos/modelos -> src/assets/modelos, comprimidos
```

`anima` rehace solo las animaciones (unos 4 min los cuatro en paralelo). `vista` saca una lámina en un minuto sin hornear: usarla siempre antes del horneado, que tarda de 7 a 10 min por escenario.

## Estilo

Muñeco de stop motion con aire de Coraline: cabeza grande, cuello y brazos flacos, nariz marcada, costuras y tela a la vista, decorado algo torcido. Luz cálida de lámpara contra neón. Marcas inventadas, salvo la cerveza Cusqueña de la mesa, que pidió Flavio: su etiqueta está sola en un bloque de `texturas.py`, para cambiarla fácil.

## Tropiezos conocidos

- Un escenario se exporta siempre rehorneado: el desplegado de UV cambia en cada corrida y la textura vieja queda corrida.
- `anima` reabre el `.blend` guardado en la carpeta temporal: si cambió el cuerpo, hay que correr antes la versión completa.
- En `anima` se imprime cuánto se estira cada brazo y cuánto se hunde la palma: palma por debajo de -10 mm es una mano atravesando algo.
- Colores por vértice entre 0 y 1 (`paint` los recorta): más altos se rompen al comprimir.
- Al espiar, la boca del cubilete mira hacia quien juega, no hacia los rivales.
