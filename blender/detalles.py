"""Utilería que da vida a los escenarios: lo que alguien dejó, colgó o sembró ahí.

Cada función recibe el `Set` de escenarios.py y dónde va la pieza. `at` arma esa posición: las
piezas se dibujan de pie en el origen, mirando a -Y.
"""
import math

import bmesh
import materiales as M
from lib import *  # noqa: F403

TAU = math.tau
FACE = {'-y': 0, '+y': 180, '-x': -90, '+x': 90}


def at(c, turn=0, tilt=0, k=1.0):
    """turn: grados, o hacia dónde mira ('-y', '+x'...). tilt: ladeo sobre la pared."""
    a = FACE.get(turn, turn)
    return Matrix.Translation(c) @ Matrix.Rotation(math.radians(a), 4, 'Z') @ Matrix.Rotation(math.radians(tilt), 4, 'Y') @ Matrix.Scale(k, 4)


def piece(s, name, mat, fn, m, dens=.8, melt=0, fluff=None):
    """melt: tamaño de vóxel para fundir las primitivas en una sola piel."""
    bm = bmesh.new()
    fn(bm)
    ob = recalc(from_bm(name, bm))
    if melt:
        fuse(ob, melt, 4)
        dec = ob.modifiers.new('d', 'DECIMATE')
        dec.ratio = .45
        apply_mods(ob)
    if fluff:
        displace(ob, fluff)
    ob.data.transform(m)
    return s.add(ob, mat, dens)


# ---------- De mesa ----------

def glass(s, c, beer=None, dens=.7):
    piece(s, 'vaso', M.plain('#a9b0a8', .1, .2, dirt=.1), lambda bm: lathe(bm, [(0, 0), (.028, 0), (.035, .118), (.032, .118), (.026, .010), (0, .010)], seg=18), at(c), dens)
    if beer:
        piece(s, 'cerveza', M.plain('#c8791a', .1, .4, dirt=0), lambda bm: lathe(bm, [(.0295, .004), (.0295 + .006 * beer, .09 * beer), (0, .09 * beer)], seg=18), at(c), dens)


def plate(s, c, food='#d99a3a', k=1.0):
    piece(s, 'plato', M.plain('#c9b392', .2, .5), lambda bm: lathe(bm, [(0, .006), (.06, .006), (.095, .020), (.10, .019), (.065, 0), (0, 0)], seg=28), at(c, k=k), 1)
    piece(s, 'comida', M.plain(food, .5, .7, 40), lambda bm: [ell(bm, (.045 * math.cos(i * 2.4) * (i / 14) ** .5, .045 * math.sin(i * 2.4) * (i / 14) ** .5, .016 + .006 * (i % 3)), (.016, .011, .009), (0, 0, i * 50), 8, 6) for i in range(14)], at(c, k=k), 1)


def candle(s, c, h=.10):
    """Vela en una botella vieja, con su chorreado."""
    x, y, z = c
    s.bottle((x, y, z), .2)
    piece(s, 'vela', M.plain('#e8d6ac', .15, .6), lambda bm: [lathe(bm, [(0, .17), (.030, .172), (.020, .20), (.014, .22), (.013, .22 + h), (0, .22 + h)], seg=14)] + [ell(bm, (.026 * math.cos(t), .026 * math.sin(t), .17 - .02 * (i % 3)), (.008, .008, .03), seg=8, rings=6) for i, t in enumerate(TAU * j / 5 for j in range(5))], at(c), .9)
    s.glow(lambda bm: ell(bm, (x, y, z + .245 + h), (.010, .010, .024), seg=10, rings=8), '#ffc860')
    s.light('POINT', (x, y, z + .27 + h), '#ffa84a', 5, size=.03)


def napkins(s, c, turn=0):
    piece(s, 'servilletero', M.plain('#8f1f22', .2, .4), lambda bm: [box(bm, (0, y, .05), (.11, .008, .10), bevel=.003) for y in (-.03, .03)] + [box(bm, (0, 0, .004), (.11, .07, .008), bevel=.002)], at(c, turn), .9)
    piece(s, 'servilletas', M.plain('#ece3cf', .08, .9, dirt=.2), lambda bm: [box(bm, (.002 * (i % 3), -.02 + .008 * i, .055 + .002 * (i % 2)), (.10, .004, .095), bevel=0) for i in range(6)], at(c, turn), .9)


def jar(s, c, color, k=1.0):
    piece(s, 'frasco', M.plain(color, .35, .35, 18), lambda bm: lathe(bm, [(0, 0), (.05, 0), (.056, .012), (.056, .11), (.042, .13), (.042, .14), (0, .14)], seg=22), at(c, k=k), .8)
    piece(s, 'tapa', M.plain('#5a3a20', .3, .5), lambda bm: lathe(bm, [(.046, .134), (.048, .138), (.048, .158), (.044, .163), (0, .163)], seg=22), at(c, k=k), .8)


def radio(s, c, turn=0):
    m = at(c, turn)
    piece(s, 'radio', M.wood('#6b2f18', 'x'), lambda bm: box(bm, (0, 0, .11), (.38, .15, .22), bevel=.03, segs=4), m, 1.1)
    piece(s, 'parlante', M.plain('#c9a468', .3, .9, 60), lambda bm: [box(bm, (-.07, -.077, .11), (.19, .006, .16), bevel=.002)] + [box(bm, (-.15 + .02 * i, -.081, .11), (.006, .006, .15), bevel=.001) for i in range(9)], m, 1.1)
    piece(s, 'perillas', M.plain('#e3cf9a', .1, .4), lambda bm: [tube(bm, [(.11, -.075, z), (.11, -.095, z)], .022, 16, 2) for z in (.07, .125)] + [tube(bm, [(.17, 0, .2), (.30, 0, .52)], .003, 6, 2)], m, 1)
    q = m @ V((.11, -.079, .175))
    s.glow(lambda bm: ell(bm, q, (.045, .045, .012), seg=12, rings=6), '#ffb85a', .6)


# ---------- En la pared ----------

def clock(s, c, face, k=1.0, tilt=0):
    m = at(c, face, tilt, k)
    flat = m @ Matrix.Rotation(math.radians(90), 4, 'X')
    piece(s, 'reloj', M.wood('#5a2a14', 'x'), lambda bm: lathe(bm, [(0, 0), (.19, 0), (.20, .02), (.19, .045), (.165, .045), (.16, .03), (0, .03)], seg=44), flat, 1.2)
    piece(s, 'esfera', M.plain('#e8d9b2', .12, .7, dirt=.35), lambda bm: lathe(bm, [(.16, .031), (0, .032)], seg=44), flat, 1.6)
    piece(s, 'agujas', M.plain('#1a1210', .1, .6, dirt=0), lambda bm: [box(bm, (.132 * math.sin(t), .132 * math.cos(t), .034), (.008, .026 if i % 3 == 0 else .013, .003), (0, 0, -math.degrees(t))) for i, t in enumerate(TAU * j / 12 for j in range(12))] + [box(bm, (.035, .030, .036), (.012, .10, .003), (0, 0, -50)), box(bm, (-.02, .055, .038), (.008, .13, .003), (0, 0, 20)), ell(bm, (0, 0, .038), .011, seg=10, rings=6)], flat, 1.6)


def hat(s, c, face, color='#c9a468', band='#8f1f22', tilt=0):
    """Sombrero de paja colgado de un clavo."""
    m = at(c, face, tilt) @ Matrix.Rotation(math.radians(82), 4, 'X')
    piece(s, 'sombrero', M.plain(color, .3, .85, 40), lambda bm: lathe(bm, [(0, .125), (.055, .13), (.085, .115), (.095, .03), (.12, .012), (.19, .018), (.20, .010), (.19, .004), (.10, 0), (0, 0)], seg=40), m, 1.1)
    piece(s, 'cinta', M.plain(band, .2, .7), lambda bm: lathe(bm, [(.0975, .030), (.093, .062)], seg=40), m, 1.1)


def ristra(s, c, n=22, kind='aji'):
    """Atado colgante de ajíes secos, ajos o choclos."""
    x, y, z = c
    r = s.rnd
    color = {'aji': '#a81a12', 'ajo': '#e4d8c0', 'choclo': '#e0a52a'}[kind]

    def fn(bm):
        for i in range(n):
            t, f = i * 2.4, i / n
            o = V((x + .032 * math.cos(t), y + .032 * math.sin(t), z - .06 - .5 * f))
            out = V((math.cos(t), math.sin(t), 0))
            if kind == 'aji':
                tube(bm, [o, o + out * .035 + V((0, 0, -.03)), o + out * .045 + V((0, 0, -.10 - .02 * r.random()))], [.010, .013, .002], 8, 5)
            elif kind == 'ajo':
                ell(bm, o + out * .015, (.028, .028, .025), seg=10, rings=8)
            else:
                ell(bm, o + out * .03 + V((0, 0, -.05)), (.022, .022, .075), (0, 0, 0), 10, 8)
    s.mesh('ristra', M.plain(color, .35, .5 if kind == 'aji' else .7, 25), fn, .9)
    s.mesh('soguilla', M.plain('#8a6a3a', .3), lambda bm: tube(bm, [(x, y, z + .06), (x, y, z - .56)], .007, 6, 2), .5)


def guitar(s, c, face, tilt=0, k=1.0, color='#c4661f'):
    """Charango (k chico) o guitarra, con su boca, clavijas y cuerdas."""
    m = at(c, face, tilt, k)
    flat = m @ Matrix.Rotation(math.radians(90), 4, 'X')

    def body(bm):
        out = [(.0, -.20), (.10, -.19), (.165, -.12), (.17, -.03), (.115, .06), (.105, .10), (.13, .17), (.11, .235), (.03, .26)]
        pts = spline([V((x, y, 0)) for x, y in out], 40)
        loop = [*pts, *[V((-p.x, p.y, 0)) for p in pts[::-1][:-1]]]
        rows = [[bm.verts.new((p.x * q, p.y * q, z)) for p in loop] for q, z in ((.985, .0), (1, .008), (1, .07), (.985, .078))]
        for A, B in zip(rows, rows[1:]):
            for i in range(len(loop)):
                j = (i + 1) % len(loop)
                bm.faces.new((A[i], A[j], B[j], B[i]))
        bm.faces.new(rows[0][::-1])
        bm.faces.new(rows[-1])
    piece(s, 'guitarra', M.wood(color, 'z', rough=.35), body, flat, 1.3)
    piece(s, 'boca', M.plain('#160b07', .1, dirt=0, edge=0), lambda bm: lathe(bm, [(.044, .0785), (0, .079)], (0, .09, 0), 24), flat, 1)
    piece(s, 'mastil', M.wood('#3a1d10', 'z'), lambda bm: [box(bm, (0, .43, .078), (.045, .46, .022), bevel=.004), box(bm, (0, .71, .070), (.072, .14, .02), bevel=.006), box(bm, (0, -.09, .084), (.11, .022, .012), bevel=.002)], flat, 1)
    piece(s, 'cuerdas', M.plain('#d8cfa8', .1, .3, dirt=0), lambda bm: [box(bm, (x, .29, .094), (.0014, .76, .0014)) for x in (-.014, -.005, .005, .014)] + [ell(bm, (sx * .046, y, .070), .009, seg=8, rings=6) for sx in (-1, 1) for y in (.67, .71, .75)], flat, .8)


def records(s, spots, face):
    """Discos de vinilo clavados en la pared."""
    for i, (c, color) in enumerate(spots):
        flat = at(c, face, i * 9) @ Matrix.Rotation(math.radians(90), 4, 'X')
        piece(s, 'disco', M.plain('#17141a', .15, .3, 60, dirt=.1), lambda bm: lathe(bm, [(0, 0), (.15, 0), (.152, .005), (.148, .008), (0, .008)], seg=44), flat, 1.2)
        piece(s, 'sello', M.plain(color, .15, .6), lambda bm: lathe(bm, [(.052, .009), (.008, .0095)], seg=30), flat, 1.2)


def dartboard(s, c, face):
    flat = at(c, face) @ Matrix.Rotation(math.radians(90), 4, 'X')
    piece(s, 'diana', M.plain('#1a1412', .2, .8), lambda bm: lathe(bm, [(0, 0), (.24, 0), (.245, .02), (.235, .03), (0, .03)], seg=40), flat, 1)
    for j, (r0, r1) in enumerate(((.03, .10), (.10, .115), (.115, .18), (.18, .195))):
        for k in (0, 1):
            col = (('#e6d6ae', '#231a16'), ('#b3201c', '#2a6b3a'))[j % 2][k]

            def wedge(bm, k=k, r0=r0, r1=r1):
                for i in range(k, 20, 2):
                    q = [TAU * (i + f / 3) / 20 for f in range(4)]
                    for a, b in zip(q, q[1:]):
                        bm.faces.new([bm.verts.new((r * math.cos(t), r * math.sin(t), .0312)) for r, t in ((r0, a), (r1, a), (r1, b), (r0, b))])
            ob = piece(s, 'gajos', M.plain(col, .15, .9, dirt=.2, edge=0), wedge, flat, 1.4)
            # Sueltos y planos, se orientan al azar: que miren todos al cuarto
            for p in ob.data.polygons:
                if p.normal.dot(flat.to_3x3().col[2]) < 0:
                    p.flip()
    piece(s, 'centro', M.plain('#b3201c', .1, .8), lambda bm: lathe(bm, [(.03, .032), (0, .033)], seg=20), flat, 1.4)
    piece(s, 'dardos', M.plain('#d8a83a', .2, .4), lambda bm: [(tube(bm, [(x, y, .03), (x + .01, y - .015, .15)], [.004, .008], 8, 3), box(bm, (x + .012, y - .018, .165), (.04, .003, .04), (0, 0, 45))) for x, y in ((.03, .05), (-.07, .02), (.11, -.09))], flat, .9)


def buntings(s, a, b, dip=.22, n=14, cols=('#d8262e', '#f2c230', '#2c8a4a', '#e85a9a', '#2f6fae', '#f08a2a')):
    """Papel picado colgado de a a b."""
    a, b = V(a), V(b)
    line = lambda t: a.lerp(b, t) - V((0, 0, dip * 4 * t * (1 - t)))
    s.mesh('soga', M.plain('#3a2a1c', .2), lambda bm: tube(bm, [line(i / 20) for i in range(21)], .005, 5), .4)
    for k, col in enumerate(cols):
        def flags(bm):
            for i in range(k, n, len(cols)):
                p, q = line((i + .1) / n), line((i + .9) / n)
                w = q - p
                h = .19
                top = [p, q]
                # Borde inferior en picos
                low = [p.lerp(q, f) - V((0, 0, h * (1 if j % 2 else .80))) for j, f in enumerate((1, .8, .6, .4, .2, 0))]
                f = bm.faces.new([bm.verts.new(x) for x in (*top, *low)])
                bmesh.ops.solidify(bm, geom=[f], thickness=.003)
        s.mesh('picado', M.plain(col, .12, .9, dirt=.1, edge=0), flags, .9)


# ---------- En el piso ----------

def rug(s, file, c, w, h, turn=0):
    """Tejido tendido en el piso, con flecos y una arruga."""
    m = at(c, turn)
    bm = bmesh.new()
    uv = bm.loops.layers.uv.new('img')
    N = 14
    g = [[bm.verts.new((w * (i / N - .5), h * (j / N - .5), .012 + .007 * math.sin(i * .9 + j * .35) * math.sin(j * .5))) for i in range(N + 1)] for j in range(N + 1)]
    for j in range(N):
        for i in range(N):
            f = bm.faces.new((g[j][i], g[j][i + 1], g[j + 1][i + 1], g[j + 1][i]))
            for l, (p, q) in zip(f.loops, ((i, j), (i + 1, j), (i + 1, j + 1), (i, j + 1))):
                l[uv].uv = (p / N, q / N)
    ob = from_bm('alfombra', bm)
    ob.data.transform(m)
    s.add(ob, M.picture(file, rough=.95, dirt=.4), 1.6)
    piece(s, 'flecos', M.plain('#d8c090', .3, .9), lambda bm: [tube(bm, [(w * (i / 40 - .5), sy * h / 2, .012), (w * (i / 40 - .5) + s.rnd.uniform(-.01, .01), sy * (h / 2 + .06), .006)], .005, 4, 2) for i in range(41) for sy in (-1, 1)], m, .6)


def litter(s, area, n=16):
    """Chapas, colillas y papeles: x0, x1, y0, y1."""
    r = s.rnd
    spot = lambda: (r.uniform(*area[:2]), r.uniform(*area[2:]))
    for color in ('#c8982f', '#a81f1c', '#d8d2c2'):
        s.mesh('chapas', M.plain(color, .2, .4), lambda bm: [lathe(bm, [(0, .012), (.013, .012), (.0165, .004), (.017, .001)], (*spot(), 0), 12) for _ in range(n // 3)], .8)

    def paper(bm):
        for _ in range(n // 5):
            x, y = spot()
            ell(bm, (x, y, .022), (.028, .024, .02), (r.random() * 90, r.random() * 90, 0), 8, 6)
    ob = s.mesh('papeles', M.plain('#d8ccb0', .2, .95), paper, .8)
    displace(ob, lambda co, n: .010 * fbm(co, 60))


def broom(s, c, lean, turn=0):
    """Escoba apoyada en la pared. lean: cuánto se inclina, en grados."""
    m = at(c, turn) @ Matrix.Rotation(math.radians(lean), 4, 'X')
    piece(s, 'palo', M.wood('#a8743a', 'z'), lambda bm: tube(bm, [(0, 0, .3), (0, 0, 1.45)], .013, 10, 3), m, .8)
    piece(s, 'paja', M.plain('#c79a4a', .5, .95, 40), lambda bm: [tube(bm, [(.0, 0, .34), (x * .6, y * .6, .18), (x, y, 0)], [.010, .012, .006], 5, 4) for x, y in ((.13 * (i / 13 - .5) * 2, .02 * math.sin(i * 2.1)) for i in range(14))] + [ell(bm, (0, 0, .30), (.05, .03, .05), seg=12, rings=8)], m, .9)


def backpack(s, c, turn=0, color='#2f5d7a'):
    m = at(c, turn)
    piece(s, 'mochila', M.plain(color, .3, .85, 14), lambda bm: [ell(bm, (0, 0, .22), (.17, .11, .22), seg=26, rings=18), ell(bm, (0, -.09, .14), (.12, .06, .10), seg=22, rings=14), ell(bm, (0, .0, .39), (.10, .07, .05), seg=18, rings=12)], m, 1.1, melt=.012, fluff=lambda co, n: .010 * fbm(co, 14))
    piece(s, 'tiras', M.plain('#1c1a22', .2, .8), lambda bm: [tube(bm, [(sx * .09, -.02, .43), (sx * .11, -.115, .33), (sx * .10, -.13, .20)], .011, 8, 8) for sx in (-1, 1)] + [tube(bm, [(-.05, 0, .43), (0, -.01, .49), (.05, 0, .43)], .010, 8, 10)], m, 1)


def speaker(s, c, turn=0):
    m = at(c, turn)
    piece(s, 'bafle', M.wood('#2a1712', 'z'), lambda bm: box(bm, (0, 0, .42), (.44, .36, .84), bevel=.015), m, 1)
    face = m @ Matrix.Translation((0, -.181, 0)) @ Matrix.Rotation(math.radians(90), 4, 'X')
    piece(s, 'conos', M.plain('#4a4448', .2, .6), lambda bm: [lathe(bm, [(r, 0), (r, .012), (r * .88, .014), (r * .80, .002), (r * .3, -.0), (r * .28, .012), (0, .02)], (0, z, 0), 32) for r, z in ((.16, .27), (.09, .60), (.045, .755))], face, 1.2)


# ---------- Del valle ----------

def torito(s, m, body='#dcc096', paint_='#9c2a1c'):
    """Torito de Pucará, de los que cuidan la casa desde el techo."""
    piece(s, 'torito', M.plain(body, .25, .6), lambda bm: [
        ell(bm, (0, 0, .115), (.058, .105, .060)), ell(bm, (0, -.055, .165), (.040, .045, .035)), ell(bm, (0, -.125, .150), (.036, .042, .036)), ell(bm, (0, -.165, .135), (.024, .022, .022)),
        *[ell(bm, (sx * .042, -.115, .165), (.022, .010, .011), (0, 0, sx * -20), 12, 8) for sx in (-1, 1)],
        *[tube(bm, [(sx * .034, y, .10), (sx * .036, y, 0)], [.024, .019], 14, 3) for sx in (-1, 1) for y in (-.062, .065)]], m, 1.6, melt=.006)
    piece(s, 'adornos', M.plain(paint_, .2, .6), lambda bm: [
        *[tube(bm, [(sx * .020, -.125, .178), (sx * .046, -.130, .195), (sx * .050, -.140, .225)], [.009, .008, .002], 10, 6) for sx in (-1, 1)],
        *[ring(bm, (sx * .056, .01, .125), .022, .0045, (1, 0, 0), 18, 6) for sx in (-1, 1)], ring(bm, (0, -.092, .150), .040, .005, (0, 1, .25), 24, 6),
        tube(bm, [(0, .100, .150), (0, .122, .11), (.01, .118, .05)], [.007, .006, .010], 8, 6)], m, 1.6)
    piece(s, 'ojos', M.plain('#16100d', .1, .4, dirt=0), lambda bm: [ell(bm, (sx * .028, -.142, .160), .007, seg=8, rings=6) for sx in (-1, 1)], m, 1.4)


def chicha_flag(s, m):
    """El palo con su plástico rojo amarrado: en el Cusco avisa que en esa casa hay chicha.
    Nace en la pared, en el origen, y sale en diagonal: hacia -X, hacia afuera (-Y) y hacia arriba."""
    tip = V((-.66, -.50, .40))
    along = tip.normalized()
    side = V((0, 0, 1)).cross(along).cross(along).normalized()  # el ancho de la bolsa, casi vertical
    out = along.cross(side)
    n = tip.length
    piece(s, 'palo', M.plain('#a81c1a', .3, .5, 20), lambda bm: tube(bm, [(.03, .04, -.02), tip * .5, tip * .98], [.016, .015, .013], 12, 8), m, 1)
    piece(s, 'atadura', M.plain('#ff8a7a', .2, .5), lambda bm: [ring(bm, along * (n * .72 + q), .019, .005, along, 16, 6) for q in (0, .011, .021)] + [ring(bm, along * n * .42, .0155, .004, along, 16, 6)], m, 1)

    # La bolsa: sale fruncida del amarre, se infla y termina en un borde con dos puntas
    def bag(bm):
        rows, N = [], 40
        for k in range(23):
            f = k / 22
            w = .024 + .185 * smooth(0, .8, f)
            th = .022 + .085 * math.sin(math.pi * min(1, f * 1.04)) ** .8
            row = []
            for i in range(N):
                a = TAU * i / N
                sx, sy = math.cos(a), math.sin(a)
                sx = math.copysign(abs(sx) ** .8, sx)
                pleat = 1 + .16 * math.cos(a * 9) * (1 - smooth(0, .45, f))
                go = .42 * f + .13 * f ** 3 * abs(sx) ** 2.5  # las puntas van más lejos que el borde
                row.append(bm.verts.new(along * (n * .74 + go) + side * (w * sx * pleat) + out * (th * sy * pleat)))
            rows.append(row)
        for A, B in zip(rows, rows[1:]):
            for i in range(N):
                bm.faces.new((A[i], A[(i + 1) % N], B[(i + 1) % N], B[i]))
        bm.faces.new(rows[-1])
        for i in range(9):  # el ruedo suelto, del otro lado del nudo
            a = TAU * i / 9
            q = side * math.cos(a) + out * math.sin(a)
            tube(bm, [along * n * .74, along * n * .69 + q * .032, along * n * .66 + q * .052], [.010, .020, .004], 6, 6, flat=.3)
    piece(s, 'bolsa', M.plain('#ff3a34', .35, .22, 7, dirt=.1, edge=.9), bag, m, 1.4, fluff=lambda co, n_: .012 * fbm(co, 8) + .014 * abs(fbm(co, 19)))


def pot(s, c, k=1.0, color='#a34a26'):
    """Raki de chicha, con dos asas y una greca pintada."""
    m = at(c, s.rnd.random() * 90, k=k)
    curve = spline([V((r, z, 0)) for r, z in ((0, 0), (.09, 0), (.17, .10), (.20, .22), (.17, .34), (.105, .42), (.10, .47), (.13, .51), (.115, .51), (.085, .46), (0, .44))], 40)
    prof = [(max(p.x, 0), p.y) for p in curve]
    piece(s, 'tinaja', M.plain(color, .35, .7), lambda bm: [lathe(bm, prof, seg=36)] + [ring(bm, (sx * .20, 0, .26), .048, .014, (0, 1, 0), 18, 8) for sx in (-1, 1)], m, 1)
    piece(s, 'greca', M.plain('#e8d2a0', .2, .8), lambda bm: [box(bm, ((.200 + .002) * math.cos(t), (.200 + .002) * math.sin(t), .235 + (.018 if i % 2 else -.018)), (.006, .030, .030), (0, 0, math.degrees(t))) for i, t in enumerate(TAU * j / 28 for j in range(28)) if abs(math.cos(t)) < .95], m, 1)


def firewood(s, c, turn=0, n=5):
    def logs(bm):
        for row in range(n):
            for i in range(n - row):
                x, z, off = (i - (n - row - 1) / 2) * .125, .06 + row * .108, s.rnd.uniform(-.03, .03)
                tube(bm, [(x, -.24 + off, z), (x, .24 + off, z)], .058, 11, 3)
    piece(s, 'lena', M.wood('#6b4426', 'y', var=.6), logs, at(c, turn), .9)


def brazier(s, c, k=1.0):
    """Brasero de barro con el carbón encendido."""
    x, y, z = c
    m = at(c, k=k)
    piece(s, 'brasero', M.plain('#5a3324', .4, .85), lambda bm: [lathe(bm, [(0, .16), (.12, .16), (.24, .30), (.27, .34), (.25, .35), (.21, .30), (0, .27)], seg=30)] + [tube(bm, [(.12 * math.cos(t), .12 * math.sin(t), .2), (.2 * math.cos(t), .2 * math.sin(t), 0)], .022, 10, 3) for t in (TAU * i / 3 for i in range(3))], m, .9)
    r = s.rnd
    coals = [((r.gauss(0, .075) * k), (r.gauss(0, .075) * k), r.random()) for _ in range(34)]
    s.mesh('carbon', M.plain('#1d1412', .4, .95), lambda bm: [ell(bm, (x + a, y + b, z + (.30 + .03 * h) * k), (.034 * k, .028 * k, .024 * k), (h * 90, 0, h * 200), 8, 6) for a, b, h in coals[:22]], .8)
    s.glow(lambda bm: [ell(bm, (x + a, y + b, z + (.292 + .03 * h) * k), (.034 * k, .030 * k, .026 * k), (0, h * 90, h * 100), 8, 6) for a, b, h in coals[22:]], '#ff5a1a', .8)
    s.light('POINT', (x, y, z + .5 * k), '#ff7a30', 26, size=.12)


def agave(s, c, k=1.0, leaf='#5a7a4a'):
    x, y, z = c

    def fn(bm):
        for i in range(22):
            t, f = i * 2.4, i / 22
            d, ln = V((math.cos(t), math.sin(t), 0)), k * (.62 - .25 * f)
            o = V((x, y, z))
            up = .25 + 1.1 * f
            tube(bm, [o, o + d * ln * .35 + V((0, 0, ln * up * .5)), o + d * ln * .75 + V((0, 0, ln * up * .85)), o + d * ln + V((0, 0, ln * up * 1.0))], [.022 * k, .045 * k, .032 * k, .002], 6, 7, flat=.30)
    s.mesh('maguey', M.plain(leaf, .35, .6, 8, edge=.9), fn, .8)


def plumes(s, spots, color, k=1.0):
    """Quinua en flor: tallo, hojas y su penacho de color."""
    r = s.rnd
    data = [(V(p), r.uniform(.75, 1.2) * k, r.uniform(-.08, .08), r.uniform(-.08, .08)) for p in spots]
    s.mesh('tallos', M.plain('#5f6a2a', .4, .9, dirt=0), lambda bm: [f for p, h, a, b in data for f in (
        tube(bm, [p, p + V((a, b, .5)) * h], .010 * h, 4, 2), bm.faces.new([bm.verts.new(p + V(q) * h) for q in ((0, 0, .15), (.10, .03, .27), (.02, 0, .30))]), bm.faces.new([bm.verts.new(p + V(q) * h) for q in ((0, 0, .22), (-.10, -.03, .34), (-.02, 0, .37))]))], .3)
    ob = s.mesh('quinua', M.plain(color, .45, .95, 9, dirt=.2), lambda bm: [ell(bm, p + V((a * 1.15, b * 1.15, .58)) * h, (.055 * h, .055 * h, .16 * h), (b * 200, a * 200, 0), 6, 5) for p, h, a, b in data], .4)
    displace(ob, lambda co, n: .022 * k * fbm(co, 18))


def birds(s, spots):
    """Cóndores a lo lejos: silueta de alas abiertas."""
    for c, w, bank in spots:
        c = V(c)
        u = V((-c.y, c.x, 0)).normalized()
        up = (V((0, 0, 1)) + u * bank).normalized()
        u = (u - up * u.dot(up)).normalized()
        bm = bmesh.new()
        top = [(-1, .10), (-.62, .26), (-.2, .10), (0, .13), (.2, .10), (.62, .26), (1, .10)]
        low = [(1, .02), (.6, .08), (.16, -.06), (0, -.20), (-.16, -.06), (-.6, .08), (-1, .02)]
        bm.faces.new([bm.verts.new(c + u * a * w + up * b * w) for a, b in (*top, *low)])
        ob = from_bm('condor', bm)
        paint(ob, hexc('#2a1a26'))
        s.sky.append(ob)


# ---------- Del Bar uni ----------

def teapot(s, c, color, turn=0, k=1.0):
    """Tetera de aluminio de color, de las que llegan a la mesa llenas de trago."""
    m = at(c, turn, k=k)
    piece(s, 'tetera', M.plain(color, .2, .2, dirt=.3, edge=1), lambda bm: [
        lathe(bm, [(0, 0), (.060, 0), (.078, .012), (.086, .035), (.076, .070), (.052, .094), (.046, .098), (.040, .108), (.014, .118), (0, .119)], seg=26),
        tube(bm, [(.070, 0, .035), (.105, 0, .055), (.122, 0, .092)], [.018, .012, .008], 10, 8)], m, 1.2)
    piece(s, 'asa', M.plain('#1c1a1c', .2, .4), lambda bm: [tube(bm, [(-.052, 0, .088), (-.050, 0, .150), (0, 0, .176), (.050, 0, .150), (.052, 0, .088)], .0055, 8, 14), ell(bm, (0, 0, .126), .011, seg=10, rings=8)], m, 1)


def tumbler(s, c, fill=.6, color='#c8b82c'):
    """Vaso con turbo, como los de la mesa."""
    piece(s, 'vaso', M.plain('#a9b0a8', .1, .2, dirt=.1), lambda bm: lathe(bm, [(0, 0), (.027, 0), (.037, .116), (.034, .116), (.025, .010), (0, .010)], seg=18), at(c), .7)
    if fill:
        piece(s, 'turbo', M.plain(color, .1, .4, dirt=0), lambda bm: lathe(bm, [(.0285, .004), (.0285 + .009 * fill, .1 * fill), (0, .1 * fill)], seg=18), at(c), .7)


def carboy(s, c, fill=.5, color='#c8b82c'):
    """Bidón de vidrio con tapa de lata. Aquí va opaco: el vidrio se finge con dos tonos."""
    m = at(c, k=1.25)
    top = .012 + .19 * fill
    if fill:
        piece(s, 'turbo', M.plain(color, .12, .3, dirt=.1), lambda bm: lathe(bm, [(0, 0), (.080, 0), (.089, .012), (.089, top)], seg=32), m, 1)
    piece(s, 'vidrio', M.plain('#8f9a98', .15, .15, dirt=.2, edge=.9), lambda bm: lathe(bm, [(.089, top), (.089, .15), (.082, .18), (.060, .205), (.057, .222)] if fill else [(0, 0), (.080, 0), (.089, .012), (.089, .15), (.082, .18), (.060, .205), (.057, .222)], seg=32), m, 1)
    piece(s, 'tapa', M.plain('#b9b3a6', .15, .3), lambda bm: lathe(bm, [(.062, .220), (.063, .243), (0, .245)], seg=32), m, 1)


def chair(s, c, turn=0):
    """Silla de madera con asiento y respaldo de cuerina negra. Mira a -Y."""
    m = at(c, turn)
    piece(s, 'silla', M.wood('#8a4f26', 'z'), lambda bm: [box(bm, (sx * .20, y, h / 2), (.05, .05, h), bevel=.010) for sx in (-1, 1) for y, h in ((-.19, .44), (.19, .90))]
          + [box(bm, (0, y, z), (.38, .03, .05), bevel=.006) for y in (-.19, .19) for z in (.40, .18)] + [box(bm, (sx * .20, 0, z), (.03, .36, .05), bevel=.006) for sx in (-1, 1) for z in (.40, .18)], m, .9)
    piece(s, 'cuerina', M.plain('#1b1719', .3, .3, 12, edge=.7), lambda bm: [box(bm, (0, 0, .455), (.43, .43, .07), bevel=.028, segs=4), box(bm, (0, .185, .755), (.37, .05, .23), bevel=.022, segs=4)], m, 1)


def round_table(s, c, h=.74, r=.42):
    m = at(c)
    piece(s, 'mesita', M.wood('#6e3d1c', 'x'), lambda bm: [lathe(bm, [(0, h), (r * .97, h), (r, h - .012), (r, h - .045), (r * .95, h - .055), (0, h - .055)], seg=44)], m, 1.2)
    piece(s, 'patas', M.wood('#5a3018', 'z'), lambda bm: [box(bm, (sx * .20, sy * .20, (h - .05) / 2), (.075, .075, h - .05), bevel=.010) for sx in (-1, 1) for sy in (-1, 1)] + [box(bm, (0, 0, .16), a, bevel=.006) for a in ((.40, .05, .05), (.05, .40, .05))], m, .8)


def drum(s, c):
    """Cilindro de petróleo pintado de negro, que hace de mesa."""
    piece(s, 'cilindro', M.plain('#1a191b', .4, .35, 8, edge=.9), lambda bm: lathe(bm, [(0, .86), (.27, .86), (.275, .875), (.29, .875), (.29, .85), (.282, .84), (.282, .60), (.292, .585), (.282, .57), (.282, .32), (.292, .305), (.282, .29), (.282, .03), (.29, .02), (.29, 0)], seg=44), at(c), 1)


def downlight(s, c, power=42, color='#ffe6c4'):
    """Foco empotrado en el cielo raso."""
    x, y, z = c
    s.mesh('aro_foco', M.plain('#d8d2c8', .1, .4), lambda bm: lathe(bm, [(.062, z - .001), (.085, z - .001), (.087, z - .010), (.066, z - .014), (.062, z - .004)], (x, y, 0), 28), .8)
    s.glow(lambda bm: lathe(bm, [(.062, z - .006), (0, z - .006)], (x, y, 0), 24), color)
    s.light('SPOT', (x, y, z - .03), color, power, size=.05, aim=(x, y, 0), spot=125, blend=.9)


def emergency_light(s, c, face):
    m = at(c, face)
    piece(s, 'emergencia', M.plain('#d6d0c6', .1, .5), lambda bm: [box(bm, (0, -.04, 0), (.24, .08, .12), bevel=.012)] + [tube(bm, [(sx * .075, -.04, .10), (sx * .080, -.085, .105)], [.042, .052], 20, 3) for sx in (-1, 1)] + [tube(bm, [(sx * .07, -.04, .05), (sx * .075, -.04, .09)], .010, 8, 2) for sx in (-1, 1)], m, 1)
    p = m @ V((.07, -.083, .02))
    s.glow(lambda bm: ell(bm, p, .008, seg=8, rings=6), '#ff3a2a')


def laptop(s, c, turn=0):
    m = at(c, turn)
    piece(s, 'laptop', M.plain('#17171a', .2, .4), lambda bm: [box(bm, (0, 0, .010), (.34, .23, .018), bevel=.004), box(bm, (0, .125, .125), (.34, .012, .23), (-14, 0, 0), bevel=.004)], m, 1.1)


def long_table(s, c, w=.78, length=1.7, h=.74):
    """Mesa larga de tablas, a lo largo de Y."""
    m = at(c)
    piece(s, 'mesa_larga', M.wood('#7a4522', 'y', .13, paxis='x'), lambda bm: box(bm, (0, 0, h - .025), (w, length, .05), bevel=.012), m, 1.2)
    piece(s, 'patas', M.wood('#5a3018', 'z'), lambda bm: [box(bm, (sx * (w / 2 - .09), sy * (length / 2 - .14), (h - .05) / 2), (.07, .07, h - .05), bevel=.008) for sx in (-1, 1) for sy in (-1, 1)]
          + [box(bm, (0, sy * (length / 2 - .14), .20), (w - .2, .045, .05), bevel=.005) for sy in (-1, 1)] + [box(bm, (0, 0, .20), (.05, length - .3, .05), bevel=.005)], m, .7)


def bench(s, c, length=1.6, h=.47):
    """Sillón largo sin espaldar: cuerina sobre un marco de madera."""
    m = at(c)
    piece(s, 'cuerina', M.plain('#c8962c', .22, .35, 12, edge=.7), lambda bm: box(bm, (0, 0, h - .06), (.40, length, .12), bevel=.035, segs=4), m, 1)
    piece(s, 'marco', M.wood('#4a2814', 'y'), lambda bm: [box(bm, (0, 0, h - .15), (.36, length - .06, .06), bevel=.006)] + [box(bm, (sx * .15, sy * (length / 2 - .1), (h - .17) / 2), (.05, .05, h - .17), bevel=.006) for sx in (-1, 1) for sy in (-1, 1)], m, .7)


def leafy(color, scale=30):
    """Follaje: manchas de hojas claras y huecos oscuros, para que no parezca plastilina."""
    g = M.G('follaje')
    c = hexc(color)
    big, leaf = g.noise(scale * .16, 4), g.n('TexVoronoi', {'Vector': g.pos.outputs['Position'], 'Scale': scale}).outputs[0]
    col = g.mix(g.ramp(big, .3, .7), c * .55, c * 1.35)
    col = g.mix(g.ramp(leaf, .1, .75), g.mix(1.0, col, (1.7, 1.6, 1.1), 'MULTIPLY'), g.mix(1.0, col, (.35, .4, .4), 'MULTIPLY'))
    return g.finish(col, .9, g.math('SUBTRACT', 1, leaf), .8, dirt=.65, edge=0, dirt_dist=.25)


def street_tree(s, c, k=1.0, leaf='#3a6a2a'):
    """Árbol de vereda: tronco que se abre en ramas y copa ancha."""
    r, c = s.rnd, V(c)
    tips = []

    def wood(bm):
        fork = c + V((r.uniform(-.1, .1), 0, 1.7 * k))
        tube(bm, [c, c.lerp(fork, .5) + V((.06, 0, 0)), fork], [.20 * k, .15 * k, .14 * k], 9, 6)
        for i in range(5):
            a = i * 1.26 + r.uniform(-.2, .2)
            tip = fork + V((math.cos(a) * r.uniform(.7, 1.2), math.sin(a) * r.uniform(.6, 1.0), r.uniform(1.2, 2.0))) * k
            tips.append(tip)
            tube(bm, [fork, fork.lerp(tip, .5) + V((0, 0, .12 * k)), tip], [.10 * k, .07 * k, .035 * k], 7, 6)
    s.mesh('tronco', M.wood('#4a3626', 'z'), wood, .35)

    def crown(bm):
        for tip in tips:
            for _ in range(9):
                ell(bm, tip + V((r.gauss(0, .52), r.gauss(0, .46), r.gauss(.15, .38))) * k, r.uniform(.22, .48) * k, seg=11, rings=8)
    ob = s.mesh('copa', leafy(leaf, 17), crown, .45)
    displace(ob, lambda co, n: .14 * k * fbm(co, 3) + .13 * k * fbm(co, 11))


# ---------- De la casa de campo ----------

def sapo(s, c, turn=0, k=1.0):
    """Mesa del juego de sapo: patas torneadas, cajón, tablero negro con huecos y el sapo de bronce
    con la boca abierta. Se juega desde -Y."""
    m = at(c, turn, k=k)
    old = lambda ax: M.wood('#a08a6c', ax, var=.35)
    w, h = .31, .74
    leg = [(.030, 0), (.022, .03), (.034, .07), (.022, .11), (.036, .16), (.036, .20), (.024, .24), (.030, .34), (.024, .44), (.036, .48), (.036, .52), (.022, .55), (.034, .585)]

    def frame(bm):
        for sx in (-1, 1):
            for sy in (-1, 1):
                lathe(bm, leg, (sx * (w - .035), sy * (w - .035), 0), 12)
                box(bm, (sx * (w - .035), sy * (w - .035), .66), (.07, .07, .15), bevel=.006)
            box(bm, (sx * (w - .035), 0, .18), (.035, .52, .045), bevel=.005)
        box(bm, (0, 0, .18), (.52, .035, .045), bevel=.005)
        for sy in (-1, 1):
            box(bm, (0, sy * (w - .02), .66), (.56, .03, .15), bevel=.004)
        for sx in (-1, 1):
            box(bm, (sx * (w - .02), 0, .66), (.03, .56, .15), bevel=.004)
    piece(s, 'sapo_mueble', old('z'), frame, m, 1.3)
    piece(s, 'sapo_cajon', M.wood('#c08a4a', 'x'), lambda bm: box(bm, (0, -w - .002, .655), (.42, .03, .10), bevel=.006), m, 1.5)
    bronze = M.plain('#b8893a', .35, .3, 18, edge=.9)
    piece(s, 'sapo_jaladera', bronze, lambda bm: tube(bm, [(-.06, -w - .012, .655), (-.05, -w - .045, .655), (.05, -w - .045, .655), (.06, -w - .012, .655)], .008, 8, 10), m, 1.4)

    # Costados que bajan en curva y respaldo redondo
    def flat(bm, pts, axis, thick):
        f = bm.faces.new([bm.verts.new(p) for p in pts])
        r = bmesh.ops.extrude_face_region(bm, geom=[f])
        bmesh.ops.translate(bm, verts=[v for v in r['geom'] if isinstance(v, bmesh.types.BMVert)], vec=V(axis) * thick)

    def sides(bm):
        for sx in (-1, 1):
            arc = [(sx * w, -w - .01 + .62 * i / 14, h + .03 + .20 * smooth(0, .75, i / 14)) for i in range(15)]
            flat(bm, [(sx * w, -w - .01, h - .08), *arc, (sx * w, w, h - .08)], (sx, 0, 0), .024)
    piece(s, 'sapo_costados', old('y'), sides, m, 1.3)
    dark = M.plain('#5a5556', .3, .75, 14, edge=.8)
    arc = [(w * math.cos(t), w + .012, h + .30 + w * 1.05 * math.sin(t)) for t in (math.pi * i / 22 for i in range(23))]
    piece(s, 'sapo_respaldo', dark, lambda bm: flat(bm, [(w, w + .012, h - .08), *arc, (-w, w + .012, h - .08)], (0, 1, 0), .022), m, 1.4)
    piece(s, 'sapo_tablero', M.plain('#8a8784', .3, .6, 10, edge=.7), lambda bm: [box(bm, (0, 0, h), (.62, .62, .025), bevel=.004)], m, 1.5)
    piece(s, 'sapo_canto', dark, lambda bm: box(bm, (0, -w - .012, h - .005), (.66, .03, .05), bevel=.005), m, 1.3)
    z = h + .0135
    disc = lambda bm, x, y, r: lathe(bm, [(r, z), (0, z)], (x, y, 0), 20)
    holes = [(-.20, .17), (0, .22), (.20, .17), (-.20, .02), (.20, .02)]
    slots = (-.17, 0, .17)

    def pits(bm):
        for x, y in holes:
            disc(bm, x, y, .043)
        for x in slots:
            box(bm, (x, -.17, z), (.085, .075, .002))
        for zz, half in ((h + .20, False), (h + .37, True)):  # los dos del respaldo
            pts = [(.036 * math.cos(t), w + .009, zz + .036 * math.sin(t)) for t in ((math.pi if half else TAU) * i / 18 for i in range(19 if half else 18))]
            bm.faces.new([bm.verts.new(p) for p in pts])
    ob = piece(s, 'sapo_huecos', M.plain('#0b0908', .1, .9, dirt=0, edge=0), pits, m, 1.4)
    for p in ob.data.polygons:  # planos sueltos: que miren al que juega
        if p.normal.dot(m.to_3x3() @ V((0, -.7, .7))) < 0:
            p.flip()
    piece(s, 'sapo_aros', bronze, lambda bm: [ring(bm, (x, y, z), .045, .004, (0, 0, 1), 20, 6) for x, y in holes] + [box(bm, (x, -.138, z + .022), (.078, .005, .05), (-28, 0, 0), bevel=.001) for x in slots]
          + [ring(bm, (0, w + .008, h + .20), .038, .004, (0, 1, 0), 20, 6)], m, 1.4)
    # El sapo
    piece(s, 'sapo', bronze, lambda bm: [
        ell(bm, (0, .045, z + .050), (.052, .068, .040), (18, 0, 0)), ell(bm, (0, -.012, z + .082), (.047, .040, .026), (22, 0, 0)), ell(bm, (0, -.010, z + .046), (.043, .036, .014), (-12, 0, 0)),
        *[ell(bm, (sx * .026, .004, z + .106), .013, seg=12, rings=8) for sx in (-1, 1)],
        *[tube(bm, [(sx * .040, .075, z + .045), (sx * .080, .060, z + .040), (sx * .074, .020, z + .006), (sx * .090, .000, z + .004)], [.020, .017, .011, .010], 10, 10) for sx in (-1, 1)],
        *[tube(bm, [(sx * .034, .010, z + .040), (sx * .056, -.012, z + .022), (sx * .056, -.040, z + .004)], [.013, .010, .009], 10, 8) for sx in (-1, 1)]], m, 1.8, melt=.0045)
    piece(s, 'sapo_boca', M.plain('#0b0908', .1, .9, dirt=0, edge=0), lambda bm: ell(bm, (0, -.030, z + .063), (.036, .026, .013), (8, 0, 0), 16, 10), m, 1.4)
    piece(s, 'sapo_fichas', bronze, lambda bm: [lathe(bm, [(0, .005), (.017, .005), (.019, .003), (.019, 0)], (x, y, z), 14) for x, y in ((.09, -.24), (-.10, -.09), (.10, .10), (-.05, -.25))], m, 1.4)


def hammock(s, c, turn=0):
    """Hamaca en su armazón, bajo una sombrilla."""
    m = at(c, turn)
    piece(s, 'armazon', M.plain('#4a3a2c', .3, .5), lambda bm: [tube(bm, [(-1.25, 0, 1.0), (-.85, 0, .10), (.85, 0, .10), (1.25, 0, 1.0)], .028, 10, 22)] + [tube(bm, [(sx * .75, -.45, .03), (sx * .75, .45, .03)], .026, 8, 2) for sx in (-1, 1)], m, .9)

    def cloth(bm):
        rows = []
        for i in range(21):
            f = i / 20
            u = 2 * f - 1
            wd = .10 + .30 * (1 - u * u) ** .6
            rows.append([bm.verts.new((u * 1.18, wd * v, .96 - .50 * (1 - u * u) + .10 * v * v * (1 - u * u))) for v in (-1, -.6, -.2, .2, .6, 1)])
        fs = [bm.faces.new((A[j], A[j + 1], B[j + 1], B[j])) for A, B in zip(rows, rows[1:]) for j in range(5)]
        bmesh.ops.solidify(bm, geom=fs, thickness=.018)
    ob = piece(s, 'hamaca', M.plain('#d8b070', .15, .9, 30), cloth, m, 1.1)
    ob.data.materials.append(M.plain('#b8322c', .15, .9, 30))
    for p in ob.data.polygons:
        p.material_index = int((m.inverted() @ p.center).x * 9 + 40) % 3 == 0
    piece(s, 'cojin', M.plain('#2f6f8a', .2, .9, 20), lambda bm: ell(bm, (.72, 0, .82), (.16, .24, .08), (0, -34, 0), 18, 12), m, 1)
    piece(s, 'mastil', M.wood('#a87a44', 'z'), lambda bm: tube(bm, [(-.1, .85, 0), (-.1, .85, 2.55)], .028, 10, 3), m, .8)

    def shade(bm):
        N, tip = 8, bm.verts.new((-.1, .85, 2.62))
        rim = [bm.verts.new((-.1 + 1.45 * math.cos(TAU * i / N), .85 + 1.45 * math.sin(TAU * i / N), 2.12)) for i in range(N)]
        hem = [bm.verts.new(v.co + V((0, 0, -.14))) for v in rim]
        fs = [bm.faces.new((tip, rim[i], rim[(i + 1) % N])) for i in range(N)] + [bm.faces.new((rim[i], hem[i], hem[(i + 1) % N], rim[(i + 1) % N])) for i in range(N)]
        bmesh.ops.solidify(bm, geom=fs, thickness=.012)
    piece(s, 'sombrilla', M.plain('#e8d8b4', .10, .9, 6, dirt=.2), shade, m, .8)


def eucalyptus(s, c, k=1.0):
    """Eucalipto: tronco alto y pelado, con el follaje en mechones arriba."""
    r, c = s.rnd, V(c)
    H = 8.6 * k
    lean = V((r.uniform(-.4, .4), r.uniform(-.4, .4), 0))
    on = lambda f: c + V((0, 0, H * f)) + lean * f * f
    tufts = []
    for i in range(13):
        f = .36 + .62 * i / 12
        a, out = i * 2.4, (1.15 * (1 - f) + .30) * k
        tufts.append((on(f), on(f) + V((math.cos(a) * out, math.sin(a) * out, .30 * k)), (.62 - .28 * f) * k))
    s.mesh('tronco', M.wood('#b89a7a', 'z', var=.35), lambda bm: [tube(bm, [on(i / 5) for i in range(6)], [.17 * k, .13 * k, .10 * k, .07 * k, .04 * k, .02 * k], 8, 8)] + [tube(bm, [a, a.lerp(b, .8)], [.035 * k, .015 * k], 5, 3) for a, b, _ in tufts], .3)

    def crown(bm):
        for _, b, q in tufts:
            for _ in range(9):
                ell(bm, b + V((r.gauss(0, .24), r.gauss(0, .24), r.gauss(0, .28))) * k, (q * r.uniform(.30, .55), q * r.uniform(.30, .55), q * r.uniform(.45, .85)), (r.uniform(-30, 30), r.uniform(-30, 30), 0), 8, 6)
    ob = s.mesh('copa', leafy('#58754a', 20), crown, .3)
    displace(ob, lambda co, n: .09 * k * fbm(co, 5) + .10 * k * fbm(co, 15))


def far_trees(s, spots):
    """Árboles lejanos: un bulto cada uno, unos en punta y otros redondos."""
    r = s.rnd

    def crowns(bm):
        for x, y, z, k in spots:
            tall = r.random() < .45
            for _ in range(2 if tall else 3):
                w = (.45 if tall else .75) * k
                ell(bm, (x + r.gauss(0, .25), y + r.gauss(0, .25), z + (1.7 if tall else .9) * k + r.uniform(-.3, .4)), (w, w, w * (2.6 if tall else 1.0)), seg=8, rings=6)
    ob = s.mesh('arboleda', leafy('#3f5a2a', 5), crowns, .22)
    displace(ob, lambda co, n: .22 * fbm(co, 1.6) + .12 * fbm(co, 5))


def maize(s, spots):
    """Matas de maíz: tallo, hojas arqueadas y su penacho."""
    r = s.rnd

    def leaves(bm):
        for p in spots:
            o, h = V(p), r.uniform(1.15, 1.6)
            tube(bm, [o, o + V((r.uniform(-.05, .05), r.uniform(-.05, .05), h))], [.018, .009], 4, 2)
            for i in range(6):
                a, z = i * 2.6 + r.random(), h * (.22 + .12 * i)
                u, w = V((math.cos(a), math.sin(a), 0)), V((-math.sin(a), math.cos(a), 0)) * .032
                q, e = o + V((0, 0, z)), .42 * h * .7
                mid = q + u * e * .55 + V((0, 0, .16))
                bm.faces.new([bm.verts.new(x) for x in (q, mid - w, q + u * e + V((0, 0, -.02)), mid + w)])
    s.mesh('maiz', M.plain('#7a9a3a', .4, .8, 5, dirt=0, edge=0), leaves, .5)
    s.mesh('penacho', M.plain('#d8b85a', .3, .9, dirt=0), lambda bm: [ell(bm, V(p) + V((0, 0, 1.5)), (.03, .03, .13), seg=5, rings=4) for p in spots[::2]], .5)
