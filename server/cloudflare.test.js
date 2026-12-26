import { describe, expect, it } from 'vitest';
import worker from './cloudflare.js';

const env = { ASSETS: { fetch: async () => new Response('0123456789', { headers: { 'Content-Type': 'audio/mpeg' } }) } };
const ask = (range) => worker.fetch(new Request('https://x.test/a.mp3', { headers: range ? { Range: range } : {} }), env);

describe('música por pedazos en Cloudflare', () => {
  it.each([
    ['bytes=0-1', '01', 'bytes 0-1/10'], // lo primero que pregunta Safari
    ['bytes=4-', '456789', 'bytes 4-9/10'],
    ['bytes=-3', '789', 'bytes 7-9/10'],
    ['bytes=8-99', '89', 'bytes 8-9/10'],
  ])('%s', async (range, text, contentRange) => {
    const response = await ask(range);
    expect(response.status).toBe(206);
    expect(response.headers.get('Content-Range')).toBe(contentRange);
    expect(response.headers.get('Content-Type')).toBe('audio/mpeg');
    expect(await response.text()).toBe(text);
  });

  it('sin Range, o con uno que no se entiende, va entero', async () => {
    for (const range of [null, 'bytes=-', 'items=0-1']) {
      const response = await ask(range);
      expect(response.status).toBe(200);
      expect(await response.text()).toBe('0123456789');
    }
  });

  it('un pedazo fuera del archivo se rechaza', async () => {
    expect((await ask('bytes=10-')).status).toBe(416);
  });
});
