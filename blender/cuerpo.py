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
FINGERS = [('idx', 0.027, 0.082, 0.0108), ('fin', 0.009, 0.09, 0.0112), ('fin', -0.0095, 0.084, 0.0106), ('fin', -0.027, 0.068, 0.0096)]
KNUCKLE = 0.48  # dónde se dobla el dedo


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

    def add(self, high, weights, tris, group='body', uv=1.0):
        low = decimated(high, tris)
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
            e = smooth(up - 0.045, up + 0.045, t)
            w = smooth(up + fo - 0.02, up + fo + 0.015, t)
            root = 0.35 * smooth(0.05, -0.03, t)
            return {'chest': root, f'upper.{k}': (1 - e) * (1 - root), f'fore.{k}': e * (1 - w), f'hand.{k}': e * w}
        return fn

    # ---------- Cabeza ----------

    def build_head(self, blobs, skin, neck_r=0.036, tris=3000, detail=None):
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
            self.add(ob, lambda co, k=k: {f'eye.{k}': 1}, 520, 'head', 2.2)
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
                self.add(lid, (lambda co, k=k: {f'lid.{k}': 1}) if upper else (lambda co: {'head': 1}), 260, 'head')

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
            self.add(ob, lambda co, k=k: {f'brow.{k}': 1}, 200, 'head')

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
        return ob

    def button_eyes(self, r, color='#15110f', thread='#8c1c1c'):
        """Ojos de botón: solo se ven cuando el jugador queda fuera."""
        bm = bmesh.new()
        layer = []
        for s, k in ((1, 'L'), (-1, 'R')):
            c = self.eye[k] + V((0, -r * 0.93, 0))
            a = len(bm.verts)
            lathe(bm, [(0, .0), (r * .62, .0), (r * .7, .004), (r * .92, .005), (r * 1.0, .001), (r * .98, -.004), (0, -.004)], seg=28)
            bm.verts.ensure_lookup_table()
            new = bm.verts[a:]
            bmesh.ops.transform(bm, verts=new, matrix=Matrix.Translation(c) @ Matrix.Rotation(math.radians(90), 4, 'X'))
            layer += [0] * len(new)
            for x in (-.28, .28):
                for z in (-.28, .28):
                    vs = ell(bm, c + V((x * r, -.001, z * r)), (r * .11, .002, r * .11), seg=10, rings=6)
                    layer += [2] * len(vs)
            for sgn in (1, -1):
                vs = tube(bm, [c + V((-.28 * r, -.003, -.28 * r * sgn)), c + V((0, -.007, 0)), c + V((.28 * r, -.003, .28 * r * sgn))], r * .07, 6, 6)
                layer += [1] * len(vs)
        ob = from_bm('botones', bm)
        pal = [hexc(color), hexc(thread), hexc('#000000')]
        ca = ob.data.color_attributes.new('Col', 'FLOAT_COLOR', 'POINT')
        for i, l in enumerate(layer):
            ca.data[i].color = (*pal[l], 1)
        self.buttons_ob = recalc(ob)

    # ---------- Manos ----------

    def hands(self, skin, scale=1.0, nails='#d99a78', extra=None):
        self.hand_scale = scale
        for k, a in self.arm.items():
            s = a['s']
            bm = bmesh.new()
            ell(bm, (0, 0.046, 0), (0.036, 0.05, 0.0165))
            ell(bm, (0, 0.012, 0), (0.025, 0.035, 0.018))
            ell(bm, (s * 0.022, 0.03, -0.006), (0.018, 0.032, 0.015), (0, 0, -s * 20))
            for _, x, ln, r in FINGERS:
                b = V((s * x, PALM - 0.006, 0.001))
                tube(bm, finger_pts(b, s * x * 0.9, ln), [r * 1.06, r * .94, r * 1.05, r * .86, r * .72], 14, 14)
                tip = finger_pts(b, s * x * 0.9, ln)[-1]
                ell(bm, tip, r * .73, seg=12, rings=8)
            tb = thumb_pts(s)
            tube(bm, tb, [.0145, .0125, .0125, .0095], 14, 12)
            ell(bm, tb[-1], .0096, seg=12, rings=8)
            ob = fuse(from_bm(f'mano{k}', bm), 0.0029, 3)

            def detail(co, n, s=s):
                # Nudillos y tendones marcados
                d = 0
                for _, x, ln, r in FINGERS:
                    d += .0022 * blob_at(co, (s * x, PALM - .004, .014), .009)
                    if co.z > 0 and abs(co.x - s * x) < .008 and .03 < co.y < PALM:
                        d += .0008
                return d
            displace(ob, detail)
            nail = hexc(nails)

            def col(co, n, s=s, m=a['hand']):
                c = skin(m @ (co * scale), n) if callable(skin) else skin.copy()
                for _, x, ln, r in FINGERS:
                    pts = finger_pts(V((s * x, PALM - .006, .001)), s * x * .9, ln)
                    c = mix(c, c * V((1.0, .72, .62)), .55 * blob_at(co, (s * x, PALM, .012), .011))
                    c = mix(c, c * V((1.0, .72, .62)), .5 * blob_at(co, pts[2] + V((0, 0, r)), .008))
                    q = co - (pts[-1] + V((0, -.004, r * .75)))
                    if (q.x / (r * .62)) ** 2 + (q.y / .0085) ** 2 < 1 and q.z > -.004:
                        c = nail.copy()
                return c
            paint(ob, col, 0.6)
            ob.data.transform(a['hand'] @ Matrix.Scale(scale, 4))
            ob.data.update()
            inv = (a['hand'] @ Matrix.Scale(scale, 4)).inverted()

            def wfn(co, k=k, s=s, inv=inv):
                p = inv @ co
                tb = thumb_pts(s)
                td, tt = seg_dist(p, tb[1], tb[-1])
                best = min(((seg_dist(p, *(finger_pts(V((s * x, PALM - .006, .001)), s * x * .9, ln)[i] for i in (0, -1))), n) for n, x, ln, _ in FINGERS), key=lambda q: q[0][0])
                (fd, ft), name = best
                if td < fd and p.x * s > .024 and tt > 0:
                    t = smooth(0, .35, tt)
                    return {f'thumb.{k}': t, f'hand.{k}': 1 - t}
                t1 = smooth(PALM - .018, PALM + .008, p.y)
                t2 = smooth(KNUCKLE - .12, KNUCKLE + .1, ft)
                return {f'hand.{k}': 1 - t1, f'{name}1.{k}': t1 * (1 - t2), f'{name}2.{k}': t1 * t2}
            self.add(ob, wfn, 1500, 'body', 1.35)

    def arms(self, r_up, r_fo, color, start=0.0, end=1.0, rough=.8, tris=650, name='brazo', fn=None, seg=40, uv=1.0, cap=True):
        """Tubo a lo largo del brazo. start y end van de 0 (hombro) a 1 (muñeca)."""
        total = self.cfg['upper'] + self.cfg['fore']
        def around(a, co):
            q = co - a['shoulder']
            m = a['hand'].to_3x3()
            return math.degrees(math.atan2(q.dot(m @ V((a['s'], 0, 0))), q.dot(m @ V((0, 0, 1)))))
        for k, a in self.arm.items():
            bm = bmesh.new()
            pts = [a['shoulder'] + a['dir'] * total * (start + (end - start) * i / 6) for i in range(7)]
            radii = spline([float(x) for x in [*r_up, *r_fo]], 7)
            tube(bm, pts, radii, seg, 90, caps=cap)
            ob = recalc(from_bm(f'{name}{k}', bm))
            if fn:
                displace(ob, lambda co, n, a=a: fn((co - a['shoulder']).dot(a['dir']) / total, co, n))
            paint(ob, (lambda co, n, a=a: color((co - a['shoulder']).dot(a['dir']) / total, co, n, around(a, co))) if callable(color) else color, rough)
            self.add(ob, self.w_arm(k), tris, 'body', uv)

    # ---------- Torso y piernas ----------

    def torso(self, blobs, color, disp=None, rough=.85, tris=2200, voxel=.0065, uv=1.0):
        bm = bmesh.new()
        for c, r, *rot in blobs:
            ell(bm, c, r, rot[0] if rot else (0, 0, 0), 32, 20)
        for a in self.arm.values():
            tube(bm, [a['shoulder'] + V((-a['s'] * .05, 0, 0)), a['shoulder'] + a['dir'] * .04], self.cfg['shoulder_r'] * .95, 20, 6)
            tube(bm, [self.neck + V((0, .012, -.035)), a['shoulder'] + V((0, 0, -.012))], [self.cfg['shoulder_r'] * .85, self.cfg['shoulder_r'] * .95], 20, 8)
        ob = fuse(from_bm('torso', bm), voxel, 10)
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
            bm = bmesh.new()
            tube(bm, [(s * hip_w * .7, .02, z), (s * hip_w, -.15, z + .02), (s * (hip_w + .03), knee, z - .01), (s * (hip_w + .03), knee - .01, z * .55), (s * (hip_w + .03), knee, .09)],
                 [r * 1.15, r * 1.05, r * .85, r * .68, r * .72], 20, 40)
            ob = recalc(from_bm(f'pierna{k}', bm))
            displace(ob, lambda co, n: .004 * fbm(co, 18))
            paint(ob, color, .9)
            self.add(ob, lambda co: {'hips': 1}, 320, 'body', .5)
            bm = bmesh.new()
            x = s * (hip_w + .03)
            ell(bm, (x, knee - .06, .035), (.045, .105, .038))
            ell(bm, (x, knee, .06), (.042, .05, .055))
            ob = fuse(from_bm(f'zapato{k}', bm), .008, 3)
            paint(ob, shoe, .45)
            self.add(ob, lambda co: {'hips': 1}, 160, 'body', .5)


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


def finger_pts(b, spread, ln):
    """Dedo en reposo, apenas doblado hacia la palma (-Z)."""
    d = V((spread, 1, 0)).normalized()
    return [b + d * ln * t + V((0, 0, -.018 * t * t)) for t in (0, .25, .5, .78, 1)]


def thumb_pts(s):
    return [V((s * .018, .012, -.004)), V((s * .038, .036, -.01)), V((s * .052, .062, -.014)), V((s * .058, .086, -.016))]


def seg_dist(p, a, b):
    ab = b - a
    t = min(max((p - a).dot(ab) / ab.length_squared, 0), 1)
    return (p - (a + ab * t)).length, t
