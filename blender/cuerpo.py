"""Piezas de un muñeco: cabeza, ojos, boca, manos, torso, ropa y piernas.

El muñeco está sentado mirando a -Y, con +X a su izquierda. El origen es el piso, justo
debajo de su asiento. La mesa queda a 0,74 m de alto.
"""
import math

import bmesh
import bpy
from mathutils import Matrix, Vector
from mathutils.bvhtree import BVHTree

from lib import (V, apply_mods, blob_at, box, copy_ob, decimated, displace, ell, fbm, from_bm, fuse, hexc, lathe, link,
                 mix, paint, recalc, ring, smooth, spline, subdiv, tube)

PALM = 0.082
# Dedos: x lateral (hacia el pulgar es +), largo, grosor
FINGERS = [('f0', 0.0330, 0.080, 0.0102), ('f1', 0.0112, 0.090, 0.0106), ('f2', -0.0108, 0.084, 0.0101), ('f3', -0.0315, 0.067, 0.0091)]
JOINTS = (0, .42, .72, 1)  # nudillo, dos dobleces y punta, a lo largo del dedo


class Doll:
    def __init__(self, cfg):
        self.cfg = cfg
        self.parts = []  # (high, low, pesos, grupo, escala de uv)
        self.neck = V((0, 0.02 + cfg.get('lean', 0), cfg['neck_z']))
        self.head = self.neck + V((0, -0.02, cfg.get('neck_len', 0.06)))
        sw = cfg['shoulder_w']
        self.arm = {}
        for s, k in ((1, 'L'), (-1, 'R')):
            sh = V((s * sw, 0.015, cfg['shoulder_z']))
            d = V((s * 0.62, -0.25, -0.74)).normalized()
            el = sh + d * cfg['upper']
            wr = el + d * cfg['fore']
            back = V((s * 0.76, 0, 0.63))
            back = (back - d * back.dot(d)).normalized()
            m = Matrix((d.cross(back), d, back)).transposed().to_4x4()
            m.translation = wr
            self.arm[k] = dict(s=s, shoulder=sh, elbow=el, wrist=wr, dir=d, hand=m)

    def add(self, high, weights, tris, group='body', uv=1.0, low=None):
        """low: malla liviana ya ordenada en anillos (brazos y piernas), que dobla mejor que una reducida."""
        low = low or decimated(high, tris)
        self.parts.append((high, low, weights, group, uv))
        return high

    # Coordenadas de cabeza a mundo
    def h(self, *p):
        return self.head + V(p)

    # ---------- Pesos ----------

    def w_head(self, co):
        t = smooth(self.head.z - 0.035, self.head.z + 0.03, co.z)
        return {'head': t, 'neck': 1 - t} if t < 1 else {'head': 1}

    def w_torso(self, co):
        c = self.cfg
        t1 = smooth(0.6, 0.74, co.z)
        t2 = smooth(0.78, 0.92, co.z)
        w = {'hips': 1 - t1, 'spine': t1 * (1 - t2), 'chest': t1 * t2}
        # El hombro acompaña un poco al brazo
        for k, a in self.arm.items():
            d = (co - a['shoulder']).length
            along = (co - a['shoulder']).dot(a['dir'])
            t = 0.65 * smooth(0.0, 0.09, along) * smooth(0.16, 0.05, d) if co.x * a['s'] > 0 else 0
            if t > 0:
                w = {b: v * (1 - t) for b, v in w.items()}
                w[f'upper.{k}'] = t
        return w

    def w_arm(self, k, cloth=True):
        a = self.arm[k]
        up, fo = self.cfg['upper'], self.cfg['fore']

        def fn(co):
            t = (co - a['shoulder']).dot(a['dir'])
            e = smooth(up - 0.05, up + 0.05, t)
            w = smooth(up + fo - 0.02, up + fo + 0.015, t)
            root = 0.35 * smooth(0.05, -0.03, t)
            # El giro de la muñeca se reparte por todo el antebrazo, como en un brazo de verdad
            r = min(max((t - up) / fo * 1.25 - .15, 0), 1)
            return {'chest': root, f'upper.{k}': (1 - e) * (1 - root), f'fore.{k}': e * (1 - w) * (1 - r), f'roll.{k}': e * (1 - w) * r, f'hand.{k}': e * w}
        return fn

    # ---------- Cabeza ----------

    def build_head(self, blobs, skin, neck_r=0.036, tris=4600, detail=None):
        self.cfg['skull'] = [(tuple(c), tuple(r)) for c, r, *_ in blobs[:2]]
        bm = bmesh.new()
        for c, r, *rot in blobs:
            ell(bm, self.h(*c), r, rot[0] if rot else (0, 0, 0), 32, 20)
        tube(bm, [self.h(0, 0.015, 0.09), self.h(0, 0.02, 0), self.neck + V((0, 0.01, -0.06))], [neck_r, neck_r, neck_r * 1.25], 20, 10)
        ob = fuse(from_bm('cabeza', bm), 0.0045, 9)
        if detail:
            displace(ob, detail)
        self.bvh = BVHTree.FromPolygons([v.co.copy() for v in ob.data.vertices], [tuple(p.vertices) for p in ob.data.polygons])
        paint(ob, skin, lambda co, n: 0.62 + 0.1 * fbm(co, 40))
        self.add(ob, self.w_head, tris, 'head', 1.5)
        self.head_mesh = ob
        return ob

    def face(self, x, z, off=0.0):
        """Punto de la cara (coordenadas de cabeza x, z) proyectado sobre la superficie."""
        p = self.h(x, 0, z)
        hit = self.bvh.ray_cast(V((p.x, -1, p.z)), V((0, 1, 0)))[0]
        if hit is None:
            hit = V((p.x, self.head.y - 0.05, p.z))
        return hit - V((0, off, 0))

    def eyes(self, x, y, z, r, iris, lid_open, lid_color, white='#f3ead6', size=1.0, squint=-42):
        self.eye = {}
        self.lid_open = lid_open
        col_i, col_w = hexc(iris), hexc(white)
        black = hexc('#0d0908')
        for s, k in ((1, 'L'), (-1, 'R')):
            c = self.h(s * x, y, z)
            self.eye[k] = c
            bm = bmesh.new()
            ell(bm, c, r, (90, 0, 0), 64, 64)
            ob = from_bm(f'ojo{k}', bm)
            dirv = V((s * 0.0, -1, 0))

            def eye_col(co, n, c=c, dirv=dirv):
                d = (co - c).normalized()
                a = math.degrees(math.acos(max(-1, min(1, d.dot(dirv))))) / size
                hl = (d - V((-0.32, -0.9, 0.32)).normalized()).length
                if hl < 0.12:
                    return V((1, 1, 1))
                if a < 15:
                    return black
                if a < 29:
                    return mix(col_i * 1.5, col_i * 0.6, (a - 15) / 14)
                if a < 32:
                    return black
                return mix(col_w, hexc('#c98f78'), smooth(55, 95, a))
            paint(ob, eye_col, 0.12)
            self.add(ob, lambda co, k=k: {f'eye.{k}': 1}, 900, 'head', 2.2)
            # Párpados: dos casquetes apenas más grandes que el ojo
            for upper in (True, False):
                bm = bmesh.new()
                prof = [(math.sin(t) * r * 1.09, math.cos(t) * r * 1.09) for t in (math.radians(a) for a in range(0, 91, 6))]
                prof += [(r * 1.0, -r * 0.01), (r * 0.9, r * 0.02)]
                lathe(bm, prof, seg=40)
                ang = lid_open if upper else 180 + squint
                m = Matrix.Translation(c) @ Matrix.Rotation(math.radians(-ang), 4, 'X')
                bmesh.ops.transform(bm, matrix=m, verts=bm.verts)
                lid = recalc(from_bm(f'parpado{k}{upper}', bm))
                edge = m.to_3x3() @ V((0, 0, 1))
                paint(lid, lambda co, n, c=c, e=edge, up=upper: mix(lid_color * (0.45 if up else 0.9), lid_color, smooth(0.0, 0.22, (co - c).dot(e) / r)), 0.65)
                self.add(lid, (lambda co, k=k: {f'lid.{k}': 1}) if upper else (lambda co: {'head': 1}), 480, 'head')

    def brows(self, pts, radii, color, lift=0.006):
        self.brow = {}
        for s, k in ((1, 'L'), (-1, 'R')):
            bm = bmesh.new()
            p = [self.face(s * x, z, lift) for x, z in pts]
            tube(bm, p, radii, 12, 24, flat=0.75)
            ob = recalc(from_bm(f'ceja{k}', bm))
            displace(ob, lambda co, n: 0.0016 * math.sin(co.x * 900 + co.z * 500))
            paint(ob, color, 0.85)
            self.brow[k] = p[len(p) // 2]
            self.add(ob, lambda co, k=k: {f'brow.{k}': 1}, 420, 'head')

    def hair_shell(self, region, color, thick=0.014, groove=None, tris=1200, name='pelo', rough=0.7):
        """Capa de pelo (o gorra) que nace de la misma cabeza: region(co) > 0 es pelo."""
        ob = copy_ob(self.head_mesh, name)
        bm = bmesh.new()
        bm.from_mesh(ob.data)
        gone = [v for v in bm.verts if region(v.co - self.head) < -0.004]
        bmesh.ops.delete(bm, geom=gone, context='VERTS')
        bm.to_mesh(ob.data)
        bm.free()
        ob.data.update()

        def grow(co, n):
            t = smooth(-0.004, 0.022, region(co - self.head))
            g = groove(co - self.head) if groove else 0
            return -0.006 + (thick + 0.006 + g) * t
        displace(ob, grow)
        s = ob.modifiers.new('s', 'SMOOTH')
        s.factor, s.iterations = 0.4, 2
        apply_mods(ob)
        paint(ob, color, rough)
        return self.add(ob, lambda co: {'head': 1}, tris, 'head')

    def clumps(self, specs, color, tris=3000, seg=10, name='mechones', flat=0.55):
        """Mechones: [(raíz en coords de cabeza, dirección, largo, grosor, caída)]."""
        bm = bmesh.new()
        for root, d, ln, r, drop in specs:
            p0 = self.h(*root)
            d = V(d).normalized()
            pts = [p0 - d * 0.02]
            for i in range(1, 6):
                t = i / 5
                pts.append(p0 + d * ln * t + V((0, 0, -drop * t * t)))
            tube(bm, pts, [r * 0.9, r * 1.1, r * 0.95, r * 0.72, r * 0.4, 0.001], seg, 12, flat=flat)
        ob = recalc(from_bm(name, bm))
        paint(ob, color, 0.6)
        return self.add(ob, lambda co: {'head': 1}, tris, 'head')

    # ---------- Boca de recambio, como en el stop motion ----------

    def mouth(self, z, shapes, lip, lip_r=0.005, teeth='#efe3c4'):
        """shapes: {nombre: dict(w, c, tilt, up, op, tf, dz)}; la primera es la base."""
        N, ROWS, TS = 21, 5, 6
        lip_c, dark, red, tooth = lip, hexc('#1c0508'), hexc('#7a2024'), hexc(teeth)

        def curves(s):
            top, bot = [], []
            for i in range(N):
                u = -1 + 2 * i / (N - 1)
                base = s.get('c', 0) * abs(u) ** 1.7 + s.get('tilt', 0) * u
                arch = max(1 - u * u, 0)
                x = s.get('dx', 0) + u * s['w']
                zc = z + s.get('dz', 0) + base
                top.append((x, zc + s.get('up', 0) * arch))
                bot.append((x, zc - s.get('op', 0.001) * arch ** 0.6))
            return top, bot

        def verts(s):
            top, bot = curves(s)
            out = []
            for r in range(ROWS):
                f = r / (ROWS - 1)
                out += [self.face(a[0], a[1] * (1 - f) + b[1] * f, 0.0015) for a, b in zip(top, bot)]
            tf = s.get('tf', 0.4)
            for f in (0, tf):
                out += [self.face(a[0], a[1] * (1 - f) + b[1] * f, 0.0035) for a, b in zip(top, bot)]
            loop = [self.face(*p, 0.002) for p in top] + [self.face(*p, 0.002) for p in bot[-2:0:-1]]
            for i, (p, (_, a, b)) in enumerate(zip(loop, frames_closed(loop))):
                rr = lip_r * (0.55 + 0.45 * (1 - abs(p.x - self.head.x) / max(s['w'], 0.01)) ** 0.5 if abs(p.x) < s['w'] else 0.55)
                out += [p + (a * math.cos(t) + b * math.sin(t)) * rr for t in (2 * math.pi * k / TS for k in range(TS))]
            return out, len(loop)

        names = list(shapes)
        co, nl = verts(shapes[names[0]])
        faces, cols = [], []
        for r in range(ROWS - 1):
            for i in range(N - 1):
                a = r * N + i
                faces.append((a, a + N, a + N + 1, a + 1))
        t0 = ROWS * N
        for i in range(N - 1):
            faces.append((t0 + i, t0 + i + N, t0 + i + N + 1, t0 + i + 1))
        l0 = t0 + 2 * N
        for i in range(nl):
            j = (i + 1) % nl
            for k in range(TS):
                q = (k + 1) % TS
                faces.append((l0 + i * TS + k, l0 + i * TS + q, l0 + j * TS + q, l0 + j * TS + k))
        me = bpy.data.meshes.new('boca')
        me.from_pydata(co, [], faces)
        ob = link('boca', me)
        for i in range(len(co)):
            if i < t0:
                cols.append(mix(dark, red, max(0, (i // N) / (ROWS - 1) - 0.35)))
            elif i < l0:
                cols.append(tooth * (0.82 if ((i - t0) % N) % 3 == 0 else 1))
            else:
                cols.append(lip_c)
        ca = me.color_attributes.new('Col', 'FLOAT_COLOR', 'POINT')
        for i, c in enumerate(cols):
            ca.data[i].color = (*c, 1)
        me.shade_smooth()
        ob.shape_key_add(name='Basis')
        for n in names[1:]:
            k = ob.shape_key_add(name=n)
            k.value = 0
            for i, p in enumerate(verts(shapes[n])[0]):
                k.data[i].co = p
        # Las caras de atrás del labio no se ven: basta con orientar bien el fondo
        self.mouth_ob = ob
        self.cfg['mouth'] = tuple(self.face(0, z))
        return ob

    # ---------- Manos ----------

    def hands(self, skin, scale=1.0, nails='#d99a78', extra=None):
        self.hand_scale = scale
        for k, a in self.arm.items():
            s = a['s']
            bm = bmesh.new()
            ell(bm, (0, 0.046, 0), (0.0395, 0.05, 0.0165))
            ell(bm, (0, 0.068, 0.001), (0.0405, 0.020, 0.0125))
            ell(bm, (0, 0.012, 0), (0.026, 0.035, 0.0185))
            rw = self.cfg.get('wrist_r', .0225) / scale
            tube(bm, [(0, -.055, 0), (0, -.02, 0), (0, .012, 0), (0, .035, 0)], [rw * .86, rw * 1.03, rw * 1.02, rw * .8], 24, 12)
            ell(bm, (s * 0.024, 0.03, -0.006), (0.018, 0.032, 0.015), (0, 0, -s * 20))
            for i, (_, x, ln, r) in enumerate(FINGERS):
                p = finger(s, i)
                tube(bm, p, [r * 1.1, r * .98, r * .92, r * 1.02, r * .92, r * .96, r * .84, r * .72], 16, 18)
                ell(bm, p[-1], r * .73, seg=14, rings=10)
            tb = thumb_pts(s)
            tube(bm, tb, [.0148, .0126, .0116, .0126, .0095], 16, 16)
            ell(bm, tb[-1], .0096, seg=14, rings=10)
            ob = fuse(from_bm(f'mano{k}', bm), 0.0021, 3)

            def detail(co, n, s=s):
                # Nudillos, tendones y pliegues de los dobleces
                d = 0
                for i, (_, x, ln, r) in enumerate(FINGERS):
                    d += .0018 * blob_at(co, (s * x, PALM - .004, .014), .008)
                    if co.z > 0 and abs(co.x - s * x) < .008 and .03 < co.y < PALM:
                        d += .0007
                    for t in JOINTS[1:3]:
                        j = finger_at(s, i, t)
                        if co.z > j.z:
                            d -= .0006 * max(0, math.cos((co.y - j.y) * 1900)) * blob_at(co, j, .010)
                return d
            displace(ob, detail)
            nail = hexc(nails)

            def col(co, n, s=s, m=a['hand']):
                c = skin(m @ (co * scale), n) if callable(skin) else skin.copy()
                for i, (_, x, ln, r) in enumerate(FINGERS):
                    red = c * V((1.0, .72, .62))
                    c = mix(c, red, .5 * blob_at(co, (s * x, PALM, .012), .011))
                    for t in JOINTS[1:3]:
                        c = mix(c, red, .42 * blob_at(co, finger_at(s, i, t) + V((0, 0, r)), .007))
                    tip = finger_at(s, i, 1)
                    c = mix(c, red, .35 * blob_at(co, tip, .010))
                    # La uña, con su borde claro
                    q = co - (finger_at(s, i, .93) + V((0, 0, r * .75)))
                    e = (q.x / (r * .60)) ** 2 + (q.y / .0078) ** 2
                    if e < 1 and q.z > -.005:
                        c = nail * (1.12 if q.y > .0045 else 1)
                    elif e < 1.5 and q.z > -.004:
                        c = c * .72
                return c
            paint(ob, col, 0.55)
            ob.data.transform(a['hand'] @ Matrix.Scale(scale, 4))
            ob.data.update()
            inv = (a['hand'] @ Matrix.Scale(scale, 4)).inverted()

            def wfn(co, k=k, s=s, inv=inv):
                p = inv @ co
                tb = thumb_pts(s)
                best = min((chain_dist(p, [finger_at(s, i, t) for t in JOINTS], JOINTS), i) for i in range(4))
                (fd, ft), i = best
                td, tt = chain_dist(p, tb[1:], (0, .5, 1))
                if td < fd and p.x * s > .024 and tt > 0:
                    t, u = smooth(0, .3, tt), smooth(.42, .6, tt)
                    return {f'hand.{k}': 1 - t, f'thumb1.{k}': t * (1 - u), f'thumb2.{k}': t * u}
                if p.y < .02:  # la muñeca acompaña al antebrazo
                    w = smooth(-.022, .016, p.y * scale)
                    return {f'hand.{k}': w, f'roll.{k}': 1 - w}
                t1 = smooth(PALM - .016, PALM + .008, p.y)
                t2 = smooth(JOINTS[1] - .08, JOINTS[1] + .07, ft)
                t3 = smooth(JOINTS[2] - .07, JOINTS[2] + .06, ft)
                n = f'f{i}'
                return {f'hand.{k}': 1 - t1, f'{n}1.{k}': t1 * (1 - t2), f'{n}2.{k}': t1 * t2 * (1 - t3), f'{n}3.{k}': t1 * t2 * t3}
            self.add(ob, wfn, 3000, 'body', 1.35)

    def arms(self, r_up, r_fo, color, start=0.0, end=1.0, rough=.8, tris=650, name='brazo', fn=None, seg=40, uv=1.0, cap=True):
        """Tubo a lo largo del brazo. start y end van de 0 (hombro) a 1 (muñeca)."""
        total = self.cfg['upper'] + self.cfg['fore']
        def around(a, co):
            q = co - a['shoulder']
            m = a['hand'].to_3x3()
            return math.degrees(math.atan2(q.dot(m @ V((a['s'], 0, 0))), q.dot(m @ V((0, 0, 1)))))
        for k, a in self.arm.items():
            pts = [a['shoulder'] + a['dir'] * total * (start + (end - start) * i / 6) for i in range(7)]
            radii = spline([float(x) for x in [*r_up, *r_fo]], 7)
            if start <= 0:  # el hombro entra redondeado en el torso
                radii[0] *= .62

            def build(sg, rows, tag=''):
                bm = bmesh.new()
                tube(bm, pts, radii, sg, rows, caps=cap)
                ob = recalc(from_bm(f'{name}{k}{tag}', bm))
                if fn:
                    displace(ob, lambda co, n, a=a: fn((co - a['shoulder']).dot(a['dir']) / total, co, n))
                return ob
            ob = build(seg, 90)
            paint(ob, (lambda co, n, a=a: color((co - a['shoulder']).dot(a['dir']) / total, co, n, around(a, co))) if callable(color) else color, rough)
            self.add(ob, self.w_arm(k), tris, 'body', uv, low=build(18, max(10, round(44 * (end - start))), '_low'))

    # ---------- Torso y piernas ----------

    def torso(self, blobs, color, disp=None, rough=.85, tris=3600, voxel=.0055, uv=1.0):
        self.cfg['body'] = [(tuple(c), tuple(r)) for c, r, *_ in blobs[:2]]
        bm = bmesh.new()
        for c, r, *rot in blobs:
            ell(bm, c, r, rot[0] if rot else (0, 0, 0), 32, 20)
        # Relleno entre pecho, barriga y cadera: sin él la cintura queda estrangulada
        for (c0, r0, *_), (c1, r1, *_) in zip(blobs[:2], blobs[1:3]):
            for f in (.3, .5, .7):
                ell(bm, V(c0).lerp(V(c1), f), V(r0).lerp(V(r1), f) * .985, (0, 0, 0), 32, 20)
        for a in self.arm.values():
            ell(bm, a['shoulder'] + V((-a['s'] * .012, 0, -.004)), self.cfg['shoulder_r'] * 1.08, seg=24)
            tube(bm, [a['shoulder'] + V((-a['s'] * .05, 0, 0)), a['shoulder'] + a['dir'] * .04], self.cfg['shoulder_r'] * .95, 20, 6)
            tube(bm, [self.neck + V((0, .012, -.035)), a['shoulder'] + V((0, 0, -.012))], [self.cfg['shoulder_r'] * .85, self.cfg['shoulder_r'] * .95], 20, 8)
        ob = fuse(from_bm('torso', bm), voxel, 34)
        self.tbvh = BVHTree.FromPolygons([v.co.copy() for v in ob.data.vertices], [tuple(p.vertices) for p in ob.data.polygons])
        # Más densidad para que los pliegues y el tejido se horneen nítidos
        subdiv(ob, 1)
        if disp:
            displace(ob, disp)
        paint(ob, color, rough)
        return self.add(ob, self.w_torso, tris, 'body', uv)

    def chest(self, x, z, off=0.0):
        hit = self.tbvh.ray_cast(V((x, -1, z)), V((0, 1, 0)))[0] or V((x, -.1, z))
        return hit - V((0, off, 0))

    def cloth(self, name, build, color, rough=.85, tris=400, disp=None, weights=None, sub=0, group='body', uv=1.0):
        """Accesorio suelto: build(bm) lo dibuja."""
        bm = bmesh.new()
        build(bm)
        ob = recalc(from_bm(name, bm))
        if sub:
            subdiv(ob, sub)
        if disp:
            displace(ob, disp)
        paint(ob, color, rough)
        return self.add(ob, weights or (self.w_torso if group == 'body' else (lambda co: {'head': 1})), tris, group, uv)

    def legs(self, color, shoe, r=.075, hip_w=.085, knee=-.36):
        z = self.cfg['hip_z']
        for s, k in ((1, 'L'), (-1, 'R')):
            x = s * (hip_w + .03)
            hip, kn, foot = V((s * hip_w * .7, .02, z)), V((x, knee, z - .03)), V((x, knee, .09))
            self.leg = getattr(self, 'leg', {})
            self.leg[k] = (hip, kn, foot)
            bend = ((kn - hip).normalized() + (foot - kn).normalized()).normalized()

            def wleg(co, k=k, kn=kn, bend=bend):
                sh = smooth(-.055, .055, (co - kn).dot(bend))
                th = smooth(.02, -.10, co.y)
                return {f'shin.{k}': sh, 'hips': (1 - sh) * (1 - th), f'thigh.{k}': (1 - sh) * th}

            def build(seg, rows, tag=''):
                bm = bmesh.new()
                tube(bm, [hip, (s * hip_w, -.15, z + .02), (x, knee, z - .01), (x, knee - .01, z * .55), foot], [r * 1.15, r * 1.05, r * .85, r * .68, r * .72], seg, rows)
                return displace(recalc(from_bm(f'pierna{k}{tag}', bm)), lambda co, n: .004 * fbm(co, 18))
            ob = build(20, 40)
            paint(ob, color, .9)
            self.add(ob, wleg, 0, 'body', .5, low=build(12, 24, '_low'))
            bm = bmesh.new()
            ell(bm, (x, knee - .06, .035), (.045, .105, .038))
            ell(bm, (x, knee, .06), (.042, .05, .055))
            box(bm, (x, knee - .055, .008), (.082, .19, .016), bevel=.007)
            ob = fuse(from_bm(f'zapato{k}', bm), .005, 3)
            paint(ob, lambda co, n: shoe * (.35 if co.z < .014 else 1), .4)
            self.add(ob, lambda co, k=k: {f'shin.{k}': 1}, 420, 'body', .5)


def frames_closed(loop):
    n = len(loop)
    out = []
    for i in range(n):
        tan = (loop[(i + 1) % n] - loop[i - 1])
        tan = tan.normalized() if tan.length > 1e-7 else V((1, 0, 0))
        a = V((0, -1, 0))
        a = (a - tan * a.dot(tan)).normalized()
        out.append((tan, a, tan.cross(a)))
    return out


def finger_at(s, i, t):
    """Punto t (0 nudillo, 1 punta) del dedo i en reposo: apenas doblado hacia la palma (-Z)."""
    _, x, ln, _r = FINGERS[i]
    d = V((s * x * 4.2, 1, 0)).normalized()
    return V((s * x, PALM - .006, .001)) + d * ln * t + V((0, 0, -.016 * t * t))


def finger(s, i, n=8):
    return [finger_at(s, i, k / (n - 1)) for k in range(n)]


def thumb_pts(s):
    return [V((s * .018, .012, -.004)), V((s * .038, .036, -.01)), V((s * .052, .062, -.014)), V((s * .058, .086, -.016))]


def seg_dist(p, a, b):
    ab = b - a
    t = min(max((p - a).dot(ab) / ab.length_squared, 0), 1)
    return (p - (a + ab * t)).length, t


def chain_dist(p, pts, ts):
    """Distancia a una cadena de tramos y en qué punto de ella cae (según ts)."""
    out = (9, 0)
    for a, b, ta, tb in zip(pts, pts[1:], ts, ts[1:]):
        d, t = seg_dist(p, a, b)
        out = min(out, (d, ta + (tb - ta) * t))
    return out
