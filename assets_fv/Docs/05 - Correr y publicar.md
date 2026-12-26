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

## Publicarlo en Cloudflare

`wrangler.jsonc` ya dice qué subir: la carpeta `dist/` y un programita (`server/cloudflare.js`) que entrega la música por pedazos, porque sin eso no suena en iPhone. Así funciona todo menos "Jugar en línea", que necesita un servidor. Se conecta una sola vez, desde la cuenta de Cloudflare donde quieras tenerlo:

1. *Workers & Pages > Create > Import a repository* y elige `GranQuispe_3D`.
2. Comando de compilación: `npm run build`. Comando de despliegue: `npx wrangler deploy`.
3. En las variables de compilación pon `SITE_URL` con la dirección final y sin barra al final, por ejemplo `https://granquispe.com`. Es para que se vea la imagen al compartir el enlace. Pon también `NODE_VERSION` con `22`.

El plan gratis alcanza: Cloudflare no cobra por servir los archivos del juego.

Desde ahí se publica solo con cada push a `main`. Cuando compres granquispe.com, agrégalo a esa misma cuenta y asígnalo en *Settings > Domains & Routes > Add > Custom domain*.

Para jugar en línea desde ahí faltará, más adelante, indicarle al juego la dirección del servidor de Render y que ese servidor acepte conexiones desde granquispe.com. Hoy solo acepta las de su propia dirección.

## Publicarlo en Render, con el modo en línea

`render.yaml` ya describe el servicio `gran-quispe-3d` para Render, en el plan gratis. Se crea una sola vez desde Render con *New > Blueprint*, eligiendo el repositorio; después se vuelve a publicar solo con cada push a `main`. En ese plan el servicio se duerme tras 15 minutos sin uso y tarda cerca de un minuto en despertar.

## Para probar en la consola del navegador

Con `npm run dev` quedan a mano `__store` (la partida) y `__scene` (la escena).
