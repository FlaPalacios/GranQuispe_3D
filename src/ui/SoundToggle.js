// Botones de sonido y de música, compartidos por el menú y la mesa. El de sonido calla todo;
// el de música, solo la música (la de fondo, el "¡Tomaaas!" del castigo y la del ganador), y
// es el mismo interruptor que el de Configuración.
import musicIcon from '../assets/images/shared/icono-musica.webp';
import musicOffIcon from '../assets/images/shared/icono-musica-off.webp';
import soundIcon from '../assets/images/shared/icono-sonido.webp';
import soundOffIcon from '../assets/images/shared/icono-sonido-off.webp';
import { isMuted, setMusicOn, setMuted } from '../app/audio.js';
import { getPreference } from '../app/preferences.js';
import { t } from '../i18n/index.js';
import { h } from './dom.js';

// La etiqueta nombra siempre la misma acción y aria-pressed dice si está activa, para que un
// lector de pantalla no anuncie lo contrario del estado real
const toggle = ({ off, label, title, icon, onClick }) =>
  h(
    'button',
    { class: 'btn btn--light btn--icon', 'aria-pressed': String(off), 'aria-label': label, title, onClick },
    h('img', { src: icon, alt: '', width: '128', height: '128' }),
  );

export function SoundToggle({ onChange }) {
  const muted = isMuted();
  return toggle({
    off: muted,
    label: t('sound.mute'),
    title: t(muted ? 'sound.unmute' : 'sound.mute'),
    icon: muted ? soundOffIcon : soundIcon,
    onClick: () => {
      setMuted(!muted);
      onChange(); // al reactivarlo, el clic lo reproduce el delegado de src/ui/app.js
    },
  });
}

// Con el sonido apagado tampoco hay música: se ve marcado aunque su preferencia siga puesta
export function MusicToggle({ onChange }) {
  const musicOn = getPreference('music');
  const off = !musicOn || isMuted();
  return toggle({
    off,
    label: t('music.mute'),
    title: t(off ? 'music.unmute' : 'music.mute'),
    icon: off ? musicOffIcon : musicIcon,
    // Marcado, el toque siempre pone la música: si era por el silencio, también lo quita
    onClick: () => {
      if (off && isMuted()) setMuted(false);
      setMusicOn(off);
      onChange();
    },
  });
}
