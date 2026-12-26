import { defineConfig } from 'vite';

export default defineConfig({
  // Rutas relativas para poder publicar en cualquier hosting estático
  base: './',
  assetsInclude: ['**/*.glb'],
  plugins: [
    {
      // En un hosting estático no hay servidor que ponga la dirección en la vista previa del
      // enlace: se compila con SITE_URL. Sin ella queda la marca, que server/index.js cambia.
      name: 'site-url',
      transformIndexHtml: (html) => (process.env.SITE_URL ? html.replaceAll('__SITE_URL__', process.env.SITE_URL) : html),
    },
  ],
  build: {
    outDir: 'dist',
    chunkSizeWarningLimit: 900,
    rollupOptions: {
      output: {
        // Three.js casi nunca cambia: en su propio archivo, el navegador lo guarda entre versiones
        manualChunks: (id) => (id.includes('node_modules/three') ? 'three' : undefined),
      },
    },
  },
  // En desarrollo con el servidor online corriendo aparte (npm run server), la conexión
  // de los celulares pasa por Vite hasta él
  server: {
    proxy: { '/socket.io': { target: 'http://localhost:3000', ws: true } },
  },
  test: {
    environment: 'node',
    include: ['src/**/*.test.js', 'server/**/*.test.js'],
  },
});
