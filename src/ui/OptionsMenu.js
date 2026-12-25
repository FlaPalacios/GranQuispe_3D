// Opciones: el engranaje de la esquina, siempre a mano, también en plena partida (o con Esc).
// Volúmenes, brillo y accesibilidad. Va fuera de #ui porque cada redibujo de la partida lo
// cerraría. Los mismos controles salen también en Configuración, desde el menú (`optionRows`).
// Al lado va el botón que apaga la música de un toque.
import { isMusicOn, setMusicVolume, setMuted, toggleMusic } from '../app/audio.js';
import { getPreference, setPreference } from '../app/preferences.js';
import { t } from '../i18n/index.js';
import { h } from './dom.js';

const GEAR =
  'M12 8.2a3.8 3.8 0 1 0 0 7.6 3.8 3.8 0 0 0 0-7.6Zm9.4 5.3v-3l-2.6-.6a7 7 0 0 0-.6-1.5l1.4-2.2-2.1-2.1-2.2 1.4a7 7 0 0 0-1.5-.6L13.2 2.3h-3l-.6 2.6a7 7 0 0 0-1.5.6L5.9 4.1 3.8 6.2l1.4 2.2a7 7 0 0 0-.6 1.5l-2.6.6v3l2.6.6c.1.5.3 1 .6 1.5l-1.4 2.2 2.1 2.1 2.2-1.4c.5.3 1 .5 1.5.6l.6 2.6h3l.6-2.6a7 7 0 0 0 1.5-.6l2.2 1.4 2.1-2.1-1.4-2.2c.3-.5.5-1 .6-1.5l2.6-.6Z';
const NOTE = 'M20 3v12.4a3.3 3.3 0 1 1-2-3V7.3L10 9v8.4a3.3 3.3 0 1 1-2-3V5.6L20 3Z';
const SLASH = 'M3.4 2 22 20.6 20.6 22 2 3.4 3.4 2Z';

const calmSystem = matchMedia('(prefers-reduced-motion: reduce)');

// Lo que el CSS necesita saber de estas opciones
function publish() {
  const { dataset } = document.documentElement;
  if (getPreference('bigText')) dataset.texto = 'grande';
  else delete dataset.texto;
  if (getPreference('calm') || calmSystem.matches) dataset.calma = '';
  else delete dataset.calma;
}

let showMusic = () => {}; // el botón de la esquina, al día con lo que se cambie en cualquier parte

/** Volúmenes, brillo y accesibilidad: para el panel del engranaje y para Configuración. */
export function optionRows({ onSample }) {
  return [
    slider('sfxVolume', { max: 100, onChange: onSample }),
    slider('musicVolume', { max: 100, get: () => (getPreference('music') ? getPreference('musicVolume') : 0), set: setMusicVolume }),
    toggle('muted', setMuted),
    slider('brightness', { min: 50, max: 180 }),
    // Sin mouse no hay nada que apagar
    matchMedia('(any-hover: hover)').matches && toggle('mouseLook'),
    toggle('calm'),
    toggle('bigText'),
  ];
}

function icon(...shapes) {
  const svg = document.createElementNS('http://www.w3.org/2000/svg', 'svg');
  svg.setAttribute('viewBox', '0 0 24 24');
  svg.setAttribute('width', '26');
  for (const d of shapes) {
    const path = document.createElementNS('http://www.w3.org/2000/svg', 'path');
    path.setAttribute('d', d);
    path.setAttribute('fill', 'currentColor');
    path.setAttribute('fill-rule', 'evenodd');
    svg.append(path);
  }
  return svg;
}

/**
 * @param isPlaying dice si hay partida, para ofrecer salir de ella con `onLeave`
 * @param onSample suena un toque al soltar el volumen de los efectos, para oír cómo quedó
 * @param onChange algo pudo cambiar desde la esquina: quien muestre estas opciones se redibuja
 */
export function mountOptions({ isPlaying, onLeave, onSample, onChange }) {
  const dialog = h('dialog', {
    class: 'options',
    'aria-labelledby': 'options-title',
    onClick: (e) => e.target === dialog && dialog.close(),
    onClose: onChange,
  });

  function render() {
    const rows = [
      h('h2', { class: 'options__title', id: 'options-title' }, t('options.title')),
      ...optionRows({ onSample }),
      h(
        'div',
        { class: 'options__actions' },
        h('button', { class: 'btn btn--primary', onClick: () => dialog.close() }, t('options.close'), h('kbd', { class: 'key', 'aria-hidden': 'true' }, 'Esc')),
        isPlaying() &&
          h(
            'button',
            {
              class: 'btn',
              onClick: () => {
                dialog.close();
                onLeave();
              },
            },
            t('options.leave'),
          ),
      ),
    ];
    dialog.replaceChildren(...rows.filter(Boolean));
  }

  const open = () => {
    if (dialog.open) return;
    render();
    dialog.showModal();
  };

  const music = h('button', {
    class: 'corner corner--music',
    title: t('options.musicButton'),
    'aria-label': t('options.musicButton'),
    onClick: () => {
      toggleMusic();
      showMusic();
      onChange();
    },
  });
  showMusic = () => {
    music.setAttribute('aria-pressed', String(isMusicOn()));
    music.replaceChildren(isMusicOn() ? icon(NOTE) : icon(NOTE, SLASH));
  };
  showMusic();
  document.body.append(music, h('button', { class: 'corner corner--options', 'aria-label': t('options.open'), title: t('options.open'), onClick: open }, icon(GEAR)), dialog);

  // Esc abre; si algo de la pantalla ya lo usó (el teclado de cantar, un menú), no
  addEventListener('keydown', (e) => {
    if (e.key === 'Escape' && !e.defaultPrevented && !dialog.open) {
      e.preventDefault();
      open();
    }
  });
  calmSystem.addEventListener('change', publish);
  publish();
  return { isOpen: () => dialog.open };
}

// En porcentaje a la vista y de 0 a 1 (o más, el brillo) en la preferencia
function slider(key, { min = 0, max, get = () => getPreference(key), set = (value) => setPreference(key, value), onChange }) {
  const value = h('span', { class: 'options__value' });
  const show = (percent) => {
    value.textContent = percent;
    input.style.setProperty('--lleno', `${((percent - min) / (max - min)) * 100}%`);
  };
  const start = Math.round(get() * 100);
  const input = h('input', {
    class: 'slider',
    type: 'range',
    min: String(min),
    max: String(max),
    step: '5',
    onInput: () => {
      show(Number(input.value));
      set(Number(input.value) / 100);
      showMusic();
    },
    onChange,
  });
  input.value = start; // después de min y max: antes, el navegador lo recortaría a 100
  show(start);
  return h('label', { class: 'options__row' }, t(`options.${key}`), value, input);
}

function toggle(key, set = (value) => setPreference(key, value)) {
  return h(
    'label',
    { class: 'options__row' },
    t(`options.${key}`),
    h('input', {
      class: 'switch',
      type: 'checkbox',
      role: 'switch',
      checked: getPreference(key),
      onChange: (e) => {
        set(e.target.checked);
        publish();
        showMusic();
      },
    }),
  );
}
