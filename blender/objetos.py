"""Mesa, cubilete, dado, banco y utilería de mesa. Uso:

  blender -b --factory-startup --python objetos.py -- <carpeta de trabajo>
"""
import math
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import bmesh
import bpy
import materiales as M
from lib import *  # noqa: F403

TAU = math.tau
HERE = os.path.dirname(os.path.abspath(__file__))


def bake_object(ob, size, name, work, ao=.55, angle=62, samples=16):
    """Hornea color, rugosidad y normales de los materiales procedurales del propio objeto."""
    sc = bpy.context.scene
    sc.cycles.samples = samples
    for i in range(len(ob.data.polygons) and 1):
        ob.data.uv_layers.new(name='bake')
        ob.data.uv_layers.active = ob.data.uv_layers['bake']
        ob.data.uv_layers['bake'].active_render = True
    select([ob])
    bpy.ops.object.mode_set(mode='EDIT')
    bpy.ops.mesh.select_all(action='SELECT')
    bpy.ops.uv.smart_project(angle_limit=math.radians(angle), island_margin=.004)
    bpy.ops.object.mode_set(mode='OBJECT')
    imgs = {'color': new_image(f'{name}_color', size), 'rough': new_image(f'{name}_rough', size, (.8, .8, .8, 1), True), 'normal': new_image(f'{name}_normal', size, (.5, .5, 1, 1), True)}
    nodes = []
    for slot in ob.material_slots:
        n = slot.material.node_tree.nodes.new('ShaderNodeTexImage')
        slot.material.node_tree.nodes.active = n
        nodes.append(n)
    for kind, bt in (('color', 'DIFFUSE'), ('rough', 'ROUGHNESS'), ('normal', 'NORMAL')):
        for n in nodes:
            n.image = imgs[kind]
        kw = dict(pass_filter={'COLOR'}) if kind == 'color' else {}
        bpy.ops.object.bake(type=bt, use_clear=False, margin=6, **kw)
    mat = final_material(name, imgs, work)
    for layer in [l.name for l in ob.data.uv_layers if l.name != 'bake']:
        ob.data.uv_layers.remove(ob.data.uv_layers[layer])
    set_mat(ob, mat)
    for p in ob.data.polygons:
        p.material_index = 0
    return ob


def obj(name, mat, fn, sub=0):
    bm = bmesh.new()
    fn(bm)
    ob = recalc(from_bm(name, bm))
    if sub:
        subdiv(ob, sub)
    set_mat(ob, mat)
    return ob


def top_wood():
    """Tablero de madera oscura, gastado por los vasos, con una chakana y una greca talladas."""
    g = M.G('tablero')
    sep = g.n('SeparateXYZ', {0: g.pos.outputs['Position']})
    x, y = sep.outputs[0], sep.outputs[1]
    c = hexc('#4a2915')
    # Tablas a lo largo de x, cada una con su tono y su veta corrida
    u = g.math('DIVIDE', y, .172)
    cell = g.math('FLOOR', u)
    rnd = g.n('TexWhiteNoise', {'W': cell}, noise_dimensions='1D').outputs[0]
    v = g.n('CombineXYZ', {0: g.math('ADD', g.math('MULTIPLY', x, .10), g.math('MULTIPLY', rnd, 9)), 1: y, 2: 0})
    grain = g.n('TexNoise', {'Vector': v, 'Scale': 34, 'Detail': 7, 'Distortion': .9}).outputs[0]
    pore = g.n('TexNoise', {'Vector': v, 'Scale': 190, 'Detail': 3}).outputs[0]
    n = g.noise(5, 6)
    col = g.mix(g.ramp(grain, .34, .66), c * .42, c * 1.6)
    col = g.mix(g.ramp(pore, .56, .70, 0, .6), col, c * .22)
    col = g.mix(1.0, col, g.n('CombineColor', {i: g.math('ADD', g.math('MULTIPLY', rnd, .45), .76) for i in range(3)}), 'MULTIPLY')
    line = g.ramp(g.math('ABSOLUTE', g.math('SUBTRACT', g.math('FRACT', u), .5)), .486, .496)
    col = g.mix(line, col, c * .07)
    ax, ay = g.math('ABSOLUTE', x), g.math('ABSOLUTE', y)

    def chakana(s):
        a = [g.math('MULTIPLY', g.math('LESS_THAN', ax, w * s), g.math('LESS_THAN', ay, h * s)) for w, h in ((.36, 1), (.68, .68), (1, .36))]
        return g.math('MAXIMUM', g.math('MAXIMUM', a[0], a[1]), a[2])
    r = g.math('SQRT', g.math('ADD', g.math('MULTIPLY', x, x), g.math('MULTIPLY', y, y)))
    ring_ = lambda a, b: g.math('MULTIPLY', g.math('GREATER_THAN', r, a), g.math('LESS_THAN', r, b))
    fr = g.math('FRACT', g.math('MULTIPLY', g.math('ARCTAN2', y, x), 48 / TAU))
    # Greca escalonada alrededor
    step = g.math('ADD', .705, g.math('MULTIPLY', g.math('ADD', g.math('GREATER_THAN', fr, .33), g.math('GREATER_THAN', fr, .66)), .014))
    gre = g.math('MULTIPLY', g.math('GREATER_THAN', r, step), g.math('LESS_THAN', r, g.math('ADD', step, .010)))
    cut = g.math('MAXIMUM', g.math('MAXIMUM', g.math('SUBTRACT', chakana(.215), chakana(.200)), gre), g.math('MAXIMUM', ring_(.682, .686), ring_(.758, .762)))
    # Lo tallado va quemado: más oscuro que la tabla, sin color
    col = g.mix(g.math('MULTIPLY', cut, g.ramp(g.noise(22, 4), .3, .5, .55, .92)), col, c * .10)
    # El barniz se gastó al centro, y quedaron las marcas de los vasos
    col = g.mix(g.math('MULTIPLY', g.ramp(r, .75, .1, 0, .35), g.ramp(n, .42, .62)), col, c * 2.1)
    for i, (px, py, rr) in enumerate([(.42, .33, .040), (.47, .29, .040), (-.5, .2, .037), (-.18, -.52, .041), (.3, -.45, .038), (-.36, -.30, .040), (.05, .50, .037)]):
        d = g.math('SQRT', g.math('ADD', g.math('POWER', g.math('SUBTRACT', x, px), 2), g.math('POWER', g.math('SUBTRACT', y, py), 2)))
        col = g.mix(g.math('MULTIPLY', g.math('MULTIPLY', g.math('LESS_THAN', g.math('ABSOLUTE', g.math('SUBTRACT', d, rr)), .0028), g.ramp(n, .3, .6)), .6), col, c * .18)
    rough = g.math('ADD', .46, g.math('MULTIPLY', n, .25))
    h = g.math('SUBTRACT', g.math('MULTIPLY', grain, .5), g.math('MULTIPLY', g.math('MAXIMUM', line, cut), 1.6))
    return g.finish(col, rough, h, .35, dirt=.45, edge=0, dirt_dist=.06)


def rim_wood():
    """Aro de madera en gajos, con la veta siguiendo la curva."""
    g = M.G('rim')
    sep = g.n('SeparateXYZ', {0: g.pos.outputs['Position']})
    x, y, z = sep.outputs
    r = g.math('SQRT', g.math('ADD', g.math('MULTIPLY', x, x), g.math('MULTIPLY', y, y)))
    a = g.math('MULTIPLY', g.math('ARCTAN2', y, x), 8 / TAU)
    v = g.n('CombineXYZ', {0: g.math('MULTIPLY', r, 9), 1: g.math('MULTIPLY', a, .9), 2: g.math('MULTIPLY', z, 9)})
    grain = g.n('TexNoise', {'Vector': v, 'Scale': 4, 'Detail': 7, 'Distortion': .8}).outputs[0]
    c = hexc('#5e3018')
    col = g.mix(g.ramp(grain, .35, .64), c * .4, c * 1.55)
    rnd = g.n('TexWhiteNoise', {'W': g.math('FLOOR', a)}, noise_dimensions='1D').outputs[0]
    col = g.mix(1.0, col, g.n('CombineColor', {i: g.math('ADD', g.math('MULTIPLY', rnd, .4), .78) for i in range(3)}), 'MULTIPLY')
    line = g.ramp(g.math('ABSOLUTE', g.math('SUBTRACT', g.math('FRACT', a), .5)), .494, .499)
    col = g.mix(line, col, c * .08)
    return g.finish(col, .42, g.math('SUBTRACT', grain, g.math('MULTIPLY', line, 2)), .3, edge=.6)


def table():
    parts = [
        obj('tablero', top_wood(), lambda bm: lathe(bm, [(0, .74)] + [(.79 * i / 12, .74) for i in range(1, 13)], seg=96)),
        obj('aro', rim_wood(), lambda bm: lathe(bm, [(.775, .735), (.779, .746), (.788, .750), (.892, .750), (.910, .744), (.916, .731), (.914, .70), (.90, .685), (.86, .68), (.80, .69), (.2, .69)], seg=96)),
        obj('tachuelas', M.plain('#c98f35', .3, .3, metal=.8), lambda bm: [ell(bm, (.915 * math.cos(t), .915 * math.sin(t), .717), (.009, .009, .009), seg=8, rings=5) for t in (TAU * i / 48 for i in range(48))]),
        obj('pie', M.wood('#4a2413', 'z'), lambda bm: [lathe(bm, [(.0, .69), (.2, .69), (.19, .62), (.09, .55), (.12, .45), (.15, .38), (.1, .28), (.08, .2), (.16, .12), (.17, .08), (0, .08)], seg=28)] +
            [tube(bm, [(.1 * math.cos(t), .1 * math.sin(t), .16), (.3 * math.cos(t), .3 * math.sin(t), .11), (.47 * math.cos(t), .47 * math.sin(t), .03)], [.05, .042, .05], 10, 10) for t in (TAU * (i + .5) / 4 for i in range(4))]),
    ]
    return join(parts, 'mesa')


def cup():
    """Cubilete boca abajo, todo de cuero: la boca en z=0 y la base arriba. Una costura a lo alto,
    líneas repujadas y la base cosida en redondo. Y del hueso = arriba."""
    H, R0, R1 = .165, .062, .049
    r = lambda z: R0 + (R1 - R0) * z / H
    hide, dark = M.leather('#8a4a22', .34, (.020, .036, .092, .106, .122)), M.leather('#43200f', .42)
    seam = -math.pi / 2  # la costura mira a -Y

    def body(bm):
        lathe(bm, [(r(0) - .003, .0005), (r(.002), .002), *[(r(z) + .0007 * math.sin(z * 70), z) for z in [.006 + .0118 * i for i in range(13)]], (r(.157) - .001, .157), (r(.157) - .006, .1572)], seg=72)

    def lap(bm):
        """La solapa donde se juntan los dos bordes del cuero: un labio grueso de arriba abajo."""
        for s0, s1, t in ((-.115, .012, .0021), (.012, .10, .0012)):
            g_ = [[bm.verts.new((math.cos(seam + a) * (r(z) + e), math.sin(seam + a) * (r(z) + e), z)) for a, e in ((s0, -.001), (s0 + .012, t * .8), (s0 + .035, t), (s1 - .03, t), (s1 - .008, t * .8), (s1, -.001))] for z in [.003 + .0128 * i for i in range(13)]]
            for A, B in zip(g_, g_[1:]):
                for i in range(5):
                    bm.faces.new((A[i], A[i + 1], B[i + 1], B[i]))

    def stitch(bm, p, q):
        tube(bm, [p, (p + q) / 2 + (p + q).normalized() * .0004, q], .00075, 6, 3)
    on = lambda a, z, e: V((math.cos(seam + a) * (r(z) + e), math.sin(seam + a) * (r(z) + e), z))
    thread = M.plain('#e0c08a', .2, .8, dirt=.2)
    out = [
        obj('cuero', hide, body),
        obj('solapa', hide, lap),
        obj('ribete', dark, lambda bm: lathe(bm, [(R1 + .0006, .1525), (R1 + .0024, .154), (R1 + .0026, .1625), (R1 + .0008, H + .0006), (R1 - .0035, H + .001), (R1 - .0055, H - .001)], seg=72)),
        obj('base', hide, lambda bm: lathe(bm, [(R1 - .0045, H - .0008), (R1 - .010, H - .0002), (.02, H + .0003), (0, H + .0003)], seg=64)),
        obj('interior', M.plain('#2a140a', .3, .95, dirt=0), lambda bm: lathe(bm, [(R0 - .002, .0005), (R0 - .0055, .006), (R1 - .006, H - .01), (0, H - .009)], seg=32)),
        obj('puntadas', thread, lambda bm: [stitch(bm, on(a, z, .0022), on(a, z + .0052, .0022)) for a in (-.085, -.012) for z in [.008 + .0078 * i for i in range(19)]]
            + [stitch(bm, V((math.cos(t) * .0405, math.sin(t) * .0405, H + .0006)), V((math.cos(t + .085) * .0405, math.sin(t + .085) * .0405, H + .0006))) for t in (TAU * i / 46 for i in range(46))]),
    ]
    return join(out, 'cubilete')


def die():
    """Dado de hueso. Caras en Blender: 1 = +Z, 6 = -Z, 2 = -Y, 5 = +Y, 3 = +X, 4 = -X."""
    S = .042
    bone = M.plain('#e8d9b8', .10, .38, 40, dirt=0, edge=.2)
    pip, red = M.plain('#15100d', .1, .5, dirt=0, edge=0), M.plain('#b3201c', .1, .5, dirt=0, edge=0)
    a = obj('dado', bone, lambda bm: box(bm, (0, 0, 0), (S, S, S), bevel=.0076, segs=6))
    L = {1: [(0, 0)], 2: [(-1, 1), (1, -1)], 3: [(-1, 1), (0, 0), (1, -1)], 4: [(-1, -1), (1, 1), (-1, 1), (1, -1)], 5: [(-1, -1), (1, 1), (-1, 1), (1, -1), (0, 0)], 6: [(-1, -1), (-1, 0), (-1, 1), (1, -1), (1, 0), (1, 1)]}
    ax = {1: ((0, 0, 1), (1, 0, 0), (0, 1, 0)), 6: ((0, 0, -1), (1, 0, 0), (0, 1, 0)), 2: ((0, -1, 0), (1, 0, 0), (0, 0, 1)), 5: ((0, 1, 0), (1, 0, 0), (0, 0, 1)), 3: ((1, 0, 0), (0, 1, 0), (0, 0, 1)), 4: ((-1, 0, 0), (0, 1, 0), (0, 0, 1))}
    obs = [a]
    for v, spots in L.items():
        n, u, w = (V(q) for q in ax[v])

        def pips(bm, n=n, u=u, w=w, spots=spots, v=v):
            rr = .0068 if v == 1 else .0043
            for sx, sy in spots:
                c = n * (S / 2 + .00025) + (u * sx + w * sy) * .0108
                vs = [bm.verts.new(c + (u * math.cos(t) + w * math.sin(t)) * rr) for t in (TAU * i / 20 for i in range(20))]
                f = bm.faces.new(vs)
                f.normal_update()
                if f.normal.dot(n) < 0:
                    f.normal_flip()
        bm = bmesh.new()
        pips(bm)
        o = from_bm(f'pip{v}', bm)
        set_mat(o, red if v == 1 else pip)
        obs.append(o)
    return join(obs, 'dado')


def stool():
    def fn(bm):
        lathe(bm, [(0, .5), (.17, .5), (.185, .49), (.185, .465), (.17, .455), (0, .455)], seg=48)
        for i in range(4):
            t = TAU * (i + .5) / 4
            tube(bm, [(.12 * math.cos(t), .12 * math.sin(t), .46), (.19 * math.cos(t), .19 * math.sin(t), 0)], .021, 14, 4)
            u = t + TAU / 4
            k = .165
            tube(bm, [(k * math.cos(t), k * math.sin(t), .17), (k * math.cos(u), k * math.sin(u), .17)], .013, 10, 2)
    return obj('banco', M.wood('#6b3a1e', 'z'), fn)


def beer():
    """Botella de cerveza de 28,5 cm (el alto que supone rig.py), con su etiqueta de texturas.py."""
    R, SEG = .036, 40
    glass = M.plain('#5e2a0c', .12, .10, dirt=.12, edge=.5)
    prof = [(0, .004), (R * .8, .004), (R * .93, 0), (R, .007), (R, .150), (R * .985, .163), (R * .90, .178), (R * .72, .193), (R * .52, .207), (R * .42, .222), (R * .375, .245), (R * .355, .262), (R * .43, .264), (R * .43, .272), (R * .37, .274), (R * .37, .280)]
    body = obj('vidrio', glass, lambda bm: lathe(bm, prof, seg=SEG))

    def cap(bm):
        rows = []
        for r, z, k in ((.0162, .270, .0011), (.0158, .275, .0008), (.0142, .2825, .0002), (.0105, .2850, 0), (.0, .2853, 0)):
            rows.append([bm.verts.new(((r + k * math.cos(21 * t)) * math.cos(t), (r + k * math.cos(21 * t)) * math.sin(t), z)) for t in (TAU * i / 84 for i in range(84))] if r else [bm.verts.new((0, 0, z))])
        for A, B in zip(rows, rows[1:]):
            for i in range(84):
                j = (i + 1) % 84
                bm.faces.new((A[i], A[j], B[0]) if len(B) == 1 else (A[i], A[j], B[j], B[i]))
    lid = obj('chapa', M.plain('#c8982f', .15, .28, metal=.5, dirt=.2), cap)

    def label(z0, z1, half, r=R, v0=0.0, v1=1.0, r1=None):
        """Lámina pegada al frente (mira a -Y) de media apertura `half` radianes."""
        bm = bmesh.new()
        uv = bm.loops.layers.uv.new('img')
        N = 24
        g = [[bm.verts.new((((r1 or r) if k else r) * math.sin(t) * 1.012, -((r1 or r) if k else r) * math.cos(t) * 1.012, z)) for t in (half * (2 * i / N - 1) for i in range(N + 1))] for k, z in enumerate((z0, z1))]
        for i in range(N):
            f = bm.faces.new((g[0][i], g[0][i + 1], g[1][i + 1], g[1][i]))
            for l, (u, v) in zip(f.loops, ((i / N, v0), ((i + 1) / N, v0), ((i + 1) / N, v1), (i / N, v1))):
                l[uv].uv = (u, v)
        o = from_bm('etiqueta', bm)
        set_mat(o, M.picture('cerveza', rough=.42, dirt=0, gain=1.15))
        return o
    # La grande por delante y por detrás, y el collarín
    back = label(.046, .101, 1.2)
    back.data.transform(Matrix.Rotation(math.pi, 4, 'Z'))
    neck = label(.206, .236, 2.9, R * .53, .20, .46, R * .40)
    return join([body, lid, label(.046, .101, 1.2), back, neck], 'botella')


def snack():
    """Platito de barro con canchita."""
    import random
    rnd = random.Random(2)
    plate = obj('plato', M.plain('#9a4c26', .3, .45), lambda bm: lathe(bm, [(0, .008), (.038, .008), (.052, .013), (.066, .024), (.0705, .025), (.071, .022), (.056, .008), (.044, 0), (0, 0)], seg=44))
    corn = obj('cancha', M.plain('#e3a83a', .45, .5, 70), lambda bm: [ell(bm, (r * math.cos(t), r * math.sin(t), .012 + .012 * (1 - r / .05) + rnd.random() * .008), (.0088, .0066, .006), (rnd.random() * 40, rnd.random() * 90, rnd.random() * 360), 9, 6) for r, t in ((.047 * math.sqrt(rnd.random()), rnd.random() * TAU) for _ in range(95))])
    return join([plate, corn], 'canchita')


def jug_metal():
    """Lo que no es vidrio del bidón de turbo: la tapa de rosca y el caño. El vidrio y el trago los
    pone el juego (Drinks.js, JUG), porque son transparentes."""
    R, H = .088, .225
    steel = M.plain('#87837c', .2, .28, 20, dirt=.6, edge=.8)

    def lid(bm):
        rows = []
        for q, z, k in ((.058, H - .004, 0), (.0615, H - .003, .0009), (.0615, H + .016, .0009), (.0600, H + .019, .0003), (.052, H + .0205, 0), (.050, H + .0185, 0), (0, H + .0185, 0)):
            rows.append([bm.verts.new(((q + k * (i % 2)) * math.cos(TAU * i / 120), (q + k * (i % 2)) * math.sin(TAU * i / 120), z)) for i in range(120)] if q else [bm.verts.new((0, 0, z))])
        for A, B in zip(rows, rows[1:]):
            for i in range(120):
                j = (i + 1) % 120
                bm.faces.new((A[i], A[j], B[0]) if len(B) == 1 else (A[i], A[j], B[j], B[i]))
    tap = lambda bm: [tube(bm, [(0, -R + .003, .034), (0, -R - .034, .034)], [.0115, .0085], 16, 3), ring(bm, (0, -R - .003, .034), .014, .0035, (0, 1, 0), 24, 8),
                      tube(bm, [(0, -R - .030, .036), (0, -R - .034, .014)], .0072, 14, 3), tube(bm, [(0, -R - .030, .034), (0, -R - .030, .056)], .0045, 10, 2), box(bm, (0, -R - .030, .058), (.034, .009, .006), bevel=.0025)]
    return join([obj('tapa_bidon', steel, lid), obj('cano', M.plain('#2a2726', .2, .35, edge=.7), tap)], 'bidon')


def bucket():
    """Balde de hielo, de acero, con su asa y las pinzas."""
    steel = M.plain('#7d7b78', .3, .25, 12, dirt=.6, edge=.8)
    ice = M.plain('#c4d4d8', .12, .25, 40, dirt=.5, edge=.9)
    import random
    rnd = random.Random(5)
    return join([
        obj('cuerpo', steel, lambda bm: lathe(bm, [(0, .002), (.040, .002), (.043, 0), (.044, .004), (.0475, .04), (.0482, .043), (.0486, .047), (.056, .104), (.0595, .106), (.060, .109), (.057, .110), (.054, .106), (.046, .03), (0, .03)], seg=56)),
        obj('asa', steel, lambda bm: [tube(bm, [(sx * .056, 0, .088), (sx * .072, 0, .084), (sx * .073, 0, .070), (sx * .053, 0, .066)], .0035, 8, 10) for sx in (-1, 1)]),
        obj('hielo', ice, lambda bm: [box(bm, (rnd.uniform(-.032, .032), rnd.uniform(-.032, .032), .078 + rnd.random() * .02), (.022, .022, .022), [rnd.random() * 90 for _ in range(3)], bevel=.004) for _ in range(17)]),
        obj('pinzas', steel, lambda bm: [box(bm, (.012 * s_, .01, .115), (.009, .003, .115), (18, s_ * 6, 20), bevel=.001) for s_ in (-1, 1)]),
    ], 'balde')


def lid():
    """La tapa roja de plástico que alguien dejó en la mesa."""
    return obj('tapa', M.plain('#b3161a', .15, .38, dirt=.3), lambda bm: lathe(bm, [(0, .013), (.034, .013), (.038, .011), (.0395, .002), (.0385, 0), (.036, .001), (.034, .009), (0, .009)], seg=52))


if __name__ == '__main__':
    work = sys.argv[sys.argv.index('--') + 1]
    out = os.path.join(HERE, '..', 'recursos', 'modelos')
    os.makedirs(out, exist_ok=True)
    sc = reset()
    sc.world = bpy.data.worlds.new('w')
    t = bake_object(table(), 2048, 'mesa', work)
    small = [cup(), die(), stool(), beer(), snack(), jug_metal(), bucket(), lid()]
    for i, o in enumerate(small):
        # Sin moverlos: los materiales leen la posición. Se hornea uno a la vez
        for other in (t, *small):
            other.hide_render = other is not o
        bake_object(o, 1024 if i in (0, 3) else 512, o.name, work, angle=50)
    for o in (t, *small):
        o.hide_render = False
    select([t, *small], t)
    bpy.ops.export_scene.gltf(filepath=os.path.join(out, 'objetos.glb'), use_selection=True, export_format='GLB', export_animations=False, export_yup=True)
    print('EXPORTADO', [(o.name, sum(len(p.vertices) - 2 for p in o.data.polygons)) for o in [t, *small]])
    if 'vista' in sys.argv:
        cup_, die_, stool_, beer_, snack_, jug_, ice_, lid_ = small
        cup_.location, die_.location, beer_.location, snack_.location = (0, -.45, .74), (.13, -.52, .761), (-.17, -.42, .74), (.2, -.36, .74)
        stool_.location = (0, -1.2, 0)
        jug_.location, ice_.location, lid_.location = (-.32, -.25, .74), (.34, -.3, .74), (.12, -.62, .74)
        preview(f'{work}/objetos.png', (.06, -1.05, 1.08), (-.02, -.40, .82), (1000, 700), 42, 64, .7)
