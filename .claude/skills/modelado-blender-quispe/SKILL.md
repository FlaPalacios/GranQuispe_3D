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
| `detalles.py` | la utilería de los escenarios (ristras, vasos, teteras, quinua...): cada función recibe el `Set` y dónde va |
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

`ver.py` arma en `recursos/blend/` un `.blend` por modelo, con texturas, para que Flavio los abra. Si él corrigió algo a mano en `recursos/modelos/*.glb`, volver a correr el script lo pisa: preguntar antes.

## Estilo

Muñeco de stop motion con aire de Coraline: cabeza grande, cuello y brazos flacos, nariz marcada, costuras y tela a la vista, decorado algo torcido. Luz cálida de lámpara contra neón. Marcas inventadas, salvo la cerveza Cusqueña de la mesa, que pidió Flavio: su etiqueta está sola en un bloque de `texturas.py`, para cambiarla fácil.

## Tropiezos conocidos

- Un escenario se exporta siempre rehorneado: el desplegado de UV cambia en cada corrida y la textura vieja queda corrida.
- `anima` reabre el `.blend` guardado en la carpeta temporal: si cambió el cuerpo, hay que correr antes la versión completa.
- En `anima` se imprime cuánto se estira cada brazo y cuánto se hunde la palma: palma por debajo de -10 mm es una mano atravesando algo.
- La misma línea trae `objetos`: milímetros entre cubilete, vaso o botella y la mesa. Negativo es que la atraviesa.
- Los canales con `away` son los de animaciones donde el cubilete no está enfrente: sin eso los dedos lo esquivan y se doblan hacia atrás.
- La manga nace fundida con el torso y el tramo suelto empieza en `SEAM`: si se separan vuelve el escalón de maniquí en el hombro.
- `giro` es cuánto se tuerce el brazo sobre su eje: se reparte entre `upper`, `fore` y `roll`, y `delt` (el hombro) gira la mitad que el brazo. Junto en un hueso estrangula la manga; cerca de 180° saltaría de lado.
- En los escenarios, las piezas de caras más chicas que un píxel de la textura van a `<escenario>_fino`, con la luz en los vértices: en la textura salían con manchas negras.
- El logo va mate: sin metal pulido ni luces de color en los filos (pedido de Flavio).
- Colores por vértice entre 0 y 1 (`paint` los recorta): más altos se rompen al comprimir.
- Las narices de Buricia y Dago son de una pieza (`nose_loft` en `cuerpo.py`): con esferas parecían flotar. Los personajes nuevos, igual.
- Los vidrios del escenario van con `Set.pane()`: salen en la malla `<escenario>_vidrio`, sin hornear, y `GameScene.js` les pone el material transparente.
- Alrededor de la mesa principal quedan 2.5 m libres: ahí cae de espaldas quien pierde.
- El valle se arma con dos lados: `away(x, y)` vale 1 hacia el cerro y 0 hacia la pampa, y de ahí salen el terreno, las chacras y los árboles.
- Al espiar, la boca del cubilete mira hacia quien juega, no hacia los rivales.
