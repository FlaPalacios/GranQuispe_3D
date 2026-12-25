"""Láminas planas para los escenarios: afiches rescatados del arte 2D, letreros y tejidos.

  python texturas.py <carpeta del juego 2D>
"""
import math
import random
import sys
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageFilter, ImageFont

SRC = Path(sys.argv[1]) / 'recursos-fv/graficos/escenarios'
OUT = Path(__file__).parent.parent / 'recursos/texturas'
OUT.mkdir(parents=True, exist_ok=True)
F = lambda n, s: ImageFont.truetype(f'C:/Windows/Fonts/{n}', s)


def quad(name, corners, size, out):
    """Endereza un recorte en perspectiva: esquinas sup-izq, sup-der, inf-der, inf-izq."""
    im = Image.open(SRC / name).convert('RGB')
    (w, h), c = size, corners
    A, b = [], []
    for (x, y), (u, v) in zip([(0, 0), (w, 0), (w, h), (0, h)], c):
        A += [[x, y, 1, 0, 0, 0, -u * x, -u * y], [0, 0, 0, x, y, 1, -v * x, -v * y]]
        b += [u, v]
    k = np.linalg.solve(np.array(A, float), np.array(b, float))
    im.transform((w, h), Image.PERSPECTIVE, k, Image.BICUBIC).save(OUT / f'{out}.png')


bar, cantina = 'Bar Andino Bajo las Estrellas.png', 'Fondo1_Cantina_andina.png'
quad(bar, [(481, 197), (653, 177), (674, 443), (501, 463)], (520, 780), 'afiche-machupicchu')
quad(bar, [(690, 149), (834, 142), (838, 413), (695, 421)], (430, 800), 'afiche-guitarra')
quad(bar, [(688, 445), (809, 445), (808, 611), (688, 609)], (440, 600), 'afiche-chullo')
quad(bar, [(184, 192), (437, 192), (437, 628), (184, 628)], (560, 960), 'ventana-cusco')
quad(cantina, [(441, 226), (561, 250), (560, 345), (439, 322)], (640, 480), 'cuadro-machupicchu')


def dirty(im, amt=14, seed=1):
    rng = np.random.default_rng(seed)
    a = np.asarray(im.convert('RGB')).astype(float)
    n = Image.fromarray((rng.random((im.height // 24 + 2, im.width // 24 + 2)) * 255).astype('uint8')).resize(im.size, Image.BICUBIC)
    a += (np.asarray(n)[..., None] / 255 - .5) * amt * 3 + rng.normal(0, amt / 3, a.shape)
    return Image.fromarray(np.clip(a, 0, 255).astype('uint8'))


def greca(d, y, w, h, col, step):
    for x in range(0, w + step, step):
        s = step / 6
        d.line([(x, y + h), (x + s, y + h), (x + s, y + h * .5), (x + 2 * s, y + h * .5), (x + 2 * s, y), (x + 4 * s, y), (x + 4 * s, y + h * .5), (x + 5 * s, y + h * .5), (x + 5 * s, y + h), (x + 6 * s, y + h)], fill=col, width=max(3, h // 7))


def board(name, size, lines, seed=1):
    w, h = size
    im = Image.new('RGB', size, '#1a1512')
    d = ImageDraw.Draw(im)
    d.rectangle([14, 14, w - 15, h - 15], outline='#a5793f', width=5)
    greca(d, 32, w, 24, '#c94f2f', 60)
    greca(d, h - 58, w, 24, '#e0a53a', 60)
    y = 86
    for text, font, s, col, x in lines:
        f = F(font, s)
        tw = d.textlength(text, font=f)
        d.text(((w - tw) / 2 if x is None else x, y), text, font=f, fill=col)
        y += int(s * 1.22)
    dirty(im, 9, seed).save(OUT / f'{name}.png')


cr, am = '#efe2c2', '#f0b040'
board('pizarra-tragos', (560, 1060), [('CERVEZA', 'ROCKB.TTF', 84, cr, None)] + [('· ' + s, 'segoescb.ttf', 56, cr, 70) for s in ('Cusqueñita', 'Pilsencita', 'Cristalina')] +
      [('TRAGOS', 'ROCKB.TTF', 84, am, None)] + [('· ' + s, 'segoescb.ttf', 56, cr, 70) for s in ('Chilcano', 'Pisco sour', 'Té piteado')] + [('FRUTILLADA', 'ROCKB.TTF', 66, cr, None)])
board('letrero-chicha', (520, 760), [('CHICHA', 'ROCKB.TTF', 108, cr, None), ('de', 'segoescb.ttf', 60, am, None), ('QUINUA', 'ROCKB.TTF', 104, cr, None), ('hoy hay', 'segoescb.ttf', 66, am, None)], 2)
board('pizarra-quispe', (900, 560), [('HOY SE JUEGA', 'ROCKB.TTF', 80, cr, None), ('QUISPE', 'ROCKEB.TTF', 170, am, None), ('sin llorar', 'segoescb.ttf', 70, cr, None)], 3)
board('reglas', (560, 760), [('NO SE FÍA', 'ROCKB.TTF', 84, '#e9583f', None), ('hoy', 'segoescb.ttf', 70, cr, None), ('MAÑANA', 'ROCKB.TTF', 96, am, None), ('tampoco', 'segoescb.ttf', 82, cr, None)], 4)


def awayo(name, size, seed):
    """Tejido a franjas con rombos y ochos, como una lliclla."""
    rnd = random.Random(seed)
    w, h = size
    im = Image.new('RGB', size, '#8f1d24')
    d = ImageDraw.Draw(im)
    pal = ['#c22a2e', '#e0862a', '#f0c040', '#1f7a7a', '#20407e', '#d8447c', '#2c6b34', '#efe2c2', '#3a1230']
    y = 0
    while y < h:
        big = rnd.random() < .4
        th = rnd.randint(54, 84) if big else rnd.choice([8, 10, 14, 20])
        a, b, c = rnd.sample(pal, 3)
        d.rectangle([0, y, w, y + th], fill=a)
        if big:
            st = th
            kind = rnd.random()
            for x in range(-st, w + st, st):
                m = y + th / 2
                if kind < .6:
                    for k, col in ((.46, b), (.3, c), (.14, a)):
                        d.polygon([(x + st / 2 - st * k, m), (x + st / 2, m - th * k), (x + st / 2 + st * k, m), (x + st / 2, m + th * k)], fill=col)
                else:
                    d.polygon([(x, y + th - 5), (x + st / 2, y + 5), (x + st, y + th - 5)], fill=b)
                    d.polygon([(x + st * .3, y + th - 5), (x + st / 2, y + th * .45), (x + st * .7, y + th - 5)], fill=c)
        y += th
    a = np.asarray(im).astype(float)
    yy, xx = np.mgrid[0:h, 0:w]
    a *= (.86 + .14 * (((xx // 2 + yy // 2) % 2)))[..., None]
    dirty(Image.fromarray(a.astype('uint8')), 6, seed).save(OUT / f'{name}.png')


awayo('tejido-1', (700, 1000), 5)
awayo('tejido-2', (700, 1000), 11)
im = Image.new('RGB', (600, 400), '#efe6d6')
d = ImageDraw.Draw(im)
d.rectangle([0, 0, 200, 400], fill='#b81f26')
d.rectangle([400, 0, 600, 400], fill='#b81f26')
dirty(im, 8).save(OUT / 'bandera.png')

# Etiquetas de botella en una sola tira
im = Image.new('RGB', (1024, 256), '#000')
d = ImageDraw.Draw(im)
for i, (bg, fg, tx) in enumerate([('#e8d9b0', '#9c1f1f', 'QOSQO'), ('#b3252b', '#f0c040', 'INTI'), ('#1f5a3a', '#efe2c2', 'APU'), ('#f0b040', '#2a1408', 'CHELA')]):
    d.rectangle([i * 256, 0, i * 256 + 255, 255], fill=bg)
    d.rectangle([i * 256, 22, i * 256 + 255, 34], fill=fg)
    d.rectangle([i * 256, 222, i * 256 + 255, 234], fill=fg)
    f = F('ROCKEB.TTF', 74 if len(tx) < 5 else 60)
    d.text((i * 256 + 128 - d.textlength(tx, font=f) / 2, 84), tx, font=f, fill=fg)
im.save(OUT / 'etiquetas.png')

# Etiqueta de la cerveza de la mesa: dibujo propio. Para cambiar de marca basta con este bloque
# y volver a exportar los objetos (blender/objetos.py)
BEER = 'Cusqueña'
W, H = 1024, 640
yy, xx = np.mgrid[0:H, 0:W]
shine = .5 + .5 * np.cos((xx / W - .5) * 7)
gold = np.array([214, 160, 58]) * (.72 + .42 * shine[..., None]) * (1.06 - .22 * yy[..., None] / H)
im = Image.fromarray(np.clip(gold, 0, 255).astype('uint8'))
d = ImageDraw.Draw(im)
cream, red, ink = '#fbf0d2', '#b3161d', '#5a3410'
for m, w_, c in ((14, 7, '#f7dc92'), (28, 3, ink)):
    d.rounded_rectangle([m, m, W - m, H - m], 34, outline=c, width=w_)
# Cerros y la ciudadela en siluetas de tres tonos
rng = random.Random(4)
for base, amp, c in ((250, 120, '#c48f36'), (290, 70, '#9a6a24')):
    pts = [(60, 372)]
    for i in range(33):
        x = 60 + i * (W - 120) / 32
        u = (x - W / 2) / W
        peak = amp * (math.exp(-((u + .06) / .06) ** 2) + .62 * math.exp(-((u - .20) / .09) ** 2) + .45 * math.exp(-((u + .30) / .10) ** 2))
        pts.append((x, base - peak + rng.uniform(-5, 5)))
    d.polygon([*pts, (W - 60, 372)], fill=c)
for r in range(4):
    for i in range(11 - r):
        x = 330 + r * 18 + i * 34
        d.rectangle([x, 330 - r * 17, x + 27, 344 - r * 17], fill='#6f4a18' if (i + r) % 3 else '#83591f')
d.polygon([(40, 356), (W - 40, 336), (W - 40, 500), (40, 520)], fill=red)
d.line([(40, 356), (W - 40, 336)], fill='#f7dc92', width=9)
d.line([(40, 520), (W - 40, 500)], fill='#f7dc92', width=9)
f = F('georgiaz.ttf', 146)
layer = Image.new('RGBA', im.size)
ld = ImageDraw.Draw(layer)
x = W / 2 - ld.textlength(BEER, font=f) / 2
for o in (7, 0):
    ld.text((x + o, 334 + o), BEER, font=f, fill='#4a0a0c' if o else cream)
im.paste(layer.rotate(1.1, Image.BICUBIC, center=(W / 2, 428)), mask=layer.rotate(1.1, Image.BICUBIC, center=(W / 2, 428)))
f = F('ROCKB.TTF', 46)
t = 'CERVEZA  DEL  CUSCO'
d.text((W / 2 - d.textlength(t, font=f) / 2, 540), t, font=f, fill=ink)
f = F('ROCKB.TTF', 34)
t = 'DORADA'
d.text((W / 2 - d.textlength(t, font=f) / 2, 60), t, font=f, fill=ink)
dirty(im, 4, 9).save(OUT / 'cerveza.png')
