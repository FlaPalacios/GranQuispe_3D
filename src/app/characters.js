// Reparto de personajes entre los jugadores.
// Única fuente de verdad: la tarjeta HTML (avatar), las voces y la escena 3D (muñeco) piden aquí
// el mismo índice, así siempre muestran a la misma persona.

// Vite exige que las opciones vayan escritas aquí mismo, no en una variable
const avatarFiles = import.meta.glob('../assets/images/cantina/cantina-avatar-*.webp', {
  eager: true,
  query: '?url',
  import: 'default',
});

// Por su número y no por el orden del glob: el avatar 3 es siempre el muñeco 3
const avatars = [];
for (const [path, url] of Object.entries(avatarFiles)) avatars[Number(path.match(/-(\d+)\.\w+$/)[1]) - 1] = url;

export const CHARACTER_COUNT = avatars.length;

// Si hay más jugadores que personajes, los personajes se repiten
export function characterIndexFor(playerIndex) {
  return CHARACTER_COUNT ? playerIndex % CHARACTER_COUNT : -1;
}

export const avatarFor = (playerIndex) => avatars[characterIndexFor(playerIndex)] ?? null;
