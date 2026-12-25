"""Esqueleto, pesos, animaciones y exportación de un muñeco.

Las animaciones se calculan cuadro por cuadro con cinemática inversa propia: cada una es una
función de pistas (canal -> claves) y el hueso `cup` lleva el cubilete, así las manos y el
cubilete siempre van juntos en el navegador.
"""
import math
import os

import bpy
from mathutils import Euler, Matrix, Vector

from lib import V, attr_material, bake_ao_vertex, bake_parts, final_material, join, preview, set_mat, smooth, unwrap
from cuerpo import FINGERS, KNUCKLE, PALM, finger_pts, thumb_pts

FPS = 24
TABLE = 0.74
CUP = V((0, -.46, TABLE))  # dónde descansa el cubilete frente al muñeco


def build_armature(d, name):
    arm = bpy.data.armatures.new(name)
    ob = bpy.data.objects.new(name, arm)
    bpy.context.scene.collection.objects.link(ob)
    bpy.context.view_layer.objects.active = ob
    ob.select_set(True)
    bpy.ops.object.mode_set(mode='EDIT')
    eb = arm.edit_bones

    def bone(n, a, b, parent=None, z=None):
        e = eb.new(n)
        e.head, e.tail = a, b
        if parent:
            e.parent = eb[parent]
        if z is not None:
            e.align_roll(z)
        return e
    hz = d.cfg['hip_z']
    back = V((0, 1, 0))
    bone('hips', (0, .02, hz), (0, .02, hz + .1), None, back)
    bone('spine', (0, .02, hz + .1), (0, .02, .8), 'hips', back)
    bone('chest', (0, .02, .8), d.neck + V((0, 0, -.03)), 'spine', back)
    bone('neck', d.neck + V((0, 0, -.03)), d.head, 'chest', back)
    bone('head', d.head, d.head + V((0, 0, .2)), 'neck', back)
    for k in 'LR':
        e = d.eye[k]
        bone(f'eye.{k}', e, e + V((0, 0, .03)), 'head', back)
        bone(f'lid.{k}', e, e + V((0, 0, .03)), 'head', back)
        b = d.brow[k]
        bone(f'brow.{k}', b, b + V((0, 0, .03)), 'head', back)
        a = d.arm[k]
        m = a['hand']
        zax = m.to_3x3() @ V((0, 0, 1))
        bone(f'upper.{k}', a['shoulder'], a['elbow'], 'chest', zax)
        bone(f'fore.{k}', a['elbow'], a['wrist'], f'upper.{k}', zax)
        s, sc = a['s'], d.hand_scale
        mm = m @ Matrix.Scale(sc, 4)
        bone(f'hand.{k}', a['wrist'], mm @ V((0, PALM, 0)), f'fore.{k}', zax)
        for n, x, ln in (('idx', FINGERS[0][1], FINGERS[0][2]), ('fin', 0, .085)):
            p = finger_pts(V((s * x, PALM - .006, .001)), s * x * .9, ln)
            mid = p[0].lerp(p[-1], KNUCKLE)
            bone(f'{n}1.{k}', mm @ p[0], mm @ mid, f'hand.{k}', zax)
            bone(f'{n}2.{k}', mm @ mid, mm @ p[-1], f'{n}1.{k}', zax)
        t = thumb_pts(s)
        bone(f'thumb.{k}', mm @ t[1], mm @ t[-1], f'hand.{k}', zax)
    bone('cup', CUP, CUP + V((0, 0, .1)), None, back)
    bpy.ops.object.mode_set(mode='OBJECT')
    return ob


def weight(ob, fn, arm):
    groups = {}
    for v in ob.data.vertices:
        w = {b: x for b, x in fn(v.co).items() if x > .002}
        tot = sum(w.values()) or 1
        for b, x in w.items():
            g = groups.get(b) or groups.setdefault(b, ob.vertex_groups.new(name=b))
            g.add([v.index], x / tot, 'REPLACE')


# ---------- Poses ----------

def ease(t, kind='io'):
    if kind == 'in':
        return t * t
    if kind == 'out':
        return 1 - (1 - t) ** 2
    if kind == 'back':
        c = 1.9
        return 1 + (c + 1) * (t - 1) ** 3 + c * (t - 1) ** 2
    if kind == 'lin':
        return t
    return t * t * (3 - 2 * t)


def track(keys, t):
    out = _track(keys, t)
    return out if len(out) == 1 else V(out)


def _track(keys, t):
    """keys: [(tiempo, valor[, easing de llegada])]."""
    if t <= keys[0][0]:
        return tuple(keys[0][1])
    for a, b in zip(keys, keys[1:]):
        if t <= b[0]:
            u = ease((t - a[0]) / max(b[0] - a[0], 1e-6), b[2] if len(b) > 2 else 'io')
            return tuple(x * (1 - u) + y * u for x, y in zip(a[1], b[1]))
    return tuple(keys[-1][1])


# Mano: posición de muñeca, dirección de los dedos y normal del dorso (para la izquierda;
# la derecha es su espejo en X). Dedos: índice, resto, pulgar (0 abierto, 1 puño)
REST_L = (.15, -.33, TABLE + .042, -.45, -.88, -.10, .1, -.12, 1.0)
REST_F = (.22, .3, .15)
# Agarrando el cubilete por el costado, relativo a él
GRIP_L = (.083, .055, .062, -.35, -.93, .05, .95, -.3, .12)
GRIP_F = (.55, .6, .35)
# Tapándole la boca o la base desde arriba
TOP_L = (.05, .085, .152, -.35, -.92, -.12, .1, .05, 1.0)


def mir(v):
    return (-v[0], v[1], v[2], -v[3], v[4], v[5], -v[6], v[7], v[8])


BASE = dict(hips=[(0, (0, 0, 0))], spine=[(0, (6, 0, 0))], chest=[(0, (4, 0, 0))], neck=[(0, (-2, 0, 0))], head=[(0, (-4, 0, 0))],
            hl=[(0, REST_L)], hr=[(0, mir(REST_L))], fl=[(0, REST_F)], fr=[(0, REST_F)],
            cup=[(0, (*CUP, 0, 0, 0))], cl=[(0, (0,))], cr=[(0, (0,))], gl=[(0, GRIP_L)], gr=[(0, mir(GRIP_L))])


def solve(d, ob, ch, t):
    """Evalúa las pistas en t y devuelve la matriz de cada hueso en espacio del esqueleto."""
    rest = {b.name: b.matrix_local.copy() for b in ob.data.bones}
    parent = {b.name: b.parent.name if b.parent else None for b in ob.data.bones}
    g = lambda c: track(ch.get(c, BASE[c]), t)
    pose = {}

    def place(n, m=None, rot=(0, 0, 0), move=(0, 0, 0)):
        """rot en grados: (adelante, giro a su izquierda, ladeo a su izquierda)."""
        p = parent[n]
        inherit = pose[p] @ rest[p].inverted() @ rest[n] if p else rest[n].copy()
        if m is None:
            r = Euler((math.radians(rot[0]), 0, math.radians(rot[1])), 'XYZ').to_matrix() @ Euler((0, math.radians(rot[2]), 0)).to_matrix()
            # El giro se expresa en ejes del muñeco, alrededor de la cabeza del hueso
            h = rest[n].to_translation()
            m = (pose[p] @ rest[p].inverted() if p else Matrix.Identity(4)) @ Matrix.Translation(h + V(move)) @ r.to_4x4() @ Matrix.Translation(-h) @ rest[n]
        pose[n] = m
        return inherit
    hp = g('hips')
    place('hips', move=hp)
    for n in ('spine', 'chest', 'neck', 'head'):
        place(n, rot=g(n))
    for k in 'LR':
        for b in ('eye', 'lid', 'brow'):
            place(f'{b}.{k}')
    c = g('cup')
    cup = Matrix.Translation(c[:3]) @ Euler([math.radians(x) for x in c[3:]], 'XYZ').to_matrix().to_4x4()
    pose['cup'] = cup @ (Matrix.Translation(-CUP) @ rest['cup'])
    for k, s in (('L', 1), ('R', -1)):
        lo = k.lower()
        free, grip, w = g(f'h{lo}'), g(f'g{lo}'), g(f'c{lo}')[0]
        gp = cup @ V(grip[:3])
        gf, gb = cup.to_3x3() @ V(grip[3:6]), cup.to_3x3() @ V(grip[6:9])
        wr = V(free[:3]).lerp(gp, w)
        f = (V(free[3:6]).normalized() * (1 - w) + gf.normalized() * w).normalized()
        b = V(free[6:9]).normalized() * (1 - w) + gb.normalized() * w
        b = (b - f * b.dot(f)).normalized()
        hand = Matrix((f.cross(b), f, b)).transposed()
        # IK de dos huesos: el codo cae hacia abajo y afuera
        up, fo = d.cfg['upper'], d.cfg['fore']
        shp = pose['chest'] @ rest['chest'].inverted() @ rest[f'upper.{k}'].to_translation()
        dv = wr - shp
        dist = min(dv.length, (up + fo) * .999)
        dn = dv.normalized()
        wr = shp + dn * dist
        hint = V((s * .75, .35, -.62))
        hint = (hint - dn * hint.dot(dn)).normalized()
        ca = (up * up + dist * dist - fo * fo) / (2 * up * dist)
        el = shp + dn * up * ca + hint * up * math.sqrt(max(0, 1 - ca * ca))

        def aim(o, y, z):
            y = y.normalized()
            z = (z - y * z.dot(y)).normalized()
            m = Matrix((y.cross(z), y, z)).transposed().to_4x4()
            m.translation = o
            return m
        # El dorso del antebrazo sigue a medias a la mano para repartir la torsión
        zu = hint.cross(dn) * s
        zf = (zu.normalized() * .45 + b * .55)
        pose[f'upper.{k}'] = aim(shp, el - shp, zu)
        pose[f'fore.{k}'] = aim(el, wr - el, zf)
        hm = hand.to_4x4()
        hm.translation = wr
        pose[f'hand.{k}'] = hm
        fi = g(f'f{lo}')
        for n, a in (('idx', fi[0]), ('fin', fi[1])):
            for j, amt in ((1, 72), (2, 95)):
                bn = f'{n}{j}.{k}'
                p = parent[bn]
                m = pose[p] @ rest[p].inverted() @ rest[bn]
                pose[bn] = m @ Matrix.Rotation(math.radians(-amt * a), 4, 'X')
        bn = f'thumb.{k}'
        p = parent[bn]
        pose[bn] = pose[p] @ rest[p].inverted() @ rest[bn] @ Matrix.Rotation(math.radians(s * 50 * fi[2]), 4, 'Z') @ Matrix.Rotation(math.radians(-25 * fi[2]), 4, 'X')
    out = {}
    for n, m in pose.items():
        p = parent[n]
        out[n] = (pose[p] @ rest[p].inverted() @ rest[n]).inverted() @ m if p else rest[n].inverted() @ m
    return out


def make_action(d, ob, name, dur, ch, extra=None):
    act = bpy.data.actions.new(name)
    ob.animation_data_create()
    ob.animation_data.action = act
    frames = max(1, round(dur * FPS))
    prev = {}
    for f in range(frames + 1):
        t = f / FPS
        chans = extra(t, ch) if extra else ch
        for n, m in solve(d, ob, chans, t).items():
            if n[:3] in ('eye', 'lid', 'bro'):
                continue
            pb = ob.pose.bones[n]
            pb.rotation_mode = 'QUATERNION'
            loc, q, _ = m.decompose()
            if n in prev and prev[n].dot(q) < 0:
                q.negate()
            prev[n] = q
            pb.rotation_quaternion = q
            pb.keyframe_insert('rotation_quaternion', frame=f)
            if n in ('hips', 'cup'):
                pb.location = loc
                pb.keyframe_insert('location', frame=f)
    act.use_fake_user = True
    tr = ob.animation_data.nla_tracks.new()
    tr.name = name
    tr.strips.new(name, 0, act)
    ob.animation_data.action = None
    return act


def C(x=0, y=0, z=0, rx=0, ry=0, rz=0):
    return (CUP.x + x, CUP.y + y, CUP.z + z, rx, ry, rz)


def actions(d, ob, who):
    """Repertorio. La energía y algunos gestos cambian con cada personaje."""
    e = {1: 1.25, 2: .7, 3: .8, 4: 1.0}[who]  # qué tan movido es
    R = lambda v, **k: v
    sin = math.sin
    TAU = math.tau

    def add(ch, name, fn):
        """Suma un vaivén a una pista."""
        base = ch.get(name, BASE[name])
        return lambda t: [(t, tuple(a + b for a, b in zip(track(base, t), fn(t))))]

    def breathing(t, ch, amp=1.0, period=4.0):
        w = TAU / period
        out = dict(ch)
        out['chest'] = add(ch, 'chest', lambda t: (1.4 * amp * sin(w * t), 0, .5 * amp * sin(w * t * .5 * 2 + 1)))(t)
        out['head'] = add(ch, 'head', lambda t: (-1.2 * amp * sin(w * t - .5), 1.5 * amp * sin(w * t + 2), .8 * amp * sin(w * t + 1)))(t)
        return out

    # Reposo: manos sobre la mesa y, en cada uno, una maña distinta
    idle = {}
    if who == 1:  # tamborilea los dedos
        idle['fr'] = [(0, REST_F)]

        def idle_x(t, ch):
            o = breathing(t, ch, 1.2)
            tap = max(0, sin(TAU * t * 2)) * (1 if 1 < t < 3 else 0)
            o['fr'] = [(t, (.22 + .3 * tap, .3 + .25 * max(0, sin(TAU * t * 2 + 1.4)) * (1 if 1 < t < 3 else 0), .15))]
            return o
    elif who == 2:  # manos juntas
        idle['hl'] = [(0, (.09, -.30, TABLE + .06, -.75, -.65, 0, .25, -.2, .95))]
        idle['hr'] = [(0, (-.085, -.335, TABLE + .04, .8, -.6, 0, -.1, -.1, 1))]
        idle['fl'] = idle['fr'] = [(0, (.4, .45, .3))]
        idle_x = lambda t, ch: breathing(t, ch, .8)
    elif who == 3:  # mejilla apoyada en el puño
        idle['spine'] = [(0, (8, 0, 5))]
        idle['head'] = [(0, (2, -4, 13))]
        idle['hl'] = [(0, (.165, -.20, 1.075, -.25, .10, .96, .55, -.80, .15))]
        idle['fl'] = [(0, (.95, .95, .6))]
        idle_x = lambda t, ch: breathing(t, ch, .7, 4)
    else:  # brazos cruzados sobre la mesa
        idle['hl'] = [(0, (.13, -.31, TABLE + .05, -.98, -.18, 0, 0, -.1, 1))]
        idle['hr'] = [(0, (-.13, -.36, TABLE + .05, .98, -.18, 0, 0, -.1, 1))]
        idle_x = lambda t, ch: breathing(t, ch, 1.1)
    make_action(d, ob, 'idle', 4, idle, idle_x)

    # En partida, con el cubilete delante y esperando su decisión: se inclina y mira
    lean = dict(spine=[(0, (13, 0, 0))], chest=[(0, (6, 0, 0))], head=[(0, (-6, 0, 0))],
                hl=[(0, (.17, -.36, TABLE + .042, -.4, -.9, -.1, .1, -.1, 1))], hr=[(0, (-.17, -.36, TABLE + .042, .4, -.9, -.1, -.1, -.1, 1))])
    make_action(d, ob, 'think', 4, lean, lambda t, ch: {**breathing(t, ch, 1), 'fl': [(t, (.22 + .35 * max(0, sin(TAU * t * 1.5)), .3 + .3 * max(0, sin(TAU * t * 1.5 - .9)), .15))]})

    # Tomar el cubilete (0,35 s) y sacudirlo en bucle
    hold = dict(spine=[(0, (8, 0, 0))], cl=[(0, (1,))], cr=[(0, (1,))], fl=[(0, GRIP_F)], fr=[(0, GRIP_F)])
    grab = dict(spine=[(0, (6, 0, 0)), (.35, (8, 0, 0))], cl=[(0, (0,)), (.2, (1,))], cr=[(0, (0,)), (.2, (1,))], fl=[(0, REST_F), (.1, (.1, .1, 0)), (.25, GRIP_F)],
                fr=[(0, REST_F), (.1, (.1, .1, 0)), (.25, GRIP_F)], cup=[(0, C()), (.2, C()), (.4, C(0, .02, .2, 0, 0, 0))])
    make_action(d, ob, 'grab', .4, grab)

    def shake_x(t, ch):
        w = TAU / .28
        o = dict(ch)
        o['cup'] = [(t, C(.018 * e * sin(w * t + .6), .02 + .012 * sin(w * t), .2 + .045 * e * sin(w * t), 14 * sin(w * t + .5), 13 * e * sin(w * t), 0))]
        o['chest'] = [(t, (4 + 2.2 * e * sin(w * t + .8), 2 * sin(w * t / 2), 0))]
        o['head'] = [(t, (-4 + 3 * e * sin(w * t + 1.4), 0, 4 * e * sin(w * t / 2)))]
        return o
    make_action(d, ob, 'shake', .56, hold, shake_x)

    # Golpe contra la mesa
    slam = {**hold, 'spine': [(0, (8, 0, 0)), (.13, (3, 0, 0)), (.24, (15, 0, 0), 'in'), (.5, (9, 0, 0))],
            'cup': [(0, C(0, .02, .2)), (.13, C(0, .03, .27, -10)), (.24, C(), 'in'), (.29, C(0, 0, .012)), (.35, C())],
            'head': [(0, (-4, 0, 0)), (.24, (5, 0, 0)), (.5, (-3, 0, 0))]}
    make_action(d, ob, 'slam', .5, slam)

    # Mirar a escondidas: inclina el cubilete hacia sí y hace casita con la otra mano
    peek = dict(spine=[(0, (9, 0, 0)), (.4, (17, 0, 0))], chest=[(0, (4, 0, 0)), (.4, (9, 0, 0))], neck=[(0, (-2, 0, 0)), (.4, (8, 0, 0))], head=[(0, (-3, 0, 0)), (.4, (14, 0, -5))],
                cup=[(0, C()), (.12, C()), (.42, C(0, -.016, .042, 44, 0, 0))],
                cl=[(0, (1,)), (.12, (1,)), (.4, (0,))], cr=[(0, (1,))], gr=[(0, mir(GRIP_L)), (.25, mir(TOP_L))],
                fl=[(0, GRIP_F), (.4, (.25, .25, .1))], fr=[(0, GRIP_F), (.3, (.4, .45, .4))],
                hl=[(0, (.13, -.40, TABLE + .07, -.55, -.8, .1, .8, -.5, .2)), (.4, (.13, -.40, TABLE + .07, -.55, -.8, .1, .8, -.5, .2))])
    make_action(d, ob, 'peek', .5, peek)
    held = {k: [(0, v[-1][1])] for k, v in peek.items()}
    make_action(d, ob, 'peekLoop', 4, held, lambda t, ch: breathing(t, ch, .8))

    # Cantar: suelta el cubilete tapado y anuncia con la mano
    pitch = 1 if who != 2 else .6
    call = dict(spine=[(0, (15, 0, 0)), (.3, (3, 0, 0)), (.5, (11 * pitch, -5, 0), 'back'), (1.3, (10, -4, 0)), (1.7, (6, 0, 0))],
                head=[(0, (6, 0, 0)), (.3, (-10, 0, 0)), (.5, (3, 4, 4), 'back'), (.75, (-6, 2, 2)), (1.0, (1, 4, 4)), (1.7, (-4, 0, 0))],
                cup=[(0, C(0, -.016, .042, 44)), (.18, C()), (1.7, C())], cr=[(0, (1,)), (.18, (1,)), (.35, (0,))], gr=[(0, mir(TOP_L))], fr=[(0, (.4, .45, .4)), (.4, (-.05, .85, .6)), (1.3, (-.05, .85, .6)), (1.7, REST_F)],
                hr=[(0, mir(REST_L)), (.3, (-.16, -.28, 1.02, .05, -.35, .95, -.25, .9, .3)), (.5, (-.10, -.44, 1.0, .1, -.98, .18, -.15, .2, .95), 'back'), (.8, (-.12, -.40, 1.03, .1, -.93, .35, -.15, .35, .9)), (1.0, (-.10, -.44, .99, .1, -.98, .15, -.15, .2, .95)),
                    (1.3, (-.10, -.43, 1.0, .1, -.98, .18, -.15, .2, .95)), (1.7, mir(REST_L))])
    make_action(d, ob, 'call', 1.7, call)

    # Creer: hombros arriba, palmas abiertas y asiente
    bel = dict(spine=[(0, (6, 0, 0)), (.35, (1, 0, 0)), (1.0, (2, 0, 0)), (1.4, (6, 0, 0))],
               head=[(0, (-4, 0, 0)), (.3, (-4, 0, 11)), (.55, (8, 0, 9)), (.75, (-4, 0, 8)), (.95, (8, 0, 5)), (1.4, (-4, 0, 0))],
               hl=[(0, REST_L), (.35, (.29, -.29, .93, .55, -.78, .25, -.2, -.35, -.92), 'back'), (.95, (.29, -.29, .92, .55, -.78, .2, -.2, -.35, -.92)), (1.4, REST_L)],
               hr=[(0, mir(REST_L)), (.35, (-.29, -.29, .93, -.55, -.78, .25, .2, -.35, -.92), 'back'), (.95, (-.29, -.29, .92, -.55, -.78, .2, .2, -.35, -.92)), (1.4, mir(REST_L))],
               fl=[(0, REST_F), (.35, (.05, .12, 0)), (1.4, REST_F)], fr=[(0, REST_F), (.35, (.05, .12, 0)), (1.4, REST_F)])
    make_action(d, ob, 'believe', 1.4, bel)

    # Desconfiar: palmada en la mesa y dedo acusador
    dou = dict(hips=[(0, (0, 0, 0)), (.25, (0, 0, .02)), (.4, (0, -.04, .03)), (1.9, (0, -.04, .03)), (2.3, (0, 0, 0))],
               spine=[(0, (6, 0, 0)), (.22, (-7, 6, 0)), (.4, (17, -8, 0), 'back'), (1.9, (15, -7, 0)), (2.3, (6, 0, 0))],
               head=[(0, (-4, 0, 0)), (.22, (-12, 0, 0)), (.4, (-6, 6, -6), 'back'), (1.9, (-8, 5, -7)), (2.3, (-4, 0, 0))],
               hl=[(0, REST_L), (.2, (.2, -.26, 1.0, -.2, -.8, .5, .3, .5, .8)), (.34, (.21, -.37, TABLE + .03, -.3, -.95, 0, .05, 0, 1), 'in'), (1.9, (.21, -.37, TABLE + .03, -.3, -.95, 0, .05, 0, 1)), (2.3, REST_L)],
               fl=[(0, REST_F), (.3, (0, 0, 0)), (1.9, (0, 0, 0)), (2.3, REST_F)],
               hr=[(0, mir(REST_L)), (.22, (-.22, -.12, 1.14, -.05, -.3, .95, -.3, .9, .3)), (.4, (-.07, -.50, 1.03, .12, -.99, .03, -.3, 0, .95), 'back'), (1.0, (-.07, -.49, 1.04, .12, -.98, .08, -.3, 0, .95)), (1.9, (-.07, -.49, 1.03, .12, -.99, .03, -.3, 0, .95)), (2.3, mir(REST_L))],
               fr=[(0, REST_F), (.22, (.1, .95, .7)), (.4, (-.08, 1.0, .7)), (1.9, (-.08, 1.0, .7)), (2.3, REST_F)])
    make_action(d, ob, 'doubt', 2.3, dou)

    # Pillado: manos a la cabeza o cara tapada, según quién, y se queda así
    if who in (1, 3):
        hl = (.135, -.115, d.head.z + .235, -.62, .12, .78, .72, -.62, .3)
        cau = dict(spine=[(0, (6, 0, 0)), (.18, (-9, 0, 0), 'out'), (.6, (15, 0, 0)), (1.6, (17, 0, 0))], head=[(0, (-4, 0, 0)), (.18, (-15, 0, 0), 'out'), (.6, (15, 0, 0)), (1.6, (18, 0, 0))],
                   hl=[(0, REST_L), (.2, (.27, -.22, 1.12, .1, -.2, .97, .1, .95, .2)), (.55, hl)], hr=[(0, mir(REST_L)), (.2, mir((.27, -.22, 1.12, .1, -.2, .97, .1, .95, .2))), (.55, mir(hl))],
                   fl=[(0, REST_F), (.2, (0, 0, 0)), (.55, (.35, .4, .1))], fr=[(0, REST_F), (.2, (0, 0, 0)), (.55, (.35, .4, .1))])
    else:
        cau = dict(spine=[(0, (6, 0, 0)), (.18, (-8, 0, 0), 'out'), (.6, (12, 0, 0)), (1.6, (13, 0, 0))], head=[(0, (-4, 0, 0)), (.18, (-13, 0, 0), 'out'), (.6, (13, -8, 6)), (1.6, (15, -8, 6))],
                   hr=[(0, mir(REST_L)), (.2, (-.24, -.25, 1.05, 0, -.2, .97, -.1, .95, .2)), (.55, (-.075, -.285, d.head.z + .08, .28, .12, .95, -.12, -.99, .1))],
                   fr=[(0, REST_F), (.2, (0, 0, 0)), (.55, (.12, .15, .1))], fl=[(0, REST_F), (.5, (.8, .8, .5))])
    wob = lambda amp, per: (lambda t, ch: {**ch, 'head': add(ch, 'head', lambda t: (0, amp * sin(TAU * t / per) * smooth(.6, 1, t) * smooth(3, 2.6, t), 0))(t)})
    make_action(d, ob, 'caught', 3, cau, wob(7, .8))

    # Burlarse: señala, se ríe sacudiéndose
    def laugh(t, ch):
        o = dict(ch)
        k = smooth(.3, .6, t)
        o['chest'] = [(t, (4 - 5 * k + 4.5 * e * k * abs(sin(TAU * t * 2.1)), 0, 0))]
        o['head'] = [(t, (-4 - 9 * k + 6 * e * k * abs(sin(TAU * t * 2.1 + .3)), 0, 6 * k * sin(TAU * t * .7)))]
        return o
    glo = dict(spine=[(0, (6, 0, 0)), (.4, (-4, 0, 0))], hr=[(0, mir(REST_L)), (.35, (-.12, -.44, .98, .15, -.97, .12, -.3, 0, .95), 'back')], fr=[(0, REST_F), (.35, (-.08, 1, .7))],
               hl=[(0, REST_L), (.4, (.10, -.225, .84, -.9, .1, -.1, .15, -.98, .1))], fl=[(0, REST_F), (.4, (.3, .3, .2))])
    make_action(d, ob, 'gloat', 3, glo, laugh)

    # Ganar: puños arriba en bucle
    def win_x(t, ch):
        o = dict(ch)
        b = abs(sin(TAU * t / 1.0))
        p = (.25, -.10, d.head.z + .22 + .09 * b * e, .05, -.12, .98, .25, .95, .15)
        q = (.25, -.10, d.head.z + .22 + .09 * abs(sin(TAU * t / 1.0 + .7)) * e, .05, -.12, .98, .25, .95, .15)
        o.update(hl=[(t, p)], hr=[(t, mir(q))], hips=[(t, (0, 0, .025 * b * e))], head=[(t, (-10 + 5 * b, 0, 6 * sin(TAU * t / 2)))], spine=[(t, (-3, 0, 4 * sin(TAU * t / 2)))])
        return o
    make_action(d, ob, 'win', 2, dict(fl=[(0, (1, 1, .8))], fr=[(0, (1, 1, .8))]), win_x)

    # Fuera: se desploma como marioneta sin hilos
    out = dict(spine=[(0, (6, 0, 0)), (.5, (20, 0, 4), 'in'), (.7, (17, 0, 4)), (.9, (19, 0, 4))], chest=[(0, (4, 0, 0)), (.55, (19, 0, 3), 'in')], neck=[(0, (-2, 0, 0)), (.6, (16, 0, 3), 'in')],
               head=[(0, (-4, 0, 0)), (.65, (22, 8, 12), 'in'), (.8, (17, 8, 12)), (.95, (21, 8, 12))],
               hl=[(0, REST_L), (.6, (.24, -.34, TABLE + .03, .25, -.95, 0, .1, .1, 1), 'in')], hr=[(0, mir(REST_L)), (.6, (-.22, -.37, TABLE + .03, .1, -.97, 0, -.1, .1, 1), 'in')],
               fl=[(0, REST_F), (.6, (.35, .45, .2))], fr=[(0, REST_F), (.6, (.45, .35, .2))])
    make_action(d, ob, 'out', 1.0, out)


def show_pose(d, ob, name, t):
    for tr in ob.animation_data.nla_tracks:
        tr.mute = tr.name != name
    bpy.context.scene.frame_set(round(t * FPS))


def finish(d, name, who, work):
    import time
    t0 = time.time()
    lap = lambda what: print(f'TIEMPO {what} {time.time() - t0:.0f}s')
    os.makedirs(os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'recursos', 'modelos'), exist_ok=True)
    highs = [p[0] for p in d.parts]
    lows = [p[1] for p in d.parts]
    for o in [*lows, d.mouth_ob, d.buttons_ob]:
        o.hide_render = True
    bake_ao_vertex(highs)
    lap('ao')
    ob = build_armature(d, name)
    for i, (high, low, fn, group, uv) in enumerate(d.parts):
        weight(low, fn, ob)
        at = low.data.attributes.new('part', 'INT', 'FACE')
        at.data.foreach_set('value', [i] * len(low.data.polygons))
        for a in ('Col', 'Rough', 'AO'):
            if a in low.data.color_attributes:
                low.data.color_attributes.remove(low.data.color_attributes[a])
    lap('pesos')
    # Un solo despliegue para todo el muñeco
    names = [low.name for low in lows]
    whole = join(lows, 'todo')
    whole.hide_render = False
    unwrap(whole, {i: p[4] for i, p in enumerate(d.parts)}, margin=.003)
    # Se vuelve a separar por pieza para hornear cada una contra su original
    pairs = []
    for i, (high, *_rest) in enumerate(d.parts):
        c = whole.copy()
        c.data = whole.data.copy()
        bpy.context.scene.collection.objects.link(c)
        import bmesh
        bm = bmesh.new()
        bm.from_mesh(c.data)
        lay = bm.faces.layers.int['part']
        bmesh.ops.delete(bm, geom=[f for f in bm.faces if f[lay] != i], context='FACES')
        bm.to_mesh(c.data)
        bm.free()
        pairs.append((high, c))
    whole.hide_render = True
    lap('uv')
    imgs = bake_parts(pairs, 2048, name)
    lap('horneado')
    mat = final_material(name, imgs, work)
    head_parts = {i for i, p in enumerate(d.parts) if p[3] == 'head'}
    groups = {'body': [], 'head': []}
    for i, (high, c) in enumerate(pairs):
        set_mat(c, mat)
        groups['head' if i in head_parts else 'body'].append(c)
    for h in highs:
        bpy.data.objects.remove(h)
    bpy.data.objects.remove(whole)
    body, head = join(groups['body'], f'{name}_cuerpo'), join(groups['head'], f'{name}_cabeza')
    simple = attr_material(f'{name}_simple', 'Col', emit=False)
    nt = simple.node_tree
    bs = next(n for n in nt.nodes if n.type == 'BSDF_PRINCIPLED')
    for l in list(bs.inputs['Roughness'].links):
        nt.links.remove(l)
    bs.inputs['Roughness'].default_value = .4
    d.mouth_ob.name, d.buttons_ob.name = f'{name}_boca', f'{name}_botones'
    meshes = [body, head, d.mouth_ob, d.buttons_ob]
    for m in meshes:
        m.hide_render = False
        if m in (d.mouth_ob, d.buttons_ob):
            set_mat(m, simple)
            weight(m, lambda co: {'head': 1}, ob)
        for a in ('part',):
            if a in m.data.attributes:
                m.data.attributes.remove(m.data.attributes[a])
        m.parent = ob
        mod = m.modifiers.new('rig', 'ARMATURE')
        mod.object = ob
    ob['parpado'] = float(d.lid_open)
    from types import SimpleNamespace
    import pickle
    with open(f'{work}/{name}.pkl', 'wb') as f:
        pickle.dump(dict(cfg=d.cfg, hand_scale=d.hand_scale, head=tuple(d.head)), f)
    bpy.ops.wm.save_as_mainfile(filepath=f'{work}/{name}.blend')
    animate(name, who, work)


def animate(name, who, work):
    """Segunda etapa: animaciones, GLB y lámina de poses, sobre el .blend ya horneado."""
    import pickle
    from types import SimpleNamespace
    with open(f'{work}/{name}.pkl', 'rb') as f:
        d = SimpleNamespace(**pickle.load(f))
    d.head = V(d.head)
    here = os.path.dirname(os.path.abspath(__file__))
    out = os.path.join(here, '..', 'recursos', 'modelos')
    ob = bpy.data.objects[name]
    meshes = [bpy.data.objects[f'{name}_{x}'] for x in ('cuerpo', 'cabeza', 'boca', 'botones')]
    actions(d, ob, who)
    for tr in ob.animation_data.nla_tracks:
        tr.mute = False
    bpy.ops.object.select_all(action='DESELECT')
    for o in (ob, *meshes):
        o.select_set(True)
    bpy.ops.export_scene.gltf(filepath=os.path.join(out, f'{name}.glb'), use_selection=True, export_format='GLB', export_animations=True, export_animation_mode='NLA_TRACKS',
                              export_force_sampling=True, export_morph=True, export_morph_normal=False, export_extras=True, export_yup=True, export_tangents=False, export_vertex_color='MATERIAL',
                              export_optimize_animation_size=True, export_def_bones=False)
    tris = sum(len(p.vertices) - 2 for m in meshes for p in m.data.polygons)
    print('EXPORTADO', name, 'triángulos', tris)
    # Avatar redondo para las tarjetas del HUD
    meshes[3].hide_render = True
    show_pose(d, ob, 'idle' if who != 3 else 'think', 0)
    keys = meshes[2].data.shape_keys.key_blocks
    keys['sonrisa'].value = .55
    sc = bpy.context.scene
    z = d.head.z
    preview(f'{work}/avatar-{who}.png', (-.28, -1.5, z + .2), (0, -.09, z + .13), (256, 256), 95, 48, .6)
    keys['sonrisa'].value = 0
    # Lámina de poses, para revisar sin abrir Blender
    meshes[3].hide_render = True
    import bmesh as _b
    bm = _b.new()
    from lib import box, from_bm, hexc, lathe, paint
    box(bm, (0, -1.15, TABLE - .02), (2, 1.8, .04))
    table = from_bm('mesa', bm)
    paint(table, hexc('#205e2a'))
    set_mat(table, attr_material('m_col', 'Col', emit=False))
    bm = _b.new()
    lathe(bm, [(.058, 0), (.05, .15), (0, .15)])
    cup = from_bm('vaso', bm)
    paint(cup, hexc('#6b3f24'))
    set_mat(cup, attr_material('m_col', 'Col', emit=False))
    con = cup.constraints.new('COPY_TRANSFORMS')
    con.target, con.subtarget = ob, 'cup'
    cup.data.transform(Matrix.Rotation(math.radians(-90), 4, 'X'))
    z = d.head.z
    for n, t in (('idle', 1), ('shake', .1), ('peekLoop', 1), ('call', .6), ('doubt', .8), ('caught', 1.4), ('gloat', 1.2), ('believe', .5), ('win', .2), ('out', 1)):
        show_pose(d, ob, n, t)
        preview(f'{work}/p{who}_{n}.png', (-.5, -1.75, z + .22), (0, -.1, z - .1), (400, 400), 42, 10)
    print('POSES LISTAS')
