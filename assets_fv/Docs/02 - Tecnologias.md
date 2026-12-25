# Tecnologías

| Para qué | Qué se usa | Por qué |
| --- | --- | --- |
| Dibujar en 3D | Three.js 0.188 sobre WebGL | corre en cualquier navegador, sin instalar nada |
| Compilar | Vite 8, JavaScript en módulos ES | recarga al instante mientras se desarrolla |
| Botones, menús y textos | HTML y CSS encima de la escena | se adapta mejor al celular y es más accesible |
| Modelos, texturas y animaciones | Blender 5.2, manejado con scripts de Python | cada objeto se puede rehacer cambiando un número |
| Texturas pintadas | Python con Pillow y NumPy | los mantos, afiches y etiquetas se dibujan por código |
| Achicar los modelos | glTF Transform (meshopt y WebP) | unas veinte veces menos peso para descargar |
| Juego en línea | Node y Socket.IO | el servidor manda y nadie recibe los dados ajenos |
| Pruebas | Vitest | reglas, bots, guardado, servidor y director de escena |
| Letras | Bebas Neue y Barlow Condensed (Google Fonts) | aire de letrero de bar |
| Publicar | Render (`render.yaml`) | un solo servicio para el juego y las salas |

No hay base de datos ni cuentas. La partida y las preferencias se guardan en el propio navegador, y la partida se borra sola a la hora.

## Cómo va fluido en una laptop común

- La luz de los escenarios se calcula una sola vez en Blender y queda pintada en la textura (*horneada*). El navegador solo calcula luz para personajes, dados, cubilete y lo que hay en la mesa.
- Los personajes se mueven a 24 cuadros por segundo, como en el stop motion: ahorra trabajo y da el estilo.
- Si el equipo va lento, el juego baja solo la resolución y después el resplandor.
- El celular carga versiones más livianas de los escenarios (`-movil`).
