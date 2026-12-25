import { preloadSfx } from './app/audio.js';
import { connectBots } from './app/botPlayer.js';
import { connectGameSounds } from './app/gameSounds.js';
import { createGameStore } from './app/gameStore.js';
import { createStage } from './app/stage.js';
import { t } from './i18n/index.js';
import { mountApp } from './ui/app.js';

const store = createGameStore();
// Calcula las zonas de la pantalla y las publica como variables CSS para el HUD
const stage = createStage(store);
connectGameSounds(store);
connectBots(store);
mountApp(document.getElementById('ui'), store, stage);

// Los navegadores solo permiten sonido tras un gesto del usuario: se precarga en el primer toque
addEventListener('pointerdown', preloadSfx, { once: true });

// La escena 3D se baja aparte: el menú aparece y se puede tocar mientras tanto. Si el equipo no
// tiene WebGL, el juego sigue completo con el HUD, sin la mesa.
const loading = document.getElementById('loading');
loading.textContent = t('scene.loading');
import('./scenes/GameScene.js')
  .then(({ GameScene }) => {
    const scene = new GameScene({
      parent: document.getElementById('game'),
      store,
      stage,
      onLoading: (busy) => (loading.hidden = !busy),
    });
    // Solo en desarrollo: para inspeccionar desde la consola del navegador
    if (import.meta.env.DEV) Object.assign(window, { __scene: scene, __store: store });
  })
  .catch((error) => {
    console.error(error);
    loading.textContent = t('scene.unavailable');
  });
