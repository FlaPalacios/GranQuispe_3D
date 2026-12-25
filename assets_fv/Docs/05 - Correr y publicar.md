# Correr y publicar

Hace falta Node 22.12 o superior. Todo se corre desde la carpeta `GranQuispe_3D`.

La primera vez:

```powershell
npm install
```

Jugar mientras se desarrolla (la terminal muestra también la dirección para abrirlo en el celular, en la misma red wifi):

```powershell
npm run dev
```

Pruebas automáticas:

```powershell
npm test
```

Jugar en línea desde tu laptop, en el puerto 3000:

```powershell
npm run online
```

Versión final, en `dist/`:

```powershell
npm run build
```

## Subir cambios

1. `npm test` y `npm run build` sin errores.
2. Commit con el formato `GranQuispe-v0.<número> <qué cambió>`.
3. Push a `main` en https://github.com/FlaPalacios/GranQuispe_3D

## Publicarlo

`render.yaml` ya describe el servicio `gran-quispe-3d` para Render, en el plan gratis. Se crea una sola vez desde Render con *New > Blueprint*, eligiendo el repositorio; después se vuelve a publicar solo con cada push a `main`. En ese plan el servicio se duerme tras 15 minutos sin uso y tarda cerca de un minuto en despertar.

## Para probar en la consola del navegador

Con `npm run dev` quedan a mano `__store` (la partida) y `__scene` (la escena).
