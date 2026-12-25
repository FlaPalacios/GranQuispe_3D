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


def felt():
    """Paño verde con una chakana y una greca tejidas al tono."""
    g = M.G('felt')
    sep = g.n('SeparateXYZ', {0: g.pos.outputs['Position']})
    x, y = sep.outputs[0], sep.outputs[1]
    c = hexc('#1f6b34')
    n, f = g.noise(5, 6), g.noise(260, 2)
    col = g.mix(g.ramp(n, .3, .7), c * .72, c * 1.2)
    col = g.mix(g.ramp(f, .35, .65, 0, .3), col, c * .4)
    ax, ay = g.math('ABSOLUTE', x), g.math('ABSOLUTE', y)

    def chakana(s):
        a = [g.math('MULTIPLY', g.math('LESS_THAN', ax, w * s), g.math('LESS_THAN', ay, h * s)) for w, h in ((.36, 1), (.68, .68), (1, .36))]
        return g.math('MAXIMUM', g.math('MAXIMUM', a[0], a[1]), a[2])
    hole = g.math('LESS_THAN', g.math('SQRT', g.math('ADD', g.math('MULTIPLY', x, x), g.math('MULTIPLY', y, y))), .042)
    line = g.math('SUBTRACT', chakana(.215), chakana(.196))
    line2 = g.math('SUBTRACT', chakana(.17), hole)
    r = g.math('SQRT', g.math('ADD', g.math('MULTIPLY', x, x), g.math('MULTIPLY', y, y)))
    ring_ = lambda a, b: g.math('MULTIPLY', g.math('GREATER_THAN', r, a), g.math('LESS_THAN', r, b))
    ang = g.math('MULTIPLY', g.math('ARCTAN2', y, x), 48 / TAU)
    fr = g.math('FRACT', ang)
    # Greca escalonada alrededor
    step = g.math('ADD', .705, g.math('MULTIPLY', g.math('ADD', g.math('GREATER_THAN', fr, .33), g.math('GREATER_THAN', fr, .66)), .014))
    gre = g.math('MULTIPLY', g.math('GREATER_THAN', r, step), g.math('LESS_THAN', r, g.math('ADD', step, .012)))
    gold = g.math('MAXIMUM', g.math('MAXIMUM', line, gre), g.math('MAXIMUM', ring_(.68, .686), ring_(.758, .764)))
    worn = g.ramp(g.noise(22, 4), .3, .55, .25, .85)
    col = g.mix(g.math('MULTIPLY', gold, worn), col, hexc('#d0a03c'))
    col = g.mix(g.math('MULTIPLY', line2, .35), col, c * .35)
    # Manchas de vaso
    for i, (px, py, rr) in enumerate([(.42, .33, .045), (-.5, .2, .04), (-.18, -.52, .046), (.3, -.45, .04)]):
        d = g.math('SQRT', g.math('ADD', g.math('POWER', g.math('SUBTRACT', x, px), 2), g.math('POWER', g.math('SUBTRACT', y, py), 2)))
        col = g.mix(g.math('MULTIPLY', g.math('MULTIPLY', g.math('LESS_THAN', g.math('ABSOLUTE', g.math('SUBTRACT', d, rr)), .0035), g.ramp(n, .3, .6)), .5), col, c * .2)
    return g.finish(col, .97, g.math('ADD', f, n), .5, dirt=.5, edge=0, dirt_dist=.06)


def rim_wood():
    """Aro de madera en gajos, con la veta siguiendo la curva."""
    g = M.G('rim')
    sep = g.n('SeparateXYZ', {0: g.pos.outputs['Position']})
    x, y, z = sep.outputs
    r = g.math('SQRT', g.math('ADD', g.math('MULTIPLY', x, x), g.math('MULTIPLY', y, y)))
    a = g.math('MULTIPLY', g.math('ARCTAN2', y, x), 8 / TAU)
    v = g.n('CombineXYZ', {0: g.math('MULTIPLY', r, 9), 1: g.math('MULTIPLY', a, .9), 2: g.math('MULTIPLY', z, 9)})
    grain = g.n('TexNoise', {'Vector': v, 'Scale': 4, 'Detail': 7, 'Distortion': .8}).outputs[0]
    c = hexc('#7a3d1c')
    col = g.mix(g.ramp(grain, .35, .64), c * .4, c * 1.55)
    rnd = g.n('TexWhiteNoise', {'W': g.math('FLOOR', a)}, noise_dimensions='1D').outputs[0]
    col = g.mix(1.0, col, g.n('CombineColor', {i: g.math('ADD', g.math('MULTIPLY', rnd, .4), .78) for i in range(3)}), 'MULTIPLY')
    line = g.ramp(g.math('ABSOLUTE', g.math('SUBTRACT', g.math('FRACT', a), .5)), .494, .499)
    col = g.mix(line, col, c * .08)
    return g.finish(col, .42, g.math('SUBTRACT', grain, g.math('MULTIPLY', line, 2)), .3, edge=.6)


def table():
    parts = [
        obj('pano', felt(), lambda bm: lathe(bm, [(0, .74)] + [(.79 * i / 12, .74) for i in range(1, 13)], seg=96)),
        obj('aro', rim_wood(), lambda bm: lathe(bm, [(.775, .735), (.778, .752), (.786, .758), (.895, .758), (.912, .75), (.916, .735), (.914, .70), (.90, .685), (.86, .68), (.80, .69), (.2, .69)], seg=96)),
        obj('tachuelas', M.plain('#c98f35', .3, .3, metal=.8), lambda bm: [ell(bm, (.915 * math.cos(t), .915 * math.sin(t), .717), (.009, .009, .009), seg=8, rings=5) for t in (TAU * i / 48 for i in range(48))]),
        obj('pie', M.wood('#4a2413', 'z'), lambda bm: [lathe(bm, [(.0, .69), (.2, .69), (.19, .62), (.09, .55), (.12, .45), (.15, .38), (.1, .28), (.08, .2), (.16, .12), (.17, .08), (0, .08)], seg=28)] +
            [tube(bm, [(.1 * math.cos(t), .1 * math.sin(t), .16), (.3 * math.cos(t), .3 * math.sin(t), .11), (.47 * math.cos(t), .47 * math.sin(t), .03)], [.05, .042, .05], 10, 10) for t in (TAU * (i + .5) / 4 for i in range(4))]),
    ]
    return join(parts, 'mesa')


def greca_band(z0, z1):
    g = M.G('greca')
    sep = g.n('SeparateXYZ', {0: g.pos.outputs['Position']})
    x, y, z = sep.outputs
    a = g.math('MULTIPLY', g.math('ARCTAN2', y, x), 9 / TAU)
    f = g.math('FRACT', a)
    tri = g.math('ABSOLUTE', g.math('SUBTRACT', g.math('MULTIPLY', f, 2), 1))
    st = g.math('DIVIDE', g.math('FLOOR', g.math('MULTIPLY', tri, 4)), 3.2)
    h = g.math('DIVIDE', g.math('SUBTRACT', z, z0), z1 - z0)
    d = g.math('ABSOLUTE', g.math('SUBTRACT', h, g.math('ADD', g.math('MULTIPLY', st, .5), .25)))
    gold = g.math('LESS_THAN', d, .16)
    n = g.noise(30, 4)
    col = g.mix(gold, hexc('#a81f1c'), hexc('#d89a32'))
    col = g.mix(g.ramp(n, .35, .7, 0, .5), col, hexc('#3a0f0a'))
    return g.finish(col, .55, g.math('ADD', gold, n), .4, dirt=.3, edge=0)


def cup():
    """Cubilete boca abajo: la boca apoyada en z=0 y la base arriba. Y del hueso = arriba."""
    H, R0, R1 = .165, .062, .049
    r = lambda z: R0 + (R1 - R0) * z / H
    gold = M.plain('#c78a2c', .3, .38, metal=.35)
    out = [
        obj('cuero', M.leather(), lambda bm: lathe(bm, [(r(.062), .062), *[(r(z) + .0008 * math.sin(z * 90), z) for z in (.08, .1, .12, .14)], (r(.158), .158), (R1 - .004, H), (.02, H + .001), (0, H - .001)], seg=40)),
        obj('banda', greca_band(.022, .054), lambda bm: lathe(bm, [(r(.02) + .0012, .02), (r(.056) + .0012, .056)], seg=54)),
        obj('interior', M.plain('#1d0d07', .3, .95, dirt=0), lambda bm: lathe(bm, [(R0 - .002, .001), (R0 - .0055, .006), (R1 - .006, H - .01), (0, H - .009)], seg=32)),
        obj('oros', gold, lambda bm: [lathe(bm, [(r(z) - .003, z - w), (r(z) + .0028, z - w * .7), (r(z) + .0032, z), (r(z) + .0028, z + w * .7), (r(z) - .003, z + w)], seg=40) for z, w in ((.008, .008), (.0185, .003), (.0585, .003), (.152, .005))]),
        obj('puntadas', M.plain('#dcb878', .2, .7), lambda bm: [tube(bm, [V((math.cos(t + s) * (r(z) + .001), math.sin(t + s) * (r(z) + .001), z)) for s in (-.045, .045)], .0011, 5, 2) for z in (.068, .141) for t in (TAU * i / 26 for i in range(26))] +
            [tube(bm, [V((math.cos(t) * (r(z + d) + .001), math.sin(t) * (r(z + d) + .001), z + d)) for d in (0, .0062)], .0011, 5, 2) for t in (0, math.pi) for z in [.073 + .01 * i for i in range(7)]]),
    ]
    return join(out, 'cubilete')


def die():
    """Dado de hueso. Caras en Blender: 1 = +Z, 6 = -Z, 2 = -Y, 5 = +Y, 3 = +X, 4 = -X."""
    S = .042
    bone = M.plain('#e8d9b8', .10, .38, 40, dirt=0, edge=.2)
    pip, red = M.plain('#15100d', .1, .5, dirt=0, edge=0), M.plain('#b3201c', .1, .5, dirt=0, edge=0)
    a = obj('dado', bone, lambda bm: box(bm, (0, 0, 0), (S, S, S), bevel=.0072, segs=4))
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
        lathe(bm, [(0, .5), (.17, .5), (.185, .49), (.185, .465), (.17, .455), (0, .455)], seg=28)
        for i in range(4):
            t = TAU * (i + .5) / 4
            tube(bm, [(.12 * math.cos(t), .12 * math.sin(t), .46), (.19 * math.cos(t), .19 * math.sin(t), 0)], .021, 8, 3)
            u = t + TAU / 4
            k = .165
            tube(bm, [(k * math.cos(t), k * math.sin(t), .17), (k * math.cos(u), k * math.sin(u), .17)], .013, 6, 2)
    return obj('banco', M.wood('#6b3a1e', 'z'), fn)


def bottle(c=(0, 0, 0), mat='#2c5a2a', label=0):
    x, y, z = c
    glass = M.plain(mat, .15, .12, dirt=.2)
    b = obj('vidrio', glass, lambda bm: lathe(bm, [(0, z), (.031, z), (.034, z + .006), (.034, z + .13), (.03, z + .155), (.0145, z + .19), (.0125, z + .235), (.015, z + .238), (.015, z + .248), (0, z + .248)], (x, y, 0), 20))
    k = obj('chapa', M.plain('#c98f35', .2, .3, metal=.6), lambda bm: lathe(bm, [(.0165, z + .243), (.0165, z + .254), (.012, z + .257), (0, z + .257)], (x, y, 0), 14))
    bm = bmesh.new()
    lathe(bm, [(.0346, z + .045), (.0346, z + .112)], (x, y, 0), 24)
    uv = bm.loops.layers.uv.new('img')
    for f in bm.faces:
        angs = [math.atan2(l.vert.co.y - y, l.vert.co.x - x) % TAU for l in f.loops]
        if max(angs) - min(angs) > 3:
            angs = [q + TAU if q < 1 else q for q in angs]
        for l, q in zip(f.loops, angs):
            l[uv].uv = ((label + (q / TAU * 2) % 1.0001) / 4, (l.vert.co.z - z - .045) / .067)
    lb = from_bm('etiqueta', bm)
    set_mat(lb, M.picture('etiquetas', dirt=0))
    return [b, k, lb]


def tableware():
    out = bottle((0, 0, 0), '#5a2c10', 0) + bottle((.09, .03, 0), '#234f27', 1)
    # Vaso de chicha morada a medio tomar
    out.append(obj('vaso', M.plain('#b9b3b8', .1, .12, dirt=0), lambda bm: lathe(bm, [(0, .004), (.028, .004), (.03, 0), (.037, .095), (.0355, .096), (.034, .06), (0, .06)], (-.09, .02, 0), 22)))
    out.append(obj('chicha', M.plain('#4a0d33', .2, .15, dirt=0), lambda bm: lathe(bm, [(.0345, .062), (0, .062)], (-.09, .02, 0), 22)))
    # Platito con canchita
    out.append(obj('plato', M.plain('#8f4a2a', .3, .5), lambda bm: lathe(bm, [(0, .006), (.04, .006), (.066, .02), (.07, .02), (.045, 0), (0, 0)], (0, -.12, 0), 26)))
    import random
    rnd = random.Random(2)
    out.append(obj('cancha', M.plain('#e0a63c', .4, .6, 60), lambda bm: [ell(bm, (rnd.gauss(0, .02), -.12 + rnd.gauss(0, .02), .014 + rnd.random() * .009), (.0085, .0065, .006), (0, rnd.random() * 90, rnd.random() * 360), 7, 5) for _ in range(46)]))
    return join(out, 'utileria')


if __name__ == '__main__':
    work = sys.argv[sys.argv.index('--') + 1]
    out = os.path.join(HERE, '..', 'recursos', 'modelos')
    os.makedirs(out, exist_ok=True)
    sc = reset()
    sc.world = bpy.data.worlds.new('w')
    t = bake_object(table(), 2048, 'mesa', work)
    small = [cup(), die(), stool(), tableware()]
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
        small[0].location, small[1].location, small[3].location = (0, -.45, .74), (.14, -.5, .761), (-.35, -.35, .74)
        small[2].location = (0, -1.2, 0)
        preview(f'{work}/objetos.png', (.1, -1.25, 1.35), (0, -.25, .74), (1000, 700), 40, 48, .6)
