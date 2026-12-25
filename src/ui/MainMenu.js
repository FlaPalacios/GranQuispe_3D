// Menú principal (capa HTML/CSS sobre el canvas).
import { version } from '../../package.json';
import logoUrl from '../assets/images/shared/logo.webp';
import { t } from '../i18n/index.js';
import { h } from './dom.js';

// Formulario de Google para dejar una reseña (las respuestas le llegan a Flavio)
export const REVIEW_FORM_URL =
  'https://docs.google.com/forms/d/e/1FAIpQLSfBtfj6YqjdaPO_xjqGo15DyvepB0FS6tb7b5lQBKF_QoxndA/viewform';

export function MainMenu({ canContinue, onContinue, onPlay, onOnline, onHowTo, onSettings, onAbout }) {
  return h(
    'main',
    { class: 'screen menu' },
    // El logo ya viene recortado con transparencia; no se usa mix-blend-mode porque
    // el canvas 3D es otra capa de composición y el navegador no puede fundirse con él
    h('img', { class: 'logo', src: logoUrl, alt: t('app.title'), width: '1200', height: '926' }),
    h(
      'div',
      { class: 'menu__actions' },
      h(
        'button',
        { class: 'btn btn--primary btn--big', onClick: onPlay, 'data-autofocus': true },
        t('menu.play'),
      ),
      h('button', { class: 'btn', onClick: onOnline }, t('menu.online')),
      canContinue && h('button', { class: 'btn', onClick: onContinue }, t('menu.continue')),
      h(
        'div',
        { class: 'menu__more' },
        h('button', { class: 'btn', onClick: onHowTo }, t('menu.howto')),
        h('button', { class: 'btn', onClick: onSettings }, t('menu.settings')),
      ),
      // Dos enlaces discretos al pie: quién lo hizo y dejar una reseña (en otra pestaña)
      h(
        'div',
        { class: 'menu__links' },
        h('button', { class: 'menu__link', onClick: onAbout }, t('menu.about')),
        h('a', { class: 'menu__link', href: REVIEW_FORM_URL, target: '_blank', rel: 'noopener' }, t('menu.review')),
      ),
    ),
    // La versión sale de package.json: "Gran Quispe v0.6"
    h('p', { class: 'menu__version' }, t('menu.version', { version: version.split('.').slice(0, 2).join('.') })),
  );
}
