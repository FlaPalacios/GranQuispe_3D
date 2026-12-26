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


# ---------- Mantos: pintados punto por punto, como se tejen ----------

RGB = lambda h: tuple(int(h[i:i + 2], 16) for i in (1, 3, 5))


def weave(name, grid, px, seed, rib='v'):
    """Pasa una grilla de puntadas a tela: cada punto con su hilo, algo desparejo."""
    g = np.array([[RGB(c) for c in row] for row in grid], float)
    rng = np.random.default_rng(seed)
    g *= rng.normal(1, .05, g.shape[:2])[..., None]
    a = np.repeat(np.repeat(g, px, 0), px, 1)
    h, w = a.shape[:2]
    yy, xx = np.mgrid[0:h, 0:w]
    u, v = (xx, yy) if rib == 'v' else (yy, xx)
    thread = np.sin((u % px + .5) / px * math.pi) ** .7          # el lomo de cada hilo
    twist = .5 + .5 * np.sin((v + (u // px % 2) * px / 2) / px * TAU)
    a *= (.60 + .34 * thread + .12 * twist)[..., None]
    dirty(Image.fromarray(np.clip(a, 0, 255).astype('uint8')), 5, seed).save(OUT / f'{name}.png')


TAU = math.tau


def manto_rojo(W=150, H=200):
    """Campo rojo con franjas verticales: cadenas de rombos, grecas celestes y puntadas rosadas."""
    red, dk, sky, blue, gold, pink, lime, navy, plum = '#b8141c', '#1c1016', '#7fa8c4', '#1c5ea8', '#e8a02c', '#e0408a', '#7a9a3c', '#1f2350', '#5a1c4c'

    def thin(u, y):  # 0..6: greca celeste entre puntadas rosadas
        if u in (0, 6):
            return pink if y % 4 < 2 else red
        k = y % 8
        return sky if (u in (2, 4) and k < 6) or (u == 3 and k in (2, 3)) else dk if u in (2, 3, 4) else red

    def wide(u, y):  # 0..22: rombos dorados con flor, entre almenas azules
        d, k = abs(u - 11), y % 14
        e = abs(k - 7)
        if d >= 9:
            return blue if (y // 3) % 2 or d == 9 else red
        if d == 8:
            return blue
        if d == 7:
            return sky if (y // 3) % 2 else blue
        m = d * 1.15 + e
        return pink if m < 2.2 else dk if m < 3.4 else pink if m < 4.4 else dk if m < 6 else gold if m < 7.6 else dk

    def chain(u, y):  # 0..8: rombitos
        d, e = abs(u - 4), abs(y % 10 - 5)
        m = d + e
        return gold if m < 1.5 else pink if m < 3 else lime if m < 4.5 else dk if m < 5.4 else red

    def saw(u, y):  # 0..9: zigzag dorado y ciruela
        z = abs(y % 12 - 6)
        k = u - z * .8
        return gold if 0 <= k < 1.6 else plum if 1.6 <= k < 3.6 else navy if 3.6 <= k < 6 else red
    plan = [(4, saw, 10), (20, thin, 7), (28, wide, 23), (52, thin, 7), (67, chain, 9), (84, thin, 7), (92, wide, 23), (116, thin, 7), (131, saw, 10)]
    row = lambda y: [next((fn(x - x0, y) for x0, fn, w in plan if x0 <= x < x0 + w), red) for x in range(W)]
    weave('manto-rojo', [row(y) for y in range(H)], 6, 5)


def manto_chumpi(W=208, H=150):
    """Franjas a lo ancho y espejadas: volutas negras sobre naranja, amarillo y un rombo al centro."""
    ora, blk, yel, ind, mint = '#d8602a', '#2a1812', '#e0b23c', '#4a5a8c', '#a4cdb4'
    # Media voluta con su escalera, en 26 x 26 puntadas
    hook = ['..........................', '.#######..................', '.##...###........#........', '.#..#...##......###.......', '.#.###...##....##.##......', '.#.#.##..##...##...##.....',
            '.#.#..#..##..##.....##....', '.#.##....##.##..###..##...', '.#..##..##.##..#####..##..', '.##..####.##..##...##..##.', '..##.....##..##.....##..##', '...#######..##..###..##..#',
            '....#####..##..##.##..##..', '..........##..##...##..##.', '.........##..##..#..##..##', '........##..##..###..##..#', '.......##..##..#####..##..', '......##..##..#######..##.',
            '.....##..##..#########..##', '....##..##..###########..#', '...##..##..#############..', '..##..##..###############.', '.##..##..#################', '##..##..##################', '#..##..###################', '..##..####################']

    def at(x, y):
        y = min(y, H - 1 - y)  # espejo arriba y abajo
        if y < 52:
            x2 = x % 104
            x2 = min(x2, 103 - x2)
            return blk if hook[y % 26][(x2 + y // 26 * 13) % 26] == '#' else ora
        if y < 62:
            k = (x + (y - 52)) % 20
            return ind if k < (62 - y) * .9 or 13 <= k < 15 else yel
        if y == 62 or y == 63:
            return blk if (x // 3) % 2 else mint
        d = abs(x % 52 - 26) + 1.7 * abs(y - 74.5)
        star = abs(abs(x % 52 - 26) - 1.7 * abs(y - 74.5))
        return blk if 5 < d < 9 or 13 < d < 18 or (d >= 18 and star < 3 and d < 26) or (d > 26 and (x // 2 + y) % 6 < 2) else mint
    weave('manto-chumpi', [[at(x, y) for x in range(W)] for y in range(H)], 5, 11, 'h')


def manto_paracas(W=260, H=112):
    """Damero de escaleras en dos colores, corridas en diagonal, con orilla de figuras."""
    pal = ['#8c5a1e', '#2c1a14', '#a8445a', '#39406a', '#c8aa72', '#4a4420', '#9a3c50']
    sand, ink, brick = '#a8865c', '#4a2c20', '#8a3a34'
    figure = ['.....###......', '....#.#.#.....', '#...#####...#.', '.#...###...#..', '..#########...', '....#####.....', '...##.#.##....', '..##..#..##...', '.##.......##..', '..............']
    B, CX, CY = 11, 18, 15

    def at(x, y):
        edge = y < B or y >= H - B
        corner = (x < B or x >= W - B) and (y < 30 or y >= H - 30)
        if edge or corner:
            v = y % (H - B) if edge else y
            if edge and v in (0, B - 1) or x in (0, W - 1):
                return brick if (x + y) % 4 < 2 else ink
            return (ink if (x // 14) % 3 else brick) if figure[(v - 1) % 10][x % 14] == '#' else sand
        x0, y0 = x - 4, y - B
        i, j = x0 // CX, y0 // CY
        fx, fy = x0 % CX, y0 % CY
        if fx == 0 or fy == 0:
            return '#1a100c'
        over = fy // 3 >= (fx - 1) // 3.4  # la escalera que parte cada cuadro
        return pal[(i + j * 3 + (3 if over else 0)) % len(pal)]
    weave('manto-paracas', [[at(x, y) for x in range(W)] for y in range(H)], 5, 7)


manto_rojo(), manto_chumpi(), manto_paracas()

# ---------- Bar uni ----------

board('pizarra-turbo', (620, 860), [('BAR UNI', 'ROCKEB.TTF', 118, am, None), ('· Turbo', 'segoescb.ttf', 84, '#e6dc4a', 80), ('· Teteras', 'segoescb.ttf', 72, cr, 80), ('· Chelas', 'segoescb.ttf', 72, cr, 80), ('se estudia', 'segoescb.ttf', 62, cr, None), ('MAÑANA', 'ROCKB.TTF', 104, '#e9583f', None)], 6)

# Tres placas de lata para el costado de la barra
im = Image.new('RGB', (420, 760), '#7a4a24')
d = ImageDraw.Draw(im)
for i, (bg, fg, tx, size) in enumerate((('#a81820', '#f4ead7', 'ABIERTO', 66), ('#16161a', '#e8d9b0', 'BAR UNI', 66), ('#8a1c30', '#f4ead7', 'RUTA 3S', 66))):
    y = 26 + i * 246
    d.rounded_rectangle([18, y, 402, y + 206], 22, fill=bg, outline='#c8b48a', width=7)
    f = F('ROCKB.TTF', size)
    d.text((210 - d.textlength(tx, font=f) / 2, y + 62), tx, font=f, fill=fg)
dirty(im, 12, 3).save(OUT / 'placas.png')

# La tele: el partido, con su marcador
im = Image.new('RGB', (800, 460), '#2f8a3c')
d = ImageDraw.Draw(im)
for i in range(0, 800, 160):
    d.rectangle([i, 0, i + 79, 460], fill='#38a048')
d.rectangle([40, 70, 760, 430], outline='#eaf6e6', width=6)
d.line([(400, 70), (400, 430)], fill='#eaf6e6', width=6)
d.ellipse([330, 180, 470, 320], outline='#eaf6e6', width=6)
rng = random.Random(8)
for col in ('#d8202a', '#f0f0f4'):
    for _ in range(8):
        x, y = rng.uniform(80, 720), rng.uniform(100, 390)
        d.ellipse([x - 9, y - 26, x + 9, y - 8], fill='#7a4a2a')
        d.rectangle([x - 11, y - 10, x + 11, y + 16], fill=col)
d.rectangle([20, 14, 420, 62], fill='#101828')
d.text((36, 18), 'CUSCO 2 - 1 LIMA', font=F('ROCKB.TTF', 38), fill='#ffffff')
im.save(OUT / 'tele.png')

# El cuadro de Flavio (su carpeta de referencias no se sube: sin ella queda la copia ya hecha)
raaa = Path(__file__).parent.parent / 'assets_fv/Imagenes referencias/Cuadro-RAAA.png'
if raaa.exists():
    Image.open(raaa).convert('RGB').resize((1024, 1024), Image.LANCZOS).save(OUT / 'cuadro-raaa.png')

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


# ---------- La calle que se ve por los ventanales del Bar uni ----------

def facade(name, w, floors, wall, trim, shops, seed, glass='#ffcf80', bars=False):
    """Fachada al anochecer: tiendas abajo y pisos con ventanas, unas prendidas y otras no.
    w en metros; cada piso mide 3 m. Va como lámina que alumbra sola: aquí ya está pintada la luz."""
    rng, K = random.Random(seed), 56
    W, H = int(w * K), floors * 3 * K
    im = Image.new('RGB', (W, H), wall)
    d = ImageDraw.Draw(im)
    f1 = 3 * K
    for f in range(1, floors):
        y = H - (f + 1) * f1
        n = max(2, round(w / 2.3))
        for i in range(n):
            cx, ww, hh = W * (i + .5) / n, 1.35 * K, 1.45 * K
            x0, y0 = cx - ww / 2, y + .75 * K
            on = rng.random() < .5
            d.rectangle([x0 - 7, y0 - 7, x0 + ww + 7, y0 + hh + 7], fill=trim)
            d.rectangle([x0, y0, x0 + ww, y0 + hh], fill=glass if on else '#2a3350')
            if on:  # cortina y alguna sombra adentro
                d.polygon([(x0, y0), (x0 + ww * .34, y0), (x0 + ww * .16, y0 + hh), (x0, y0 + hh)], fill='#d9853a')
                d.polygon([(x0 + ww, y0), (x0 + ww * .66, y0), (x0 + ww * .84, y0 + hh), (x0 + ww, y0 + hh)], fill='#d9853a')
            else:
                d.polygon([(x0 + ww * .2, y0), (x0 + ww * .5, y0), (x0 + ww * .2, y0 + hh), (x0, y0 + hh), (x0, y0 + hh * .5)], fill='#43527c')
            for k in (1, 2):
                d.line([(x0 + ww * k / 3, y0), (x0 + ww * k / 3, y0 + hh)], fill=trim, width=5)
            d.line([(x0, y0 + hh * .32), (x0 + ww, y0 + hh * .32)], fill=trim, width=5)
            if bars and f == 1:
                for k in range(1, 12):
                    d.line([(x0 + ww * k / 12, y0), (x0 + ww * k / 12, y0 + hh)], fill='#1a1c26', width=2)
        d.rectangle([0, y + f1 - 13, W, y + f1], fill=trim)
    # Planta baja
    y, n = H - f1, len(shops)
    for i, (label, sign, ink, open_) in enumerate(shops):
        x0, x1 = W * i / n + 10, W * (i + 1) / n - 10
        d.rectangle([x0, y + .85 * K, x1, H], fill='#ffd896' if open_ else '#5c6270')
        if open_:
            for k in range(3):  # repisas con mercadería
                yy = y + (1.35 + .55 * k) * K
                x = x0 + 10
                while x < x1 - 14:
                    q = rng.uniform(8, 20)
                    d.rectangle([x, yy - rng.uniform(12, 24), x + q, yy], fill=rng.choice(['#c8402a', '#2f6fae', '#e8b23a', '#3a8a4a', '#8a4a9a', '#efe2c2']))
                    x += q + 3
                d.rectangle([x0, yy, x1, yy + 4], fill='#8a5a2a')
            d.rectangle([x0 + (x1 - x0) * .36, y + 1.0 * K, x0 + (x1 - x0) * .64, H], fill='#e89a4a')
        else:
            for yy in range(int(y + .85 * K), H, 9):
                d.line([(x0, yy), (x1, yy)], fill='#3c414e', width=3)
        d.rectangle([x0 - 6, y + .22 * K, x1 + 6, y + .80 * K], fill=sign)
        s = 30
        while d.textlength(label, font=F('ROCKB.TTF', s)) > x1 - x0 - 10:
            s -= 2
        f = F('ROCKB.TTF', s)
        d.text(((x0 + x1) / 2 - d.textlength(label, font=f) / 2, y + .51 * K - s * .6), label, font=f, fill=ink)
    a = np.asarray(im).astype(float)
    # Anochece: arriba azulado, abajo el naranja de los postes
    t = np.linspace(1, 0, H)[:, None, None] ** 1.2
    hot = a.max(2, keepdims=True) > 235
    dusk = a * (np.array([.50, .54, .78]) * t + np.array([.86, .66, .50]) * (1 - t))
    dirty(Image.fromarray(np.where(hot, a, dusk).astype('uint8')), 9, seed).save(OUT / f'{name}.png')


facade('fachada-celeste', 9, 4, '#7fb4d8', '#24508c', [('BODEGA', '#a8202a', '#fff0d0', True), ('COPIAS', '#f0c030', '#2a1408', True), ('SALÓN DE BELLEZA', '#d8408a', '#fff0f4', False), ('FRAPPÉS', '#efe6d6', '#7a3a1c', True)], 4, bars=True)
facade('fachada-blanca', 7, 2, '#e6e0d4', '#a83a34', [('MENÚ', '#a83a34', '#fff0d0', True), ('LIBROS USADOS', '#2c6a4a', '#fff0d0', True)], 7)
facade('fachada-adobe', 8, 3, '#d08a58', '#6a3018', [('PAN DE CASA', '#f0c878', '#5a2412', True), ('ZAPATERÍA', '#2f4a7a', '#f4ead7', False), ('EMOLIENTE', '#3a8a4a', '#fff4d0', True)], 9)
facade('fachada-ocre', 7, 3, '#e0b860', '#7a5a2a', [('PLANOS', '#2a2a38', '#f0c030', False), ('CELULARES', '#c8302a', '#ffffff', True)], 12)
facade('fachada-verde', 8, 2, '#8fb08a', '#2f5a44', [('CUADERNOS', '#e8e0d0', '#1f3a6a', True), ('JUGOS', '#f08a2a', '#fff6e0', True)], 15)
