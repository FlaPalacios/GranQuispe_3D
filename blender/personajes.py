"""Los cuatro personajes de Gran Quispe. Uso:

  blender -b --factory-startup --python personajes.py -- <1-4> <carpeta de trabajo> [vista]

Con `vista` solo esculpe y renderiza una vista previa, sin hornear ni exportar.
Con `anima` parte del .blend ya horneado y rehace solo las animaciones y el GLB.
"""
import math
import os
import random
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import bpy
from lib import *  # noqa: F403
from cuerpo import SEAM, Doll

TAU = math.tau


def skin_fn(d, base, blush, blush_pts, extra=None):
    base, blush = hexc(base), hexc(blush)

    def fn(co, n):
        p = co - d.head
        c = base * (1 + .10 * fbm(co, 22) + .05 * fbm(co, 90))
        for q, r, k in blush_pts:
            c = mix(c, blush, k * blob_at(p, q, r))
        if extra:
            c = extra(p, n, c)
        return c
    return fn


def fib(n, zmin):
    for i in range(n):
        z = 1 - (1 - zmin) * (i + .5) / n
        a = i * 2.399963
        r = math.sqrt(1 - z * z)
        yield V((r * math.cos(a), r * math.sin(a), z))


def on_head(d, dirv, c=(0, 0.0, .2)):
    o = d.h(*c)
    hit = d.bvh.ray_cast(o + dirv * .6, -dirv)[0]
    return (hit or o + dirv * .15) - d.head


def wrinkle(t, co, k=1.0):
    """Arrugas de una manga: pocas en el brazo y pliegues cruzados donde dobla el codo."""
    bend = smooth(.34, .45, t) * smooth(.64, .53, t)
    return k * (.0035 * fbm(co, 15) + .0030 * bend * math.sin(t * 84 + 5 * fbm(co, 9)))


# ---------- 1. Alancito, el chibolo hincha ----------

def alancito():
    d = Doll(dict(neck_z=1.0, neck_len=.04, shoulder_w=.135, shoulder_z=.955, shoulder_r=.042, upper=.225, fore=.225, hip_z=.55))
    skin = skin_fn(d, '#cf8650', '#c8402a', [((.085, -.1, .125), .04, .5), ((-.085, -.1, .125), .04, .5), ((0, -.19, .155), .025, .45), ((.17, 0, .165), .035, .5), ((-.17, 0, .165), .035, .5)],
                   lambda p, n, c: mix(c, hexc('#7d3b2c'), .12 * max(blob_at(p, (.062, -.13, .2), .042), blob_at(p, (-.062, -.13, .2), .042))))

    def ears(co, n):
        p = co - d.head
        return -.010 * (blob_at(p, (.176, -.02, .165), .02) + blob_at(p, (-.176, -.02, .165), .02))
    d.build_head([((0, .012, .225), (.15, .145, .135)), ((0, -.03, .115), (.108, .105, .08)), ((0, -.095, .05), (.036, .032, .028)),
                  ((.07, -.062, .125), (.05, .05, .042)), ((-.07, -.062, .125), (.05, .05, .042)), ((0, -.165, .155), (.019, .032, .017)), ((0, -.185, .158), (.02, .017, .015)),
                  ((.165, 0, .168), (.017, .036, .05), (0, 14, 25)), ((-.165, 0, .168), (.017, .036, .05), (0, -14, -25))], skin, neck_r=.031, detail=ears)
    d.eyes(.062, -.102, .198, .043, '#4a2a16', 40, hexc('#a85f3a'), size=1.0)
    ink = hexc('#1d120e')
    d.brows([(.022, .252), (.06, .272), (.108, .262)], [.006, .0115, .003], ink)
    hair = lambda co, n: hexc('#2a1a14') * (1 + .6 * fbm(co, 30)) + V((.03, .012, .004)) * max(n.z, 0)
    d.hair_shell(lambda p: (p.z - .215) + .62 * (p.y + .055) + (.0 if p.y > -.05 else .0), hair, .016)
    rnd = random.Random(7)
    sp = []
    for v in fib(96, -.35):
        if v.y < -.35 and v.z < .62:
            continue
        if v.z < -.1 and v.y < .35:
            continue
        r = on_head(d, v)
        if abs(r.x) > .13 and r.z < .2:
            continue
        w = V((rnd.uniform(-.5, .5), rnd.uniform(-.7, .25), rnd.uniform(0, .5)))
        sp.append((r, v * .75 + w * .75 + V((0, .15, .1)), rnd.uniform(.07, .115), rnd.uniform(.021, .031), rnd.uniform(.0, .06)))
    for i in range(11):  # cerquillo despeinado
        x = -.115 + .023 * i
        r = on_head(d, V((x * 4.6, -.75, .74)))
        sp.append((r, V((rnd.uniform(-.45, .3), -.62, -.35)), rnd.uniform(.05, .08), .019, rnd.uniform(.02, .045)))
    d.clumps(sp, hair, 5200)
    lip = hexc('#9c4a35')
    d.mouth(.088, {'base': dict(w=.045, c=.012, tilt=.006, up=.002, op=.004, tf=.9),
                   'sonrisa': dict(w=.064, c=.026, tilt=.004, up=.004, op=.03, tf=.62, dz=-.004),
                   'triste': dict(w=.04, c=-.016, up=.006, op=.002, tf=.9, dz=.004),
                   'abierta': dict(w=.028, c=.002, up=.01, op=.03, tf=.25, dz=-.002),
                   'mueca': dict(w=.055, c=-.006, up=.01, op=.013, tf=1)}, lip)
    red, white = hexc('#b8231d'), hexc('#efe6d2')

    def jersey(co, n):
        c = red * (1 + .22 * fbm(co, 14) + .12 * math.sin(co.x * 420) * math.sin(co.z * 420))
        if co.y < 0.02 and abs((co.x * .72 + (co.z - .76))) < .021:
            c = white.copy()
        if co.y < 0 and co.x > 0:  # estrella inventada en vez de un escudo real
            q = V((co.x - .066, 0, co.z - .895))
            a = math.atan2(q.x, q.z)
            if q.length < .021 * (.62 + .38 * math.cos(5 * a)):
                c = hexc('#f2c230')
        return c

    def folds(co, n):
        return .006 * fbm(V((co.x * 1.2, co.y, co.z * .5)), 11) + .0012 * math.sin(co.x * 420) * math.sin(co.z * 420)
    def sleeve(t, co, n, g):
        if t > .40:
            return white.copy()
        c = red * (1 + .2 * fbm(co, 14))
        return white.copy() if abs(abs(g) - 13) < 4.5 else c
    cut = dict(radii=[.044, .048, .052], color=sleeve, end=.43, fn=lambda t, co, n: wrinkle(t, co) + .0025 * smooth(.395, .40, t))
    d.torso([((0, .02, .9), (.125, .078, .1)), ((0, .015, .76), (.112, .08, .13)), ((0, .02, .6), (.125, .1, .09)), ((0, .03, .965), (.07, .055, .04))], jersey, cut, folds)
    d.arms(**cut, start=SEAM - .035, name='manga', tris=420)
    d.arms([.028, .029, .0275, .0295, .0265, .0225, .0205], lambda t, co, n, g: skin(co, n), .2, 1.03, .6)
    d.hands(skin, .92)
    d.cloth('cuello', lambda bm: ring(bm, d.neck + V((0, -.006, -.010)), .045, .0125, (0, -.35, 1), squash=(1, 1.12)), lambda co, n: white * (1 + .15 * math.sin(math.atan2(co.x, co.y) * 60)), tris=360)
    d.legs(lambda co, n: hexc('#24324f') * (1 + .3 * fbm(co, 12)), hexc('#d9d0bd'), r=.06)
    return d


# ---------- 2. Doña Buricia ----------

def buricia():
    d = Doll(dict(neck_z=1.0, neck_len=.045, shoulder_w=.158, shoulder_z=.94, shoulder_r=.056, upper=.225, fore=.225, hip_z=.55, lean=-.03))
    wr = hexc('#8a4a34')

    def wrinkles(p, n, c):
        c = mix(c, hexc('#7a3f3c'), .2 * max(blob_at(p, (.06, -.13, .165), .035), blob_at(p, (-.06, -.13, .165), .035)))
        for s in (1, -1):
            q = V((p.x * s, p.y, p.z))
            t = (q.z - .075) / .06
            if 0 < t < 1 and q.y < 0:
                c = mix(c, wr, .7 * math.exp(-((q.x - .058 + .02 * t) / .004) ** 2))
            if q.x > .1 and q.y < -.02:
                c = mix(c, wr, .4 * max(0, math.sin((q.z - .18 + q.x * .4) * 330)) ** 4 * blob_at(q, (.12, -.08, .18), .03))
        if p.z > .245 and p.y < 0:
            c = mix(c, wr, .5 * max(0, math.sin((p.z + .1 * p.x * p.x * 8) * 420)) ** 8)
        return c
    skin = skin_fn(d, '#c98a5e', '#b8483a', [((.08, -.1, .11), .04, .5), ((-.08, -.1, .11), .04, .5), ((0, -.19, .13), .03, .45)], wrinkles)

    def det(co, n):
        p = co - d.head
        v = 0
        for s in (1, -1):
            q = V((p.x * s, p.y, p.z))
            t = (q.z - .075) / .06
            if 0 < t < 1 and q.y < 0:
                v -= .005 * math.exp(-((q.x - .058 + .02 * t) / .0055) ** 2)
        if p.z > .245 and p.y < 0:
            v -= .0016 * max(0, math.sin((p.z + .1 * p.x * p.x * 8) * 420)) ** 6
        return v
    d.build_head([((0, .012, .2), (.138, .14, .13)), ((0, -.03, .093), (.120, .108, .078)), ((0, -.105, .035), (.036, .036, .027)), ((.074, -.066, .088), (.053, .050, .046)), ((-.074, -.066, .088), (.053, .050, .046)),
                  ((0, -.055, .018), (.072, .062, .036)), ((0, -.068, .135), (.05, .058, .05)), ((.14, .01, .14), (.015, .03, .042), (0, 10, 20)), ((-.14, .01, .14), (.015, .03, .042), (0, -10, -20))], skin, neck_r=.040, detail=det,
                 nose=dict(cuts=[(.222, -.118, .010), (.198, -.137, .011), (.176, -.152, .0125), (.158, -.170, .0145), (.143, -.187, .0175), (.130, -.196, .020), (.120, -.191, .020), (.112, -.172, .018), (.105, -.145, .015), (.098, -.110, .012)],
                           wing=(.0170, -.158, .1235, .0118), hole=(.0095, -.168, .1105)))
    d.eyes(.057, -.106, .172, .036, '#3a2417', 22, hexc('#a4664a'), size=1.0, squint=-34)
    grey = hexc('#8f8790')
    d.brows([(.02, .222), (.058, .24), (.1, .222)], [.004, .006, .002], hexc('#57494b'))

    def comb(co, n):
        p = co - d.head
        a = math.atan2(p.x, p.y - .045)
        return grey * (.86 + .26 * math.sin(a * 34 + 2 * fbm(co, 8)) + .2 * fbm(co, 20))
    d.hair_shell(lambda p: (p.z - .222) + .85 * (p.y + .05) + .55 * max(abs(p.x) - .06, 0) * (1 if p.y > -.09 else .2), comb, .017,
                 groove=lambda p: .0026 * math.sin(math.atan2(p.x, p.y - .045) * 34), tris=1500)

    def bun(bm):
        ell(bm, d.h(0, .045, .36), (.072, .068, .058), (12, 0, 0), 64, 48)
        ring(bm, d.h(0, .038, .318), .05, .017, (0, .2, 1))

    def swirl(co, n):
        p = co - d.h(0, .045, .36)
        return .005 * math.sin(math.atan2(p.y, p.x) * 6 + p.z * 90)
    d.cloth('mono', bun, lambda co, n: grey * (.85 + .35 * math.sin(math.atan2((co - d.h(0, .045, .36)).y, (co - d.h(0, .045, .36)).x) * 6 + (co.z - d.head.z - .36) * 90)), .7, 900, swirl, group='head')
    rnd = random.Random(3)
    d.clumps([(on_head(d, V((s * 1, -.12 + .1 * i, -.05 - .1 * i))), V((s * .25, -.15, -1)), rnd.uniform(.05, .08), .006, 0) for s in (1, -1) for i in range(3)], comb, 300)
    # Lentes redondos caídos sobre la nariz
    gold, frame = hexc('#d99a2b'), hexc('#16100e')

    def glasses(bm):
        for s in (1, -1):
            c = d.h(s * .056, -.158, .138)
            ring(bm, c, .037, .0042, (s * .12, -1, .12))
            tube(bm, [d.h(s * .092, -.155, .143), d.h(s * .13, -.1, .15), d.h(s * .148, .01, .165)], .0034, 8, 14)
        tube(bm, [d.h(-.021, -.168, .143), d.h(0, -.186, .151), d.h(.021, -.168, .143)], .004, 8, 10)
    d.cloth('lentes', glasses, frame, .25, 900, group='head')
    d.cloth('aretes', lambda bm: [ell(bm, d.h(s * .152, -.005, .083), .0165) for s in (1, -1)], gold, .2, 220, group='head')
    d.mouth(.062, {'base': dict(w=.036, c=.006, tilt=-.005, up=.001, op=.002, tf=.5),
                   'sonrisa': dict(w=.052, c=.02, up=.003, op=.022, tf=.5),
                   'triste': dict(w=.034, c=-.013, up=.004, op=.002, tf=.5, dz=.002),
                   'abierta': dict(w=.026, c=0, up=.008, op=.025, tf=.25),
                   'mueca': dict(w=.043, c=-.007, up=.007, op=.01, tf=1)}, hexc('#96413d'))
    wine, beige, navy = hexc('#6b1b30'), hexc('#b89a6c'), hexc('#1c1c30')
    edge = lambda co: .03 + .13 * smooth(.98, .62, co.z) * .55  # borde de la chompa abierta

    def knit_h(x, z):
        """Trenzas: columnas con ochos."""
        u = (x / .034) % 1
        w = abs(u - .5) * 2
        braid = max(math.sin(z * 190 + (3.1 if u > .5 else 0)), 0) * (1 - w)
        rib = .35 * abs(math.sin(x * 330)) * smooth(.6, .9, w)
        return braid * .8 + rib

    def body_d(co, n):
        base = .006 * fbm(co, 9)
        if co.y > 0.02 or abs(co.x) > edge(co):
            return base + .011 + .0052 * knit_h(co.x if abs(n.y) > .5 else co.y, co.z)
        return base

    def body_c(co, n):
        if co.y > 0.02 or abs(co.x) > edge(co):
            return wine * (.62 + .75 * knit_h(co.x if abs(n.y) > .5 else co.y, co.z) + .15 * fbm(co, 20))
        if co.z > .80 and abs(co.x) > (.98 - co.z) * .28 or co.z > .93:  # blusa con florcitas
            gx, gz = (co.x + 5) / .03, (co.z + (.015 if int((co.x + 5) / .03) % 2 else 0)) / .03
            q = V((gx % 1 - .5, gz % 1 - .5, 0))
            return hexc('#c98b3a') if q.length < .30 * (.65 + .35 * math.cos(5 * math.atan2(q.y, q.x))) else navy.copy()
        return beige * (.85 + .25 * abs(math.sin(co.x * 300)) + .15 * fbm(co, 24))

    def kn(t, co, n):
        return .5 + .5 * math.sin(t * 95) * (1 if n.y < 0 else -1)
    cut = dict(radii=[.056, .061, .059, .054, .050, .044, .038], end=.985, color=lambda t, co, n, g: wine * (.6 + .55 * kn(t, co, n) if t < .9 else .7 + .4 * abs(math.sin(math.atan2(n.x, n.y) * 14))),
               fn=lambda t, co, n: wrinkle(t, co) + (.0035 * kn(t, co, n) if t < .9 else -.002 + .002 * abs(math.sin(math.atan2(n.x, n.y) * 14))))
    d.torso([((0, .015, .87), (.158, .112, .11)), ((0, -.024, .735), (.182, .152, .135)), ((0, .012, .6), (.196, .148, .095)), ((0, .035, .95), (.095, .075, .052)), ((.062, -.055, .825), (.072, .062, .066)), ((-.062, -.055, .825), (.072, .062, .066))], body_c, cut, body_d, .95)
    d.cloth('solapa', lambda bm: tube(bm, [d.chest(-.115, .66, .008), d.chest(-.075, .8, .01), d.chest(-.05, .9, .012), d.neck + V((-.066, .015, -.02)), d.neck + V((0, .072, .0)), d.neck + V((.066, .015, -.02)), d.chest(.05, .9, .012), d.chest(.075, .8, .01), d.chest(.115, .66, .008)], [.013, .017, .019, .021, .023, .021, .019, .017, .013], 24, 120),
            lambda co, n: wine * (.75 + .4 * abs(math.sin((co.x + co.z) * 260))), .95, 700, lambda co, n: .002 * abs(math.sin((co.x + co.z) * 260)))
    d.cloth('botones2', lambda bm: [ell(bm, d.chest(.004, z, .004), (.0125, .006, .0125)) for z in (.86, .785, .71)], hexc('#3b2316'), .35, 200)

    d.arms(**cut, start=SEAM - .035, rough=.95, name='manga', tris=800)
    d.hands(skin, .9)
    d.legs(lambda co, n: hexc('#2b2230') * (1 + .3 * fbm(co, 12)), hexc('#1a1212'), r=.096)
    return d


# ---------- 3. Don Cucho, el oficinista ----------

def cucho():
    d = Doll(dict(neck_z=1.05, neck_len=.055, shoulder_w=.165, shoulder_z=1.0, shoulder_r=.045, upper=.245, fore=.24, hip_z=.55))
    stub = hexc('#6d4636')

    def ext(p, n, c):
        c = mix(c, hexc('#6a3a4a'), .3 * max(blob_at(p, (.055, -.135, .165), .032), blob_at(p, (-.055, -.135, .165), .032)))
        if p.z < .1 and p.y < .02:
            c = mix(c, stub, .35 * smooth(.1, .06, p.z) * smooth(-.02, .02, p.z) * (.6 + .4 * math.sin(p.x * 900) * math.sin(p.z * 900)))
        return c
    skin = skin_fn(d, '#cb8450', '#c04a32', [((.07, -.1, .125), .036, .45), ((-.07, -.1, .125), .036, .45), ((0, -.19, .14), .028, .55)], ext)
    d.build_head([((0, .01, .225), (.125, .135, .13)), ((0, -.03, .11), (.092, .1, .09)), ((0, -.09, .035), (.042, .036, .032)), ((.056, -.062, .125), (.042, .045, .04)), ((-.056, -.062, .125), (.042, .045, .04)),
                  ((0, -.15, .175), (.014, .03, .04)), ((0, -.175, .142), (.021, .034, .018)), ((.138, .005, .16), (.015, .034, .048), (0, 12, 25)), ((-.138, .005, .16), (.015, .034, .048), (0, -12, -25))], skin, neck_r=.033)
    d.eyes(.052, -.1, .19, .037, '#3f2616', 8, hexc('#9a5a44'), size=.92, squint=-30)
    d.brows([(.018, .25), (.055, .272), (.098, .25)], [.007, .011, .003], hexc('#1b110e'), .008)
    hair = lambda co, n: hexc('#241813') * (1 + .6 * fbm(co, 30)) + V((.03, .014, .006)) * max(n.z, 0)
    d.hair_shell(lambda p: (p.z - .228) + .68 * (p.y + .05), hair, .015)
    rnd = random.Random(12)
    sp = []
    for v in fib(80, -.2):
        if v.y < -.35 and v.z < .66 or (v.z < 0 and v.y < .4):
            continue
        r = on_head(d, v)
        if abs(r.x) > .115 and r.z < .2:
            continue
        w = V((.55 + rnd.uniform(-.4, .4), rnd.uniform(-.6, .1), rnd.uniform(-.1, .35)))
        sp.append((r, v * .7 + w * .75, rnd.uniform(.06, .1), rnd.uniform(.02, .029), rnd.uniform(.01, .055)))
    for i in range(9):
        x = -.09 + .022 * i
        sp.append((on_head(d, V((x * 5, -.72, .78))), V((.55 + rnd.uniform(-.3, .3), -.5, -.15)), rnd.uniform(.05, .075), .018, .035))
    d.clumps(sp, hair, 5200)
    d.mouth(.08, {'base': dict(w=.045, c=.011, tilt=.007, up=.001, op=.005, tf=.9),
                  'sonrisa': dict(w=.056, c=.022, tilt=.004, up=.003, op=.026, tf=.6),
                  'triste': dict(w=.04, c=-.013, up=.005, op=.002, tf=.9, dz=.003),
                  'abierta': dict(w=.027, c=0, up=.01, op=.03, tf=.25),
                  'mueca': dict(w=.048, c=-.006, up=.008, op=.012, tf=1)}, hexc('#9a4d3a'))
    shirt = hexc('#d9cdb4')

    def sc(co, n):
        c = shirt * (1 + .14 * fbm(co, 10) + .03 * math.sin(co.x * 700))
        if co.y < 0 and abs(co.x - .001) < .0016:
            c = c * .5
        return c

    def sd(co, n):
        return .011 * fbm(V((co.x * 1.3, co.y, co.z * .55)), 9) + (.0028 if co.y < 0 and abs(co.x) < .016 else 0)
    # Mangas remangadas hasta el codo, con dos vueltas de tela
    roll = lambda t: smooth(.495, .505, t) * (.0045 + .0022 * abs(math.sin((t - .5) * 62)))
    cut = dict(radii=[.046, .047, .048, .046, .044, .043], end=.60, color=lambda t, co, n, g: shirt * (1 + .15 * fbm(co, 12)) * (.93 if t > .5 else 1), fn=lambda t, co, n: wrinkle(t, co) + roll(t))
    d.torso([((0, .02, .93), (.15, .085, .105)), ((0, .015, .78), (.125, .088, .14)), ((0, .02, .6), (.13, .1, .09)), ((0, .03, 1.0), (.085, .06, .05))], sc, cut, sd)

    def collar(bm):
        ring(bm, d.neck + V((0, .004, -.018)), .048, .012, (0, -.4, 1), flat=1.5)
        for s in (1, -1):
            tube(bm, [d.neck + V((s * .045, -.025, -.016)), d.chest(s * .042, d.neck.z - .055, .014), d.chest(s * .06, d.neck.z - .095, .008)], [.02, .024, .003], 16, 20, flat=.28)
    d.cloth('cuello', collar, lambda co, n: shirt * 1.05, tris=700)
    navy, stripe = hexc('#20274a'), hexc('#4a5fa0')

    def tie(bm):
        z0 = d.neck.z - .068
        ell(bm, d.chest(0, z0, .012), (.018, .014, .017))
        zs = [z0 - .012, z0 - .09, z0 - .2, z0 - .28, z0 - .315]
        tube(bm, [d.chest(.012 * i * .5, z, .009) for i, z in enumerate(zs)], [.012, .021, .03, .034, .002], 20, 40, flat=.22)
    d.cloth('corbata', tie, lambda co, n: stripe if (co.x + co.z * 1.1) % .034 < .006 else navy * (1 + .2 * fbm(co, 40)), .6, 500, uv=1.4)
    d.cloth('botones3', lambda bm: [ell(bm, d.chest(0, z, .005), (.007, .004, .007)) for z in (.66,)], hexc('#8a7a60'), .4, 60)
    d.arms(**cut, start=SEAM - .035, name='manga', tris=620)
    d.arms([.030, .032, .0335, .031, .0275, .024, .022], lambda t, co, n, g: skin(co, n), .45, 1.03, .6)
    a = d.arm['L']
    wp = a['wrist'] - a['dir'] * .022

    def watch(bm):
        ring(bm, wp, .0265, .0075, a['dir'], flat=.5)
        m = a['hand'].to_3x3()
        n0 = m @ V((0, 0, 1))
        tube(bm, [wp + n0 * .024, wp + n0 * .034], .0175, 24, 4)
    d.cloth('reloj', watch, lambda co, n: hexc('#c9a35a') if (co - wp).length > .032 else hexc('#1b1613'), .3, 420, weights=lambda co: {'roll.L': 1})
    d.hands(skin, 1.0)
    d.legs(lambda co, n: hexc('#22263a') * (1 + .3 * fbm(co, 12)), hexc('#15100e'), r=.07)
    return d


# ---------- 4. Don Dago, el chofer ----------

def dago():
    d = Doll(dict(neck_z=1.02, neck_len=.045, shoulder_w=.2, shoulder_z=.97, shoulder_r=.062, upper=.245, fore=.24, hip_z=.55, lean=-.01))
    stub = hexc('#4a342c')

    def ext(p, n, c):
        c = mix(c, hexc('#7a3b32'), .2 * max(blob_at(p, (.055, -.135, .165), .035), blob_at(p, (-.055, -.135, .165), .035)))
        t = smooth(.125, .075, p.z + abs(p.x) * -.12) * smooth(.1, .0, p.y)
        c = mix(c, stub, .55 * t * (.65 + .35 * math.sin(p.x * 1000) * math.sin(p.z * 1000 + p.y * 700)))
        return c
    skin = skin_fn(d, '#bd7443', '#b23a26', [((.085, -.1, .13), .045, .5), ((-.085, -.1, .13), .045, .5), ((0, -.2, .145), .04, .6)], ext)
    d.build_head([((0, .012, .21), (.135, .14, .12)), ((0, -.02, .1), (.138, .118, .09)), ((0, -.085, .035), (.066, .05, .04)), ((.084, -.06, .105), (.055, .055, .052)), ((-.084, -.06, .105), (.055, .055, .052)),
                  ((0, -.068, .15), (.062, .062, .058)),
                  ((.15, .01, .15), (.017, .035, .046), (0, 8, 25)), ((-.15, .01, .15), (.017, .035, .046), (0, -8, -25))], skin, neck_r=.056,
                 nose=dict(cuts=[(.240, -.116, .013), (.215, -.140, .014), (.195, -.160, .0165), (.176, -.186, .022), (.160, -.204, .0275), (.147, -.210, .031), (.136, -.204, .031), (.127, -.186, .028), (.120, -.152, .022), (.114, -.115, .016)],
                           wing=(.0275, -.165, .139, .0170), hole=(.014, -.180, .1245)))
    d.eyes(.056, -.108, .188, .034, '#38210f', 14, hexc('#96523a'), size=1.02, squint=-32)
    ink = hexc('#17100e')
    d.brows([(.016, .232), (.055, .25), (.105, .232)], [.009, .0145, .005], ink, .008)
    hair = lambda co, n: ink * (1 + .8 * fbm(co, 30))
    d.hair_shell(lambda p: min(.235 - p.z, p.y - .03, p.z - .055, (.139 - abs(p.x)) if p.y < .055 else 1), hair, .013, tris=500)
    rnd = random.Random(5)
    d.clumps([(on_head(d, V((s * (1 - .13 * i), .12 + .17 * i, -.28))), V((s * .12, .12, -1)), rnd.uniform(.035, .05), .019, 0) for s in (1, -1) for i in range(7)], hair, 900)
    blue, dblue = hexc('#33476e'), hexc('#22304d')

    def cap_c(co, n):
        p = co - d.head
        a = math.atan2(p.x, p.y)
        seam = abs(((a / TAU * 6) % 1) - .5) > .488
        return blue * (.55 if seam else 1) * (1 + .3 * fbm(co, 12) + .06 * math.sin(co.x * 600) * math.sin(co.z * 600))
    d.hair_shell(lambda p: (p.z - .243) + .16 * (p.y + .1), cap_c, .03, tris=900, name='gorra', rough=.9)

    def visor(bm):
        pts = [d.h(.115 * math.sin(a), -.075 - .115 * math.cos(a) * 1.05, .262 + .012 * math.cos(a) - .03 * math.sin(a) ** 2) for a in (math.radians(x) for x in range(-90, 91, 12))]
        inner = [d.h(.112 * math.sin(a), -.045 - .06 * math.cos(a), .268 - .012 * math.sin(a) ** 2) for a in (math.radians(x) for x in range(-90, 91, 12))]
        up, lo = [], []
        for r in range(6):
            f = r / 5
            up.append([bm.verts.new(i_.lerp(p, f) + V((0, 0, .006 * math.sin(f * math.pi)))) for i_, p in zip(inner, pts)])
            lo.append([bm.verts.new(i_.lerp(p, f) + V((0, 0, -.009 + .006 * math.sin(f * math.pi)))) for i_, p in zip(inner, pts)])
        for g in (up, lo):
            for a, b in zip(g, g[1:]):
                for i in range(len(a) - 1):
                    bm.faces.new((a[i], a[i + 1], b[i + 1], b[i]) if g is up else (a[i], b[i], b[i + 1], a[i + 1]))
        for i in range(len(pts) - 1):
            bm.faces.new((up[-1][i], up[-1][i + 1], lo[-1][i + 1], lo[-1][i]))
        for i in (0, -1):
            for r in range(5):
                bm.faces.new((up[r][i], up[r + 1][i], lo[r + 1][i], lo[r][i]))
    d.cloth('visera', visor, lambda co, n: dblue * (1 + .2 * fbm(co, 14)) * (1 if (co - d.h(0, -.06, .26)).length < .108 or (co - d.h(0, -.06, .26)).length > .112 else .5), .85, 420, sub=2, group='head')
    d.cloth('boton_gorra', lambda bm: ell(bm, d.h(0, .012, .362), (.012, .012, .007)), dblue, .8, 60, group='head')
    # Bigotazo

    def stache(bm):
        for s in (1, -1):
            tube(bm, [d.face(s * .002, .117, .012), d.face(s * .03, .114, .016), d.face(s * .062, .1, .013), d.face(s * .088, .083, .008)], [.014, .0205, .016, .002], 20, 40, flat=.8)
    d.cloth('bigote', stache, lambda co, n: ink * (1 + .9 * math.sin(co.x * 1100 + co.z * 700)), .8, 500, lambda co, n: .0018 * math.sin(co.x * 1100 + co.z * 700), group='head', uv=1.3)
    d.cloth('palito', lambda bm: tube(bm, [d.face(-.05, .073, -.01), d.face(-.05, .073, 0) + V((-.045, -.055, .004))], .0028, 8, 4), hexc('#d9b36a'), .7, 40, group='head')
    d.mouth(.07, {'base': dict(w=.042, c=.002, tilt=-.007, up=.001, op=.004, tf=.5),
                  'sonrisa': dict(w=.06, c=.018, up=.0, op=.032, tf=.45, dz=-.002),
                  'triste': dict(w=.04, c=-.014, up=.002, op=.003, tf=.5),
                  'abierta': dict(w=.032, c=0, up=.004, op=.034, tf=.2),
                  'mueca': dict(w=.052, c=-.007, up=.002, op=.016, tf=1)}, hexc('#8f4432'))
    cream, jack = hexc('#cdb98f'), hexc('#2f4064')
    edge = lambda z: .055 + .07 * smooth(.95, .62, z)
    vneck = lambda co: (co.z - .845) * .42

    def tc(co, n):
        if co.y > .03 or abs(co.x) > edge(co.z):
            c = jack * (1 + .28 * fbm(co, 11) + .07 * math.sin(co.x * 520) * math.sin(co.z * 520))
            if co.y < 0 and .80 < co.z < .9 and abs(abs(co.x) - .165) < .04 and (abs(co.z - .885) < .0022 or abs(co.z - .876) < .0022):
                c = hexc('#c08a3c')
            return c
        if co.z > .845 and abs(co.x) < vneck(co):  # pecho peludo
            c = skin(co, n)
            return mix(c, ink, .55 * max(0, math.sin(co.x * 700 + 3 * fbm(co, 50)) * math.sin(co.z * 420)) * smooth(.84, .88, co.z))
        return cream * (1 + .16 * fbm(co, 10)) * (.55 if abs(co.x) < .0016 else 1)

    def td(co, n):
        f = .008 * fbm(V((co.x * 1.2, co.y, co.z * .6)), 9)
        if co.y > .03 or abs(co.x) > edge(co.z):
            pocket = .004 if co.y < 0 and .80 < co.z < .9 and abs(abs(co.x) - .165) < .04 else 0
            return f + .015 + pocket
        return -.004 if co.z > .845 and abs(co.x) < vneck(co) else f

    def js(t, co, n, g):
        c = jack * (1 + .28 * fbm(co, 12))
        if .04 < t and (abs(g - 8) < 1.6 or abs(g + 4) < 1.6):
            c = hexc('#c08a3c')
        return c * (.8 if t > .92 else 1)
    cut = dict(radii=[.062, .064, .062, .058, .055, .050, .045], end=.985, color=js, fn=lambda t, co, n: wrinkle(t, co, .8) + .003 * smooth(.915, .925, t))
    d.torso([((0, .02, .9), (.19, .115, .115)), ((0, -.05, .73), (.185, .165, .145)), ((0, .015, .6), (.185, .14, .09)), ((0, .04, .97), (.115, .08, .055))], tc, cut, td)

    def lapel(bm):
        for s in (1, -1):
            tube(bm, [d.neck + V((s * .01, .078, .004)), d.neck + V((s * .068, .03, -.002)), d.chest(s * .078, .93, .02), d.chest(s * .098, .84, .015)], [.026, .032, .036, .003], 18, 40, flat=.3)
    d.cloth('solapas', lapel, lambda co, n: jack * (1.12 + .2 * fbm(co, 14)), tris=700)

    def scollar(bm):
        for s in (1, -1):
            tube(bm, [d.neck + V((s * .058, -.008, -.018)), d.chest(s * .052, .945, .012), d.chest(s * .062, .875, .009)], [.018, .022, .003], 16, 24, flat=.3)
    d.cloth('cuello', scollar, lambda co, n: cream * 1.08, tris=400)
    d.cloth('botones4', lambda bm: [ell(bm, d.chest(.0, z, .005), (.0085, .005, .0085)) for z in (.82, .755, .69, .63)], hexc('#7c5a35'), .4, 180)

    d.arms(**cut, start=SEAM - .035, rough=.85, name='manga', tris=800)
    d.hands(skin, 1.12)
    d.legs(lambda co, n: hexc('#3a3230') * (1 + .3 * fbm(co, 12)), hexc('#17110f'), r=.09, hip_w=.1)
    return d


BUILD = {1: alancito, 2: buricia, 3: cucho, 4: dago}
NAMES = {1: 'alancito', 2: 'buricia', 3: 'cucho', 4: 'dago'}

if __name__ == '__main__':
    args = sys.argv[sys.argv.index('--') + 1:]
    who, work = int(args[0]), args[1]
    os.makedirs(work, exist_ok=True)
    if 'anima' in args:
        import rig
        bpy.ops.wm.open_mainfile(filepath=f'{work}/{NAMES[who]}.blend')
        rig.animate(NAMES[who], who, work)
        sys.exit()
    reset()
    doll = BUILD[who]()
    highs = [p[0] for p in doll.parts]
    lows = [p[1] for p in doll.parts]
    if 'vista' in args:
        for o in lows:
            o.hide_render = True
        m = attr_material('m_col', 'Col', emit=False)
        for o in [*highs, doll.mouth_ob]:
            set_mat(o, m)
        z = doll.head.z
        preview(f'{work}/v{who}_frente.png', (-.35, -1.9, z + .15), (0, 0, z - .05), (640, 800), 55)
        preview(f'{work}/v{who}_cara.png', (.45, -1.0, z + .25), (0, 0, z + .17), (640, 640), 60)
        preview(f'{work}/v{who}_perfil.png', (1.15, -.12, z + .17), (0, -.06, z + .15), (640, 640), 70)
        w = doll.arm['L']['wrist']
        preview(f'{work}/v{who}_mano.png', w + V((.35, -.35, .30)), w + V((.05, -.02, -.06)), (640, 640), 75)
        print('VISTA LISTA')
    else:
        import rig
        rig.finish(doll, NAMES[who], who, work)
