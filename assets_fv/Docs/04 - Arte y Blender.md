# Arte y Blender

## Estilo

Muñecos de stop motion con aire de *Coraline*: cabeza grande, cuello y brazos flacos, costuras a la vista y decorado un poco torcido. Luz cálida de lámpara contra neón.

| Escenario | De qué va |
| --- | --- |
| Cantina | picantería cusqueña de noche: piso de madera, neones, rocola y dos mantos |
| Bar uni | salón grande de un segundo piso, inspirado en uno real: losetas claras, techo negro, barra con neón, teteras de colores, futbolín, el cuadro RAAA y ventanales a la calle |
| Valle andino | atardecer en una casa de campo del Valle Sagrado: adobe y teja, el cerro detrás, la pampa de cultivos al frente, la mesa de sapo y el palo de plástico rojo que avisa que hay chicha |

## Dónde ver los modelos

Todo está en la carpeta del proyecto, en `recursos/blend/`. Se abre con doble clic en Blender 5.2 y trae las texturas dentro:

| Archivo | Qué hay |
| --- | --- |
| `alancito.blend`, `buricia.blend`, `cucho.blend`, `dago.blend` | los personajes, con esqueleto y animaciones |
| `objetos.blend` | mesa, cubilete, dado, banco, botella, canchita, tapa y caño del bidón, balde y tapa roja |
| `cantina.blend`, `bar.blend`, `andino.blend` | los escenarios, con la luz ya pintada |

Para ver una animación: selecciona el esqueleto, abre el editor *Dope Sheet*, cambia a *Action Editor* y elige una de la lista.

Los vasos, la bebida y el vidrio del bidón no están ahí: son transparentes y los arma el juego en `src/scenes/table/Drinks.js`.

Esa carpeta no se sube a GitHub porque pesa mucho. Si se borra, se rehace con:

```powershell
& "C:\Program Files\Blender Foundation\Blender 5.2\blender.exe" -b --factory-startup --python blender\ver.py
```

## Corregir algo a mano

1. Abre el `.blend`, cambia lo que quieras y **no renombres** los objetos ni los huesos: el juego los busca por su nombre.
2. Exporta con *Archivo > Exportar > glTF 2.0 (.glb)* sobre el mismo nombre en `recursos/modelos/`, por ejemplo `recursos/modelos/objetos.glb`. En `objetos.blend` las piezas están en fila para verlas mejor: antes de exportar, devuelve cada una a X = 0.
3. Comprime y mira el resultado:

```powershell
npm run modelos objetos
```

```powershell
npm run dev
```

Dos avisos:

- **Los scripts mandan.** Si después se vuelve a correr `blender/objetos.py`, pisa lo hecho a mano. Un cambio que deba quedarse conviene pasarlo al script.
- **En los escenarios la luz está pintada.** Si mueves un mueble, su sombra se queda donde estaba. Para mover muebles hay que cambiar `blender/escenarios.py` y volver a hornear.

## Los scripts

| Script | Fabrica |
| --- | --- |
| `personajes.py`, `cuerpo.py`, `rig.py` | personajes, esqueleto y animaciones |
| `objetos.py` | lo que se toca en la mesa |
| `escenarios.py`, `detalles.py` | los tres lugares y su utilería |
| `texturas.py`, `materiales.py` | mantos, afiches, pizarras, maderas, cueros |
| `logo.py` | el logo |
| `ver.py` | los `.blend` para curiosear |

Los comandos completos están en `.claude/skills/modelado-blender-quispe/SKILL.md`. Con `vista` al final se obtiene una lámina de prueba en menos de un minuto; el horneado completo tarda unos diez.

## De dónde sale cada cosa

No se usó ningún modelo ni generador externo de 3D. Los mantos están dibujados por código, puntada por puntada, tomando como guía tejidos cusqueños y un manto Paracas; no son copias de las fotos. El detalle de cada archivo y su licencia está en `recursos/creditos.md`.
