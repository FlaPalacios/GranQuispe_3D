"""Esqueleto, pesos, animaciones y exportación de un muñeco.

Las animaciones se calculan cuadro por cuadro con cinemática inversa propia: cada una es una
función de pistas (canal -> claves). Los huesos `cup`, `vaso` y `botella` llevan esos objetos,
así las manos y lo que agarran siempre van juntos en el navegador. Nada atraviesa nada: los
dedos se cierran hasta tocar (ver `curl`) y el codo se acomoda para librar mesa y cuerpo.
"""
import math
import os

import bpy
from mathutils import Euler, Matrix, Vector

from lib import V, attr_material, bake_ao_vertex, bake_parts, final_material, join, preview, set_mat, smooth, unwrap
from cuerpo import FINGERS, JOINTS, PALM, finger_at, thumb_pts

FPS = 24
TABLE = 0.74
RIM = .010  # cuánto sobresale el aro de madera del paño (objetos.py)
CUP = V((0, -.48, TABLE))  # dónde descansa el cubilete frente al muñeco, sin tocar el aro
GLASS = V((.29, -.50, TABLE))  # y su vaso de cerveza, a su izquierda
BOTTLE = V((-.27, -.10, .67))  # la botella sale de al lado del banco, bajo la mesa
SEAT = 1.17  # del centro de la mesa al asiento
ARM_R = {1: .031, 2: .049, 3: .035, 4: .053}  # grosor del antebrazo con su manga
CUP_H, CUP_R0, CUP_R1 = .165, .064, .052
GLASS_H, GLASS_R0, GLASS_R1 = .118, .028, .035
BOTTLE_H, BOTTLE_R = .285, .037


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
        hip, kn, foot = d.leg[k]
        bone(f'thigh.{k}', hip, kn, 'hips', V((0, 0, 1)))
        bone(f'shin.{k}', kn, foot, f'thigh.{k}', V((0, -1, 0)))
        a = d.arm[k]
        m = a['hand']
        zax = m.to_3x3() @ V((0, 0, 1))
        bone(f'upper.{k}', a['shoulder'], a['elbow'], 'chest', zax)
        bone(f'delt.{k}', a['shoulder'], a['elbow'], 'chest', zax)
        bone(f'fore.{k}', a['elbow'], a['wrist'], f'upper.{k}', zax)
        bone(f'roll.{k}', a['elbow'], a['wrist'], f'fore.{k}', zax)
        s, sc = a['s'], d.hand_scale
        mm = m @ Matrix.Scale(sc, 4)
        bone(f'hand.{k}', a['wrist'], mm @ V((0, PALM, 0)), f'fore.{k}', zax)
        for i in range(4):
            par = f'hand.{k}'
            for j in range(3):
                n = f'f{i}{j + 1}.{k}'
                bone(n, mm @ finger_at(s, i, JOINTS[j]), mm @ finger_at(s, i, JOINTS[j + 1]), par, zax)
                par = n
        t = thumb_pts(s)
        bone(f'thumb1.{k}', mm @ t[1], mm @ t[2], f'hand.{k}', zax)
        bone(f'thumb2.{k}', mm @ t[2], mm @ t[3], f'thumb1.{k}', zax)
    for n, c in (('cup', CUP), ('vaso', GLASS), ('botella', BOTTLE)):
        bone(n, c, c + V((0, 0, .1)), None, back)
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


# ---------- Superficies: distancia con signo a lo que no se debe atravesar ----------

def table_sd(p):
    d = math.hypot(p.x, p.y + SEAT)
    if p.z < .70:
        return max(d - .92, .68 - p.z)
    top = TABLE + RIM * smooth(.765, .782, d)
    return max(p.z - top, d - .918)


def cone_sd(m, h, r0, r1):
    """Cono recto (cubilete, vaso, botella) parado en el origen de m."""
    inv = m.inverted()

    def f(p):
        q = inv @ p
        return max(math.hypot(q.x, q.y) - (r0 + (r1 - r0) * q.z / h), q.z - h, -q.z)
    return f


def ell_sd(m, c, r):
    inv = m.inverted()
    c, k = V(c), min(r)

    def f(p):
        q = inv @ p - c
        return (math.sqrt((q.x / r[0]) ** 2 + (q.y / r[1]) ** 2 + (q.z / r[2]) ** 2) - 1) * k
    return f


# ---------- Agarres ----------
# Una mano es: posición de muñeca, dirección de los dedos y normal del dorso (para la izquierda;
# la derecha es su espejo en X). Los dedos: índice, resto y pulgar (0 estirado, 1 puño)
REST_F = (.16, .22, .1)
OPEN, FIST = (0, 0, 0), (1, 1, .9)


def mir(v):
    return (-v[0], v[1], v[2], -v[3], v[4], v[5], -v[6], v[7], v[8])


def rest_l(d):
    """Mano apoyada: la muñeca libra el aro de madera y los dedos caen al paño."""
    return (.155, -.37, TABLE + .013 + d.arm_r, -.40, -.88, -.10 - d.arm_r * 3.2, .1, -.25, 1.0)


def side_grip(d, r, z):
    """Palma contra el costado de algo redondo de radio r, a la altura z."""
    sc = d.hand_scale
    return (r + .0215 * sc, .050 * sc, z, -.06, -1, 0, 1, -.06, 0)


def top_grip(d):
    """Palma sobre la base del cubilete, que queda arriba."""
    sc = d.hand_scale
    return (.012, .055 * sc, CUP_H + .0225 * sc, -.12, -1, -.03, 0, -.03, 1)


def base_channels(d):
    r = rest_l(d)
    g = side_grip(d, CUP_R0 + (CUP_R1 - CUP_R0) * .42, CUP_H * .42)
    return dict(hips=[(0, (0, 0, 0))], hrot=[(0, (0, 0, 0))], spine=[(0, (9, 0, 0))], chest=[(0, (4, 0, 0))], neck=[(0, (-2, 0, 0))], head=[(0, (-6, 0, 0))],
                hl=[(0, r)], hr=[(0, mir(r))], fl=[(0, REST_F)], fr=[(0, REST_F)],
                cup=[(0, (*CUP, 0, 0, 0))], vaso=[(0, (*GLASS, 0, 0, 0))], botella=[(0, (*BOTTLE, 0, 0, 0))],
                # Agarre: cuánto (0 suelta, 1 agarrada), a qué distancia de la superficie y qué
                cl=[(0, (0,))], cr=[(0, (0,))], sl=[(0, (0,))], sr=[(0, (0,))], ol='cup', gl=[(0, g)], gr=[(0, mir(g))],
                sip=[(0, (0, 0))],  # vaso en la boca: cuánto y con qué inclinación
                feet=[(0, (0, 0, 0))])


def aim(o, y, z):
    y = y.normalized()
    z = (z - y * z.dot(y)).normalized()
    m = Matrix((y.cross(z), y, z)).transposed().to_4x4()
    m.translation = o
    return m


def solve(d, ob, ch, t, swivel=None):
    """Evalúa las pistas en t. Devuelve la matriz local de cada hueso y el giro de cada codo."""
    rest, parent = d.rest, d.parent
    g = lambda c: track(ch.get(c, d.base[c]), t)
    pose, turns = {}, {}
    follow = lambda n: pose[parent[n]] @ rest[parent[n]].inverted() @ rest[n]

    def place(n, rot=(0, 0, 0), move=(0, 0, 0)):
        """rot en grados: (adelante, giro a su izquierda, ladeo a su izquierda)."""
        p = parent[n]
        r = Euler((math.radians(rot[0]), 0, math.radians(rot[1])), 'XYZ').to_matrix() @ Euler((0, math.radians(rot[2]), 0)).to_matrix()
        # El giro se expresa en ejes del muñeco, alrededor de la cabeza del hueso
        h = rest[n].to_translation()
        pose[n] = (pose[p] @ rest[p].inverted() if p else Matrix.Identity(4)) @ Matrix.Translation(h + V(move)) @ r.to_4x4() @ Matrix.Translation(-h) @ rest[n]
    place('hips', g('hrot'), g('hips'))
    for n in ('spine', 'chest', 'neck', 'head'):
        place(n, g(n))
    for k in 'LR':
        for b in ('eye', 'lid', 'brow'):
            place(f'{b}.{k}')
    world = lambda n: pose[n] @ rest[n].inverted()

    # Piernas: los pies se quedan donde están aunque la cadera se mueva
    for k in 'LR':
        th, sh = f'thigh.{k}', f'shin.{k}'
        hip = follow(th).to_translation()
        l1, l2 = d.leg_len
        foot = d.foot[k] + V(g('feet'))
        dv = foot - hip
        dist = min(max(dv.length, .12), (l1 + l2) * .999)
        dn = dv.normalized()
        hint = world('hips').to_3x3() @ V((0, -.8, .6))
        hint = (hint - dn * hint.dot(dn)).normalized()
        ca = max(-1, min(1, (l1 * l1 + dist * dist - l2 * l2) / (2 * l1 * dist)))
        kn = hip + (dn * ca + hint * math.sqrt(1 - ca * ca)) * l1
        side = V((1, 0, 0))
        for n, a, b in ((th, hip, kn), (sh, kn, hip + dn * dist)):
            y = (b - a).normalized()
            pose[n] = aim(a, b - a, y.cross(side))

    obj = {}
    for n, c0 in (('cup', CUP), ('vaso', GLASS), ('botella', BOTTLE)):
        c = g(n)
        obj[n] = Matrix.Translation(c[:3]) @ Euler([math.radians(x) for x in c[3:]], 'XYZ').to_matrix().to_4x4()
    w, tilt = g('sip')
    if w > 0:
        # El borde del vaso en los labios
        a = math.radians(-tilt)
        r = world('head').to_3x3() @ (Matrix.Rotation(a, 3, 'X') @ Matrix.Rotation(math.radians(-52), 3, 'Z'))
        lips = world('head') @ (V(d.cfg['mouth']) + V((0, -.006, 0)))
        edge = world('head').to_3x3() @ (Matrix.Rotation(a, 3, 'X') @ V((0, GLASS_R1 * .92, GLASS_H)))
        q0, q1 = obj['vaso'].to_quaternion(), r.to_quaternion()
        m = q0.slerp(q1, w).to_matrix().to_4x4()
        m.translation = obj['vaso'].to_translation().lerp(lips - edge, w)
        obj['vaso'] = m
    for n, c0 in (('cup', CUP), ('vaso', GLASS), ('botella', BOTTLE)):
        pose[n] = obj[n] @ Matrix.Translation(-c0) @ rest[n]

    skull = [ell_sd(world('head') @ Matrix.Translation(d.head), c, r) for c, r in d.cfg['skull']]
    body = [ell_sd(world(n), c, r) for n, (c, r) in zip(('chest', 'spine'), d.cfg['body'])]
    things = [cone_sd(obj['vaso'], GLASS_H, GLASS_R0, GLASS_R1)]
    if not ch.get('away'):  # con el cubilete en otro sitio, los dedos esquivaban la nada
        things.append(cone_sd(obj['cup'], CUP_H, CUP_R0, CUP_R1))
    if swivel is not None:
        for n, h, r0, r1 in (('cup', CUP_H, CUP_R0 - .002, CUP_R1), ('vaso', GLASS_H, GLASS_R0, GLASS_R1), ('botella', BOTTLE_H, .036, .016)):
            if n == 'botella' and ch.get('or') != 'botella' or n == 'cup' and ch.get('away'):
                continue
            deep = min(table_sd(obj[n] @ V((r * math.cos(a), r * math.sin(a), z))) for z, r in ((0, r0), (h, r1)) for a in (math.tau * i / 16 for i in range(16)))
            d.sunk[n] = min(d.sunk.get(n, 9), deep)
    if ch.get('or') == 'botella':
        things.append(cone_sd(obj['botella'], BOTTLE_H * .62, BOTTLE_R, BOTTLE_R))

    for k, s in (('L', 1), ('R', -1)):
        lo = k.lower()
        free, grip, w = g(f'h{lo}'), g(f'g{lo}'), g(f'c{lo}')[0]
        held = obj[ch.get(f'o{lo}', 'cup')]
        gb = V(grip[6:9]).normalized()
        gp = held @ (V(grip[:3]) + gb * g(f's{lo}')[0])
        gf, gb = held.to_3x3() @ V(grip[3:6]), held.to_3x3() @ gb
        wr = V(free[:3]).lerp(gp, w)
        f = (V(free[3:6]).normalized() * (1 - w) + gf.normalized() * w).normalized()
        b = V(free[6:9]).normalized() * (1 - w) + gb * w
        b = (b - f * b.dot(f)).normalized()
        up, fo = d.cfg['upper'], d.cfg['fore']
        shp = follow(f'upper.{k}').to_translation()
        dv = wr - shp
        dist = max(min(dv.length, (up + fo) * .998), .10)
        d.stretch = max(d.stretch, dv.length - dist)
        dn = dv.normalized()
        wr = shp + dn * dist
        ca = max(-1, min(1, (up * up + dist * dist - fo * fo) / (2 * up * dist)))
        hint = V((s * .72, .32, -.62))
        hint = (hint - dn * hint.dot(dn)).normalized()
        ortho = dn.cross(hint) * s
        elbow = lambda q: shp + dn * up * ca + (hint * math.cos(q) + ortho * math.sin(q)) * up * math.sqrt(max(0, 1 - ca * ca))
        if swivel is None:
            # El codo cae hacia afuera, salvo que el brazo atravesara la mesa o el cuerpo
            def cost(q):
                el = elbow(q)
                c = .05 * q * q
                for i in range(7):
                    p = el.lerp(wr, i / 6.5)
                    c += 9e3 * max(0, d.arm_r + .004 - table_sd(p)) ** 2
                    for sd in (*body, *(skull if i < 5 else ())):
                        c += 5e3 * max(0, d.arm_r + .004 - sd(p)) ** 2
                p = shp.lerp(el, .7)
                for sd in body:
                    c += 2e3 * max(0, d.arm_r - sd(p)) ** 2
                # Una muñeca muy quebrada se ve rota
                return c + .35 * max(0, .25 - (wr - el).normalized().dot(f)) ** 2
            q = min((math.radians(x) for x in range(-100, 141, 8)), key=cost)
            turns[k] = min((q + math.radians(x) for x in range(-6, 7, 2)), key=cost)
            continue
        el = elbow(swivel[k])
        fdir = (wr - el).normalized()
        bb = (b - fdir * b.dot(fdir)).normalized()
        # La manga llega al codo y a la muñeca sin torcerse, y lo que gira la mano se reparte por
        # todo el brazo: junto en un solo hueso, la estrangulaba en el hombro
        rest_u = follow(f'upper.{k}').to_3x3()
        udir = (el - shp).normalized()
        swing = rest_u.col[1].rotation_difference(udir)
        zu = swing @ rest_u.col[2]
        zo = udir.rotation_difference(fdir) @ zu
        twist = math.atan2(zo.cross(bb).dot(fdir), zo.dot(bb))
        # Pasada la media vuelta sigue de largo por el mismo lado, sin saltar al otro
        last = d.turned.get(k, 0)
        twist += math.tau * round((last - twist) / math.tau)
        d.turned[k] = twist
        d.twist = max(d.twist, abs(twist))
        turn = lambda axis, z, part: Matrix.Rotation(twist * part, 3, axis) @ z
        pose[f'upper.{k}'] = aim(shp, udir, turn(udir, zu, .15))
        pose[f'fore.{k}'] = aim(el, fdir, turn(fdir, zo, .40))
        pose[f'roll.{k}'] = aim(el, fdir, turn(fdir, zo, .90))
        # El hombro gira la mitad que el brazo: reparte el pliegue y no deja un escalón
        half = follow(f'delt.{k}').to_quaternion().slerp(pose[f'upper.{k}'].to_quaternion(), .5).to_matrix().to_4x4()
        half.translation = shp
        pose[f'delt.{k}'] = half
        if w < .5:
            # Una mano suelta se levanta lo justo para que los dedos, estirados, libren la mesa:
            # antes se quebraban hacia atrás para esquivarla
            side_ = f.cross(b)
            reach = (PALM + .085) * d.hand_scale
            spin = lambda deg: Matrix.Rotation(math.radians(deg), 3, side_)
            over_ = lambda f, b: min(table_sd(wr + f * reach * u - b * .012 * d.hand_scale) for u in (.6, .8, 1))
            lift_ = next((x for x in range(0, 46) if over_(spin(x) @ f, spin(x) @ b) >= .001), 0) * (1 - 2 * w)
            f, b = spin(lift_) @ f, spin(lift_) @ b
        hm = Matrix((f.cross(b), f, b)).transposed().to_4x4()
        hm.translation = wr
        pose[f'hand.{k}'] = hm
        palm = min(min(sd(hm @ (V(p) * d.hand_scale)) for sd in (table_sd, *things, *skull)) - r * d.hand_scale for p, r in (((0, .03, 0), .015), ((.026, .06, 0), .011), ((-.026, .06, 0), .011)))
        d.deep = min(d.deep, palm)
        fi = g(f'f{lo}')
        solids = [table_sd, *things, *skull]

        def curl(bn, axis, want, least, r, w=w):
            """Dobla una falange hacia `want` grados y para apenas toca algo."""
            m0 = follow(bn)
            ln = d.bone_len[bn]

            def clear(a):
                m = m0 @ axis(a)
                return min(sd(m @ V((0, ln * u, 0))) for sd in solids for u in (.35, .7, 1)) - r
            a = want
            while a > least and clear(a) < 0:
                a -= 5
            if a < want and clear(a + 2.5) >= 0:
                a += 2.5
            pose[bn] = m0 @ axis(a)
        grab = lambda free_deg, full: free_deg * (1 - w) + full * w
        flex = lambda a: Matrix.Rotation(math.radians(-a), 4, 'X')
        for i in range(4):
            bend = fi[0] if i == 0 else fi[1]
            r = FINGERS[i][3] * d.hand_scale
            for j, full in enumerate((78, 92, 62)):
                curl(f'f{i}{j + 1}.{k}', flex, grab(bend * full, 88), (-16, -5, -3)[j], r + .0015)
        # El pulgar se cierra cruzando la palma
        cross = lambda a: Matrix.Rotation(math.radians(s * .75 * a), 4, 'Z') @ Matrix.Rotation(math.radians(-.75 * a), 4, 'X')
        curl(f'thumb1.{k}', lambda a: Matrix.Rotation(math.radians(-a), 4, 'X') if w > .5 else cross(a), grab(fi[2] * 48, 60), -55, .0135 * d.hand_scale)
        curl(f'thumb2.{k}', cross, grab(fi[2] * 60, 60), -25, .012 * d.hand_scale)
    if swivel is None:
        return turns
    out = {}
    for n, m in pose.items():
        p = parent[n]
        out[n] = (pose[p] @ rest[p].inverted() @ rest[n]).inverted() @ m if p else rest[n].inverted() @ m
    return out


LOOPED = {'idle', 'think', 'shake', 'peekLoop', 'win', 'sleep'}


def make_action(d, ob, name, dur, ch, extra=None):
    act = bpy.data.actions.new(name)
    ob.animation_data_create()
    ob.animation_data.action = act
    frames = max(1, round(dur * FPS))
    prev = {}
    d.stretch, d.deep, d.sunk, d.twist, d.turned = 0, 9, {}, 0, {}
    chans = [extra(f / FPS, ch) if extra else ch for f in range(frames + 1)]
    # Primero el giro de cada codo, suavizado en el tiempo para que no salte
    raw = [solve(d, ob, c, f / FPS) for f, c in enumerate(chans)]
    for f, c in enumerate(chans):
        near = [(raw[(f + j) % frames] if name in LOOPED else raw[min(max(f + j, 0), frames)], 3 - abs(j)) for j in range(-2, 3)]
        sw = {k: sum(r[k] * w for r, w in near) / 9 for k in 'LR'}
        for n, m in solve(d, ob, c, f / FPS, sw).items():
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
            if n in ('hips', 'cup', 'vaso', 'botella'):
                pb.location = loc
                pb.keyframe_insert('location', frame=f)
    print(f'  {name}: estiramiento {d.stretch * 1000:.0f} mm, palma {min(d.deep, .05) * 1000:.0f} mm, giro {math.degrees(d.twist):.0f}°, objetos ' + ' '.join(f'{n} {x * 1000:.1f}' for n, x in d.sunk.items()))
    act.use_fake_user = True
    tr = ob.animation_data.nla_tracks.new()
    tr.name = name
    tr.strips.new(name, 0, act)
    ob.animation_data.action = None
    return act


def C(x=0, y=0, z=0, rx=0, ry=0, rz=0):
    return (CUP.x + x, CUP.y + y, CUP.z + z, rx, ry, rz)


def prepare(d, ob, who):
    """Medidas del esqueleto en reposo que usa `solve`."""
    bones = ob.data.bones
    d.rest = {b.name: b.matrix_local.copy() for b in bones}
    d.parent = {b.name: b.parent.name if b.parent else None for b in bones}
    d.bone_len = {b.name: b.length for b in bones}
    d.foot = {k: bones[f'shin.{k}'].tail_local.copy() for k in 'LR'}
    d.leg_len = (bones['thigh.L'].length, bones['shin.L'].length)
    d.arm_r = ARM_R[who]
    d.stretch, d.deep, d.sunk, d.twist, d.turned = 0, 9, {}, 0, {}
    d.base = base_channels(d)


def actions(d, ob, who):
    """Repertorio. La energía y algunos gestos cambian con cada personaje."""
    prepare(d, ob, who)
    e = {1: 1.25, 2: .7, 3: .8, 4: 1.0}[who]  # qué tan movido es
    sin, TAU = math.sin, math.tau
    RL, RR = d.base['hl'][0][1], d.base['hr'][0][1]
    ar = d.arm_r
    low = TABLE + .017 + ar  # altura de muñeca que libra el aro
    TOP = top_grip(d)
    SIDE = d.base['gl'][0][1]

    def add(ch, name, fn):
        """Suma un vaivén a una pista."""
        base = ch.get(name, d.base[name])
        return lambda t: [(t, tuple(a + b for a, b in zip(track(base, t), fn(t))))]

    def breathing(t, ch, amp=1.0, period=4.0):
        w = TAU / period
        out = dict(ch)
        out['chest'] = add(ch, 'chest', lambda t: (1.4 * amp * sin(w * t), 0, .5 * amp * sin(w * t + 1)))(t)
        out['head'] = add(ch, 'head', lambda t: (-1.2 * amp * sin(w * t - .5), 1.5 * amp * sin(w * t + 2), .8 * amp * sin(w * t + 1)))(t)
        return out

    # Reposo: manos sobre la mesa y, en cada uno, una maña distinta
    idle = {'away': True}
    if who == 1:  # tamborilea los dedos
        def idle_x(t, ch):
            o = breathing(t, ch, 1.2)
            on = 1 if 1 < t < 3 else 0
            o['fr'] = [(t, (.05 + .3 * on * max(0, sin(TAU * t * 2)), .1 + .3 * on * max(0, sin(TAU * t * 2 + 1.4)), .1))]
            return o
    elif who == 2:  # manos juntas
        idle['hl'] = [(0, (.115, -.335, low + .03, -.86, -.48, -.18, .2, -.3, .95))]
        idle['hr'] = [(0, (-.115, -.365, low, .88, -.45, -.16, -.1, -.2, 1))]
        idle['fl'] = idle['fr'] = [(0, (.35, .4, .2))]
        idle_x = lambda t, ch: breathing(t, ch, .8)
    elif who == 3:  # mejilla apoyada en el puño
        idle['spine'] = [(0, (11, 0, 5))]
        idle['head'] = [(0, (2, -4, 13))]
        idle['hl'] = [(0, (.190, -.235, 1.055, -.18, .12, .97, .62, -.75, .2))]
        idle['fl'] = [(0, (.95, .95, .6))]
        idle_x = lambda t, ch: breathing(t, ch, .5, 4)
    else:  # antebrazos sobre la mesa
        idle['hl'] = [(0, (.150, -.345, low, -.93, -.32, -.22, 0, -.22, 1))]
        idle['hr'] = [(0, (-.150, -.40, low, .93, -.32, -.22, 0, -.22, 1))]
        idle_x = lambda t, ch: breathing(t, ch, 1.1)
    make_action(d, ob, 'idle', 4, idle, idle_x)

    # En partida, con el cubilete delante y esperando su decisión: se inclina y mira
    near = (.175, -.385, low, -.30, -.9, -.12 - ar * 3, .1, -.25, 1)
    lean = dict(spine=[(0, (15, 0, 0))], chest=[(0, (6, 0, 0))], head=[(0, (-8, 0, 0))], hl=[(0, near)], hr=[(0, mir(near))])
    make_action(d, ob, 'think', 4, lean, lambda t, ch: {**breathing(t, ch, 1), 'fl': [(t, (.05 + .35 * max(0, sin(TAU * t * 1.5)), .1 + .3 * max(0, sin(TAU * t * 1.5 - .9)), .1))]})

    # Tomar el cubilete y sacudirlo en bucle
    hold = dict(spine=[(0, (13, 0, 0))], cl=[(0, (1,))], cr=[(0, (1,))])
    grab = dict(spine=[(0, (9, 0, 0)), (.3, (13, 0, 0))], cl=[(0, (0,)), (.2, (1,))], cr=[(0, (0,)), (.2, (1,))], sl=[(0, (.06,)), (.14, (.045,)), (.27, (0,))], sr=[(0, (.06,)), (.14, (.045,)), (.27, (0,))],
                fl=[(0, REST_F), (.1, OPEN)], fr=[(0, REST_F), (.1, OPEN)], cup=[(0, C()), (.27, C()), (.5, C(0, .05, .2, 0, 0, 0))])
    make_action(d, ob, 'grab', .5, grab)

    def shake_x(t, ch):
        w = TAU / .28
        o = dict(ch)
        o['cup'] = [(t, C(.016 * e * sin(w * t + .6), .05 + .012 * sin(w * t), .2 + .042 * e * sin(w * t), 14 * sin(w * t + .5), 12 * e * sin(w * t), 0))]
        o['chest'] = [(t, (4 + 2.2 * e * sin(w * t + .8), 2 * sin(w * t / 2), 0))]
        o['head'] = [(t, (-6 + 3 * e * sin(w * t + 1.4), 0, 4 * e * sin(w * t / 2)))]
        return o
    make_action(d, ob, 'shake', .56, hold, shake_x)

    # Golpe contra la mesa
    slam = {**hold, 'spine': [(0, (13, 0, 0)), (.13, (7, 0, 0)), (.24, (17, 0, 0), 'in'), (.5, (14, 0, 0))],
            'cup': [(0, C(0, .05, .2)), (.13, C(0, .06, .27, -10)), (.24, C(), 'in'), (.29, C(0, 0, .010)), (.35, C())],
            'head': [(0, (-6, 0, 0)), (.24, (4, 0, 0)), (.5, (-5, 0, 0))]}
    make_action(d, ob, 'slam', .5, slam)

    # Mirar a escondidas: una mano inclina el cubilete hacia sí y la otra hace casita
    shield = (.165, -.385, low + .012, -.42, -.9, .02, .85, -.42, .3)
    tilted = C(0, -.016, .046, 44)
    peek = dict(spine=[(0, (14, 0, 0)), (.4, (19, 0, 0))], chest=[(0, (4, 0, 0)), (.4, (9, 0, 0))], neck=[(0, (-2, 0, 0)), (.4, (8, 0, 0))], head=[(0, (-5, 0, 0)), (.4, (14, 0, -5))],
                cup=[(0, C()), (.18, C()), (.45, tilted)],
                cl=[(0, (1,)), (.1, (1,)), (.3, (0,))], sl=[(0, (0,)), (.12, (.045,))], cr=[(0, (1,))], sr=[(0, (0,))],
                fl=[(0, (.2, .25, .1))], fr=[(0, OPEN)], hl=[(0, shield)])
    make_action(d, ob, 'peek', .5, peek)
    held = {k: [(0, v[-1][1])] for k, v in peek.items()}
    make_action(d, ob, 'peekLoop', 4, held, lambda t, ch: breathing(t, ch, .6))

    # Cantar: suelta el cubilete tapado y anuncia con la mano
    pitch = 1 if who != 2 else .6
    call = dict(spine=[(0, (19, 0, 0)), (.3, (12, 0, 0)), (.55, (14 * pitch, -5, 0), 'back'), (1.3, (12, -4, 0)), (1.7, (9, 0, 0))],
                head=[(0, (6, 0, 0)), (.3, (-10, 0, 0)), (.5, (3, 4, 4), 'back'), (.75, (-6, 2, 2)), (1.0, (1, 4, 4)), (1.7, (-6, 0, 0))],
                cup=[(0, tilted), (.18, C()), (1.7, C())], cr=[(0, (1,)), (.28, (1,)), (.42, (0,))], sr=[(0, (0,)), (.18, (0,)), (.3, (.06,))],
                fr=[(0, OPEN), (.3, OPEN), (.5, (-.02, .85, .6)), (1.3, (-.02, .85, .6)), (1.7, REST_F)], hl=[(0, shield), (.4, RL)],
                hr=[(0, (-.20, -.30, 1.0, .05, -.5, .85, -.4, .8, .3)), (.36, (-.20, -.30, 1.0, .05, -.5, .85, -.4, .8, .3)), (.58, (-.13, -.41, 1.01, .1, -.98, .18, -.25, .2, .95), 'back'), (.82, (-.14, -.38, 1.04, .1, -.93, .35, -.25, .35, .9)), (1.02, (-.13, -.41, 1.0, .1, -.98, .15, -.25, .2, .95)),
                    (1.3, (-.13, -.40, 1.01, .1, -.98, .18, -.25, .2, .95)), (1.7, RR)])
    make_action(d, ob, 'call', 1.7, call)

    # Creer: hombros arriba, palmas abiertas y asiente
    shrug = (.29, -.27, .95, .50, -.80, .25, -.35, -.40, -.80)
    shrug2 = (.29, -.27, .94, .50, -.80, .20, -.35, -.40, -.80)
    bel = dict(spine=[(0, (9, 0, 0)), (.35, (3, 0, 0)), (1.0, (4, 0, 0)), (1.4, (9, 0, 0))],
               head=[(0, (-6, 0, 0)), (.3, (-4, 0, 11)), (.55, (8, 0, 9)), (.75, (-4, 0, 8)), (.95, (8, 0, 5)), (1.4, (-6, 0, 0))],
               hl=[(0, RL), (.35, shrug, 'back'), (.95, shrug2), (1.4, RL)], hr=[(0, RR), (.35, mir(shrug), 'back'), (.95, mir(shrug2)), (1.4, RR)],
               fl=[(0, REST_F), (.35, (.08, .15, 0)), (1.4, REST_F)], fr=[(0, REST_F), (.35, (.08, .15, 0)), (1.4, REST_F)])
    make_action(d, ob, 'believe', 1.4, bel)

    # Desconfiar: palmada en la mesa y dedo acusador
    slap = (.20, -.385, low - .006, -.2, -.95, -.12 - ar * 3, .05, -.2, 1)
    point = (-.13, -.45, 1.02, .10, -.99, .03, -.3, 0, .95)
    dou = dict(hips=[(0, (0, 0, 0)), (.25, (0, 0, .02)), (.4, (0, -.04, .03)), (1.9, (0, -.04, .03)), (2.3, (0, 0, 0))],
               spine=[(0, (9, 0, 0)), (.22, (-4, 6, 0)), (.4, (18, -8, 0), 'back'), (1.9, (16, -7, 0)), (2.3, (9, 0, 0))],
               head=[(0, (-6, 0, 0)), (.22, (-12, 0, 0)), (.4, (-6, 6, -6), 'back'), (1.9, (-8, 5, -7)), (2.3, (-6, 0, 0))],
               hl=[(0, RL), (.2, (.2, -.26, 1.0, -.2, -.8, .5, .3, .5, .8)), (.34, slap, 'in'), (1.9, slap), (2.3, RL)], fl=[(0, REST_F), (.3, OPEN), (1.9, OPEN), (2.3, REST_F)],
               hr=[(0, RR), (.22, (-.25, -.14, 1.10, -.05, -.3, .95, -.4, .85, .3)), (.4, point, 'back'), (1.0, (-.13, -.44, 1.03, .10, -.98, .08, -.3, 0, .95)), (1.9, point), (2.3, RR)],
               fr=[(0, REST_F), (.22, (.1, .95, .7)), (.4, (-.05, 1.0, .7)), (1.9, (-.05, 1.0, .7)), (2.3, REST_F)])
    make_action(d, ob, 'doubt', 2.3, dou)

    # Destapar: toma el cubilete, lo alza y lo deja parado a su derecha
    ASIDE = C(-.205, -.075, 0)
    away = (-.33, -.32, .96, .1, -.9, -.2, -.8, -.1, .6)
    lift = dict(spine=[(0, (9, 0, 0)), (.2, (17, 0, 0)), (.45, (14, 0, 0)), (.75, (20, 6, -3)), (.9, (20, 6, -3)), (1.25, (9, 0, 0))], head=[(0, (-6, 0, 0)), (.3, (10, 0, 0)), (1.1, (4, 0, 0))],
                cr=[(0, (0,)), (.12, (1,)), (.86, (1,)), (1.0, (0,))], sr=[(0, (.06,)), (.1, (.05,)), (.2, (0,)), (.80, (0,)), (.92, (.06,))], fr=[(0, OPEN)],
                hr=[(0, mir((.21, -.36, low + .03, -.2, -.95, -.1, .7, -.1, .7))), (.3, away), (1.02, away), (1.25, RR)],
                cup=[(0, C()), (.22, C()), (.42, C(-.01, .03, .20, 8, 0, 0)), (.57, C(-.11, .0, .18, 4, 0, 0)), (.78, ASIDE), (1.25, ASIDE)])
    make_action(d, ob, 'lift', 1.25, lift)

    # Pillado: manos a la cabeza o cara tapada, según quién, y se queda así
    if who in (1, 3):
        hl = (.182 if who == 1 else .165, -.165, d.head.z + .215, -.50, .18, .84, .80, -.52, .3)
        up_ = (.27, -.22, 1.12, .1, -.2, .97, .5, .8, .2)
        cau = dict(spine=[(0, (9, 0, 0)), (.18, (-9, 0, 0), 'out'), (.6, (13, 0, 0)), (1.6, (15, 0, 0))], head=[(0, (-6, 0, 0)), (.18, (-15, 0, 0), 'out'), (.6, (13, 0, 0)), (1.6, (15, 0, 0))],
                   hl=[(0, RL), (.2, up_), (.55, hl)], hr=[(0, RR), (.2, mir(up_)), (.55, mir(hl))], fl=[(0, REST_F), (.2, OPEN), (.55, (.5, .5, .1))], fr=[(0, REST_F), (.2, OPEN), (.55, (.5, .5, .1))])
    else:
        cau = dict(spine=[(0, (9, 0, 0)), (.18, (-8, 0, 0), 'out'), (.6, (12, 0, 0)), (1.6, (13, 0, 0))], head=[(0, (-6, 0, 0)), (.18, (-13, 0, 0), 'out'), (.6, (10, -8, 6)), (1.6, (12, -8, 6))],
                   hr=[(0, RR), (.2, (-.24, -.25, 1.05, 0, -.2, .97, -.4, .85, .2)), (.55, (-.115, -.335, d.head.z + .055, .40, .16, .90, -.25, -.95, .1))], fr=[(0, REST_F), (.2, OPEN), (.55, (.4, .4, .1))], fl=[(0, REST_F), (.5, (.8, .8, .5))])
    make_action(d, ob, 'caught', 3, cau, lambda t, ch: {**ch, 'head': add(ch, 'head', lambda t: (0, 6 * sin(TAU * t / .8) * smooth(.6, 1, t) * smooth(3, 2.6, t), 0))(t)})

    # Burlarse: señala, se ríe sacudiéndose
    def laugh(t, ch):
        o = dict(ch)
        k = smooth(.3, .6, t)
        o['chest'] = [(t, (4 - 5 * k + 4.5 * e * k * abs(sin(TAU * t * 2.1)), 0, 0))]
        o['head'] = [(t, (-6 - 7 * k + 6 * e * k * abs(sin(TAU * t * 2.1 + .3)), 0, 6 * k * sin(TAU * t * .7)))]
        return o
    glo = dict(spine=[(0, (9, 0, 0)), (.4, (0, 0, 0))], hr=[(0, RR), (.35, (-.15, -.41, 1.0, .15, -.97, .12, -.3, 0, .95), 'back')], fr=[(0, REST_F), (.35, (-.05, 1, .7))])
    make_action(d, ob, 'gloat', 3, glo, laugh)

    # Ganar: puños arriba en bucle
    def win_x(t, ch):
        o = dict(ch)
        b, b2 = abs(sin(TAU * t / 1.0)), abs(sin(TAU * t / 1.0 + .7))
        fist = lambda b: (.29, -.12, d.head.z + .20 + .09 * b * e, .05, -.12, .98, .75, .60, .15)
        o.update(hl=[(t, fist(b))], hr=[(t, mir(fist(b2)))], hips=[(t, (0, 0, .025 * b * e))], head=[(t, (-10 + 5 * b, 0, 6 * sin(TAU * t / 2)))], spine=[(t, (-3, 0, 4 * sin(TAU * t / 2)))])
        return o
    make_action(d, ob, 'win', 2, dict(fl=[(0, FIST)], fr=[(0, FIST)]), win_x)

    # ---------- Cerveza ----------
    G = side_grip(d, GLASS_R0 + (GLASS_R1 - GLASS_R0) * .5, GLASS_H * .46)
    g0 = lambda x=0, y=0, z=0, rx=0, ry=0, rz=0: (GLASS.x + x, GLASS.y + y, GLASS.z + z, rx, ry, rz)
    out_l = (.36, -.33, .93, .05, -.95, -.2, .8, 0, .6)  # por fuera del vaso, antes de tomarlo
    sip0, sip1 = (52, 78) if who != 3 else (55, 95)  # Don Cucho se lo termina
    drink = dict(away=True, ol='vaso', gl=[(0, G)], fl=[(0, REST_F), (.2, OPEN)], hl=[(0, d.base['hl'][0][1] if who != 3 else RL), (.25, out_l), (2.75, out_l), (3.2, RL)],
                 cl=[(0, (0,)), (.2, (0,)), (.36, (1,)), (2.72, (1,)), (2.9, (0,))], sl=[(0, (.06,)), (.34, (.05,)), (.5, (0,)), (2.6, (0,)), (2.74, (.05,))],
                 vaso=[(0, g0()), (.5, g0()), (.95, g0(-.16, .16, .22, 0, 0, -30)), (2.1, g0(-.16, .16, .22, 0, 0, -30)), (2.58, g0()), (3.2, g0())],
                 sip=[(0, (0, sip0)), (.7, (0, sip0)), (1.1, (1, sip0)), (1.85, (1, sip1)), (2.0, (1, sip0)), (2.3, (0, sip0))],
                 spine=[(0, (9, 0, 0)), (.4, (18, -6, 5)), (1.0, (5, 0, 0)), (2.1, (3, 0, 0)), (2.55, (18, -6, 5)), (3.2, (9, 0, 0))],
                 head=[(0, (-6, 0, 0)), (.4, (4, 10, 0)), (1.0, (-6, 0, 0)), (1.85, (-20, 0, 0)), (2.1, (-8, 0, 0)), (2.5, (4, 0, 0)), (2.8, (-10, 0, 6)), (3.2, (-6, 0, 0))])
    make_action(d, ob, 'drink', 3.2, drink)

    # Servirse: el vaso en una mano y la botella, que tenía al lado del banco, en la otra
    B = mir(side_grip(d, BOTTLE_R, .105))
    cupped = (.055, -.36, .925, 0, -14, -34)
    tip = Matrix.Rotation(math.radians(108), 3, 'Y') @ V((0, 0, BOTTLE_H))
    rim = V(cupped[:3]) + V((-.022, 0, GLASS_H + .018))
    over = (*(rim - tip), 0, 108, 0)
    level = (*(rim - (Matrix.Rotation(math.radians(70), 3, 'Y') @ V((0, 0, BOTTLE_H))) + V((-.03, 0, .06))), 0, 70, 0)
    down = (*BOTTLE, 0, 0, 0)
    up2 = (-.31, -.17, .92, 0, 14, 0)
    pour = dict(away=True, ol='vaso', gl=[(0, G)], gr=[(0, B)], fl=[(0, REST_F), (.2, OPEN)], fr=[(0, REST_F), (.2, OPEN)],
                hl=[(0, RL), (.25, out_l), (3.1, out_l), (3.6, RL)], cl=[(0, (0,)), (.2, (0,)), (.36, (1,)), (3.05, (1,)), (3.22, (0,))], sl=[(0, (.06,)), (.34, (.05,)), (.5, (0,)), (2.95, (0,)), (3.08, (.05,))],
                vaso=[(0, g0()), (.5, g0()), (1.2, cupped), (2.4, (*cupped[:3], 0, -4, -34)), (2.9, g0()), (3.6, g0())],
                hr=[(0, RR), (.12, (-.27, -.24, .93, .05, -.8, -.4, -.7, 0, .6)), (.27, (-.34, -.08, .82, .05, -.8, -.6, -.98, 0, .1)), (3.2, (-.34, -.08, .82, .05, -.8, -.6, -.98, 0, .1)), (3.4, (-.28, -.24, .93, .05, -.8, -.4, -.7, 0, .6)), (3.6, RR)],
                cr=[(0, (0,)), (.25, (0,)), (.42, (1,)), (3.02, (1,)), (3.2, (0,))], sr=[(0, (.07,)), (.4, (.05,)), (.5, (0,)), (2.95, (0,)), (3.05, (.04,))],
                botella=[(0, down), (.5, down), (.85, up2), (1.2, level), (1.45, over), (2.15, over), (2.35, level), (2.65, up2), (2.95, down), (3.6, down)],
                spine=[(0, (9, 0, 0)), (.3, (20, -4, 3)), (.55, (20, -4, 3)), (1.1, (8, 0, 0)), (2.4, (8, 0, 0)), (2.85, (20, -4, 3)), (3.1, (20, -4, 3)), (3.6, (9, 0, 0))],
                head=[(0, (-6, 0, 0)), (.45, (6, -18, 0)), (1.2, (13, 0, 4)), (2.4, (11, 0, 4)), (2.9, (4, 0, 0)), (3.6, (-6, 0, 0))])
    pour['or'] = 'botella'
    make_action(d, ob, 'pour', 3.6, pour)

    # ---------- Fuera: borracho dormido ----------
    # Se tambalea y luego, según quién, se desploma sobre la mesa o se va de espaldas con banco y todo
    sway = [(0, (9, 0, 0)), (.35, (6, 0, 12)), (.85, (13, 0, -14)), (1.35, (2, 0, 10))]
    nod = [(0, (-6, 0, 0)), (.35, (4, 0, 14)), (.85, (10, 0, -16)), (1.35, (-8, 0, 12))]
    tipped = (GLASS.x + .01, GLASS.y - .03, TABLE + GLASS_R1 + .001, 0, 90, 0)
    if who in (2, 4):
        fat = who == 4
        drop = dict(hips=[(0, (0, 0, 0)), (1.5, (0, 0, 0)), (1.85, (0, .10 if fat else .06, 0), 'in')], spine=[*sway, (1.85, (36, 0, 4), 'in'), (2.0, (33, 0, 4)), (2.15, (36, 0, 4))],
                    chest=[(0, (4, 0, 0)), (1.45, (4, 0, 0)), (1.85, (26, 0, 3), 'in')], neck=[(0, (-2, 0, 0)), (1.5, (-2, 0, 0)), (1.9, (6, 14, 0), 'in')],
                    hl=[(0, RL), (.85, (.24, -.28, .95, .2, -.9, .2, .3, .2, .9)), (1.4, (.26, -.30, 1.0, .3, -.9, .3, .3, .3, .9)), (1.88, (.25, -.44, low, -.55, -.80, -.16, .1, -.2, 1), 'in')],
                    hr=[(0, RR), (1.4, (-.30, -.24, .95, -.2, -.9, 0, -.4, 0, .9)), (1.75, (-.36, -.12, .75, -.1, -.4, -.9, -.95, 0, .1), 'in'), (1.98, (-.31, -.13, .50, .02, -.05, -1, -1, 0, 0), 'in'), (2.12, (-.31, -.17, .51, .02, -.25, -1, -1, 0, 0)), (2.3, (-.31, -.13, .50, .02, -.05, -1, -1, 0, 0))], fl=[(0, REST_F), (1.8, (.25, .35, .1))], fr=[(0, REST_F), (1.8, (.3, .2, .1))], cup=[(0, ASIDE)])
        # La cabeza baja hasta que la mejilla toca el paño

        def rest_head(p, turn):
            ch = {k: ([(0, v[-1][1])] if isinstance(v, list) else v) for k, v in drop.items()}
            ch['head'] = [(0, (p, turn, 0))]
            z = 9
            pose = {}
            for n in ('hips', 'spine', 'chest', 'neck', 'head'):
                rot = track(ch.get(n, [(0, (0, 0, 0))]), 0) if n != 'hips' else (0, 0, 0)
                mv = track(ch['hips'], 0) if n == 'hips' else (0, 0, 0)
                r = Euler((math.radians(rot[0]), 0, math.radians(rot[1])), 'XYZ').to_matrix() @ Euler((0, math.radians(rot[2]), 0)).to_matrix()
                h = d.rest[n].to_translation()
                m = Matrix.Translation(h + V(mv)) @ r.to_4x4() @ Matrix.Translation(-h)
                pose[n] = pose[d.parent[n]] @ m if d.parent[n] else m
            for c, r in d.cfg['skull']:
                m = pose['head']
                o = m @ (d.head + V(c))
                up = m.to_3x3().transposed() @ V((0, 0, 1))
                z = min(z, o.z - math.sqrt(sum((up[i] * r[i]) ** 2 for i in range(3))))
            return z
        turn = 52
        ang = next((p for p in range(-40, 80, 2) if rest_head(p, turn) < TABLE + .004), 40)
        drop['head'] = [*nod, (1.9, (ang - 2, turn, 0), 'in'), (2.02, (ang - 10, turn - 6, 0)), (2.2, (ang - 2, turn, 0))]
        drop['vaso'] = [(0, g0()), (1.8, g0()), (2.05, tipped, 'in')]
        if fat or who == 2:
            drop['vaso'] = [(0, g0()), (1.72, g0()), (1.95, (GLASS.x + .07, GLASS.y - .06, tipped[2], 0, 90, -20), 'in')]
    else:
        # De espaldas: queda en el piso con las piernas sobre el banco
        drop = dict(hrot=[(0, (0, 0, 0)), (1.35, (0, 0, 0)), (1.65, (-28, 0, 0), 'in'), (1.98, (-86, 0, 0), 'in'), (2.1, (-80, 0, 0)), (2.22, (-86, 0, 0))],
                    hips=[(0, (0, 0, 0)), (1.35, (0, 0, 0)), (1.65, (0, .16, .03)), (1.98, (0, .37, -.435), 'in'), (2.1, (0, .37, -.41)), (2.22, (0, .37, -.435))],
                    feet=[(0, (0, 0, 0)), (1.45, (0, 0, 0)), (1.75, (0, .10, .42)), (2.0, (0, .30, .475), 'in'), (2.12, (0, .30, .50)), (2.24, (0, .30, .475))],
                    spine=[*sway, (1.7, (18, 0, 0)), (2.0, (0, 0, 3), 'in')], chest=[(0, (4, 0, 0)), (1.6, (10, 0, 0)), (2.0, (-2, 0, 0))], neck=[(0, (-2, 0, 0)), (2.0, (4, 0, 0))],
                    head=[*nod, (1.7, (25, 0, 0)), (2.02, (-4, 26, 0), 'in'), (2.15, (6, 26, 0)), (2.3, (-2, 30, 0))],
                    hl=[(0, RL), (1.4, (.30, -.25, 1.05, .3, -.8, .5, .3, .5, .8)), (1.75, (.34, -.12, .85, .3, -.8, .5, .3, .5, .8)), (2.05, (.46, .62, .035, .75, .62, 0, 0, 0, -1), 'in')],
                    hr=[(0, RR), (1.4, (-.30, -.25, 1.0, -.3, -.8, .5, -.3, .5, .8)), (1.75, (-.34, -.12, .85, -.3, -.8, .5, -.3, .5, .8)), (2.05, (-.36, .98, .035, -.35, .93, 0, 0, 0, -1), 'in')],
                    cup=[(0, ASIDE)], fl=[(0, REST_F), (1.4, OPEN), (2.1, (.35, .4, .1))], fr=[(0, REST_F), (1.4, OPEN), (2.1, (.3, .45, .1))])
    make_action(d, ob, 'out', 2.6, drop)
    asleep = {k: ([(0, v[-1][1])] if isinstance(v, list) else v) for k, v in drop.items()}

    def snore(t, ch):
        o = dict(ch)
        b = .5 - .5 * math.cos(TAU * t / 4)
        o['chest'] = add(ch, 'chest', lambda t: (-2.6 * b, 0, 0))(t)
        o['head'] = add(ch, 'head', lambda t: (2.6 * b if who in (2, 4) else 1.5 * b, 0, 0))(t)
        return o
    make_action(d, ob, 'sleep', 4, asleep, snore)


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
    for o in [*lows, d.mouth_ob]:
        o.hide_render = True
    bake_ao_vertex(highs, clean=d.seams)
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
    d.mouth_ob.name = f'{name}_boca'
    meshes = [body, head, d.mouth_ob]
    for m in meshes:
        m.hide_render = False
        if m is d.mouth_ob:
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
    meshes = [bpy.data.objects[f'{name}_{x}'] for x in ('cuerpo', 'cabeza', 'boca')]
    # El .blend puede ser de antes de mover estas constantes: los huesos de objetos van a su sitio de hoy
    bpy.context.view_layer.objects.active = ob
    bpy.ops.object.mode_set(mode='EDIT')
    for n, c in (('cup', CUP), ('vaso', GLASS), ('botella', BOTTLE)):
        b = ob.data.edit_bones[n]
        b.translate(c - b.head)
    bpy.ops.object.mode_set(mode='OBJECT')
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
    show_pose(d, ob, 'idle' if who != 3 else 'think', 0)
    keys = meshes[2].data.shape_keys.key_blocks
    keys['sonrisa'].value = .55
    sc = bpy.context.scene
    z = d.head.z
    preview(f'{work}/avatar-{who}.png', (-.28, -1.5, z + .2), (0, -.09, z + .13), (256, 256), 95, 48, .6)
    keys['sonrisa'].value = 0
    # Lámina de poses, para revisar sin abrir Blender
    import bmesh as _b
    from lib import box, ell, from_bm, hexc, lathe, paint
    m_col = attr_material('m_col', 'Col', emit=False)

    def prop(n, fn, color, bone=None):
        bm = _b.new()
        fn(bm)
        o = from_bm(n, bm)
        paint(o, hexc(color))
        set_mat(o, m_col)
        if bone:
            con = o.constraints.new('COPY_TRANSFORMS')
            con.target, con.subtarget = ob, bone
            o.data.transform(Matrix.Rotation(math.radians(-90), 4, 'X'))
        return o
    prop('pano', lambda bm: lathe(bm, [(0, TABLE), (.778, TABLE), (.786, .750), (.895, .750), (.916, .735), (.90, .685), (0, .685)], (0, -SEAT, 0), 64), '#205e2a')
    prop('banco', lambda bm: lathe(bm, [(0, .5), (.18, .5), (.18, .46), (0, .46)]), '#5a321c')
    prop('piso', lambda bm: box(bm, (0, 0, -.01), (6, 6, .02)), '#4a3a34')
    prop('cubilete', lambda bm: lathe(bm, [(.062, 0), (.049, CUP_H), (0, CUP_H)]), '#7b4526', 'cup')
    prop('vaso', lambda bm: lathe(bm, [(0, 0), (GLASS_R0, 0), (GLASS_R1, GLASS_H), (GLASS_R1 * .9, GLASS_H)]), '#d9a13a', 'vaso')
    prop('botella', lambda bm: lathe(bm, [(0, 0), (BOTTLE_R, .004), (BOTTLE_R, .17), (.014, .225), (.0135, BOTTLE_H), (0, BOTTLE_H)]), '#6a3512', 'botella')
    z = d.head.z
    near = ((-.55, -1.55, z + .28), (0, -.22, z - .16), 42)
    wide = ((-1.9, -.9, z + .75), (0, .15, .55), 42)
    top = ((.34, -.12, z + .42), (0, -.46, TABLE + .04), 42)
    shots = [('idle', 1, near), ('think', 1, near), ('shake', .1, near), ('peekLoop', 1, near), ('call', .65, near), ('doubt', .8, near), ('lift', .22, near), ('lift', .45, near), ('lift', .8, near), ('caught', 1.4, near),
             ('gloat', 1.2, near), ('believe', .5, near), ('win', .2, near), ('drink', .55, near), ('drink', 1.6, near), ('pour', .6, near), ('pour', 1.8, near), ('out', .85, wide), ('out', 1.8, wide), ('sleep', 1, wide),
             ('idle', 1, top), ('shake', .1, top), ('peekLoop', 1, top), ('lift', .22, top)]
    import numpy as np
    tiles = []
    for i, (n, t, (eye, to, lens)) in enumerate(shots):
        show_pose(d, ob, n, t)
        path = f'{work}/p{who}_{i:02d}.png'
        preview(path, eye, to, (400, 400), lens, 10)
        img = bpy.data.images.load(path)
        px = np.empty(400 * 400 * 4, np.float32)
        img.pixels.foreach_get(px)
        tiles.append(px.reshape(400, 400, 4))
        bpy.data.images.remove(img)
        os.remove(path)
    rows = [np.concatenate(tiles[r * 6:r * 6 + 6], 1) for r in range(4)][::-1]
    sheet = np.concatenate(rows, 0)
    img = bpy.data.images.new('lamina', sheet.shape[1], sheet.shape[0])
    img.pixels.foreach_set(sheet.ravel())
    img.filepath_raw, img.file_format = f'{work}/poses{who}.png', 'PNG'
    img.save()
    print('POSES LISTAS')
