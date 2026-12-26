"""Los tres escenarios con la luz horneada en una sola textura. Uso:

  blender -b --factory-startup --python escenarios.py -- <cantina|bar|andino> <carpeta> [vista] [tam] [muestras]

La mesa va en el origen. +Y es el fondo que se ve en el menú. Lo que brilla (neones, focos)
va aparte, sin textura, para que el navegador le ponga el resplandor.
"""
import math
import os
import random
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import bmesh
import bpy
import detalles as D
import materiales as M
from lib import *  # noqa: F403

TAU = math.tau
HERE = os.path.dirname(os.path.abspath(__file__))
FONTS = 'C:/Windows/Fonts/'


class Set:
    def __init__(self, name, wonk=1.0):
        self.name, self.wonk = name, wonk
        self.obs, self.glows, self.sky, self.proxies, self.glass = [], [], [], [], []
        self.rnd = random.Random(name)

    # Todo lo que está lejos de la mesa se tuerce igual, como un decorado de Coraline
    def warp(self, co):
        r = math.hypot(co.x, co.y)
        k = self.wonk * smooth(1.6, 3.2, r)
        z = co.z
        return co + V((.10 * math.sin(co.y * .55 + z * .9) + .05 * z * math.sin(co.x * .4 + 1), .09 * math.sin(co.x * .6 + z * .8 + 2) - .035 * z * math.sin(co.y * .5), .07 * math.sin(co.x * .8 + co.y * .6) * min(z, 1.5) / 1.5)) * k

    def add(self, ob, mat, dens=1.0, kind='obs'):
        set_mat(ob, mat)
        me = ob.data
        at = me.attributes.new('part', 'INT', 'FACE')
        at.data.foreach_set('value', [int(dens * 100)] * len(me.polygons))
        getattr(self, kind).append(ob)
        return ob

    def mesh(self, name, mat, fn, dens=1.0, sub=0):
        bm = bmesh.new()
        fn(bm)
        ob = recalc(from_bm(name, bm))
        if sub:
            subdiv(ob, sub)
        return self.add(ob, mat, dens)

    def slab(self, mat, c, size, rot=(0, 0, 0), bevel=.008, dens=1.0, cuts=0, name='caja'):
        """Caja; con cuts se subdivide para que la torsión la curve."""
        def fn(bm):
            box(bm, (0, 0, 0), size, bevel=bevel if not cuts else 0, segs=1)
            if cuts:
                bmesh.ops.subdivide_edges(bm, edges=[e for e in bm.edges if e.calc_length() > .5], cuts=cuts, use_grid_fill=True)
            bmesh.ops.transform(bm, verts=bm.verts, matrix=Matrix.Translation(c) @ Euler([math.radians(a) for a in rot]).to_matrix().to_4x4())
        ob = self.mesh(name, mat, fn, dens)
        if cuts:
            ob.data.shade_flat()
        return ob

    def pic(self, file, c, w, h, face, tilt=0, dens=2.5, frame=None, emit=0.0, gain=1.0, off=.012):
        """Lámina en la pared. face: hacia dónde mira ('-y', '+x', ...)."""
        n = {'-y': V((0, -1, 0)), '+y': V((0, 1, 0)), '-x': V((-1, 0, 0)), '+x': V((1, 0, 0))}[face]
        u = V((0, 0, 1)).cross(n)
        up = V((0, 0, 1))
        a = math.radians(tilt)
        u, up = u * math.cos(a) + up * math.sin(a), up * math.cos(a) - u * math.sin(a)
        c = V(c)
        bm = bmesh.new()
        uv = bm.loops.layers.uv.new('img')
        N = 6
        grid = [[bm.verts.new(c + n * off + u * w * (i / N - .5) + up * h * (j / N - .5)) for i in range(N + 1)] for j in range(N + 1)]
        for j in range(N):
            for i in range(N):
                f = bm.faces.new((grid[j][i], grid[j][i + 1], grid[j + 1][i + 1], grid[j + 1][i]))
                for l, (p, q) in zip(f.loops, ((i, j), (i + 1, j), (i + 1, j + 1), (i, j + 1))):
                    l[uv].uv = (p / N, q / N)
        ob = from_bm(file, bm)
        self.add(ob, M.picture(file, emit=emit, gain=gain), dens)
        if frame:
            t, mat = frame
            def fr(bm):
                for su, sv, lu, lv in ((0, .5, w + 2 * t, t), (0, -.5, w + 2 * t, t), (.5, 0, t, h), (-.5, 0, t, h)):
                    m = Matrix((u, up, n)).transposed().to_4x4()
                    m.translation = c + u * su * (w + t) + up * sv * (h + t) + n * .012
                    vs = box(bm, (0, 0, 0), (lu, lv, .035), bevel=.005, segs=1)
                    bmesh.ops.transform(bm, verts=vs, matrix=m)
            self.mesh('marco', mat, fr)
        return ob

    def glow(self, fn, color, gain=1.0):
        bm = bmesh.new()
        fn(bm)
        ob = recalc(from_bm('brillo', bm))
        c = hexc(color) * gain
        ca = ob.data.color_attributes.new('Col', 'FLOAT_COLOR', 'POINT')
        ca.data.foreach_set('color', [x for _ in ob.data.vertices for x in (*c, 1)])
        self.glows.append(ob)
        return ob

    def neon(self, text, c, face, size, color, font='ROCKB.TTF', power=14, tilt=0, outline=False, thick=.0095):
        """Letrero de neón: tubos de verdad más su luz en la pared."""
        cu = bpy.data.curves.new('neon', 'FONT')
        cu.body, cu.size, cu.align_x, cu.align_y = text, size, 'CENTER', 'CENTER'
        cu.font = bpy.data.fonts.load(FONTS + font, check_existing=True)
        cu.fill_mode, cu.bevel_depth, cu.bevel_resolution, cu.resolution_u = 'NONE', thick, 1, 5
        tmp = link('neon', cu)
        n = {'-y': 0, '+y': 180, '-x': -90, '+x': 90}[face]
        m = Matrix.Translation(c) @ Matrix.Rotation(math.radians(n), 4, 'Z') @ Matrix.Rotation(math.radians(tilt), 4, 'Y') @ Matrix.Rotation(math.radians(90), 4, 'X')
        me = bpy.data.meshes.new_from_object(tmp.evaluated_get(bpy.context.evaluated_depsgraph_get()))
        bpy.data.objects.remove(tmp)
        xs = [v.co.x for v in me.vertices]
        ys = [v.co.y for v in me.vertices]
        me.transform(m)
        ob = link('neon', me)
        cc = hexc(color)
        ca = me.color_attributes.new('Col', 'FLOAT_COLOR', 'POINT')
        ca.data.foreach_set('color', [x for _ in me.vertices for x in (*cc, 1)])
        self.glows.append(ob)
        w, h = max(xs) - min(xs), max(ys) - min(ys)
        if outline:
            pts = [m @ V((sx * (w / 2 + size * .3), sy * (h / 2 + size * .28), 0)) for sx, sy in ((-1, -1), (1, -1), (1, 1), (-1, 1))]
            self.glow(lambda bm: [tube(bm, [a, b], thick, 10) for a, b in zip(pts, pts[1:] + pts[:1])], outline)
        front = m.to_3x3() @ V((0, 0, 1))
        self.light('AREA', V(c) + front * .10, color, power * .6, size=(w, h), aim=V(c) - front)
        self.light('AREA', V(c) + front * .12, color, power * .8, size=(w, h), aim=V(c) + front * 2)
        return ob

    def pane(self, c, w, h):
        """Paño de vidrio, mirando a +Y: el navegador lo pone transparente y con su reflejo."""
        bm = bmesh.new()
        uv = bm.loops.layers.uv.new('img')
        q = [(-.5, -.5), (.5, -.5), (.5, .5), (-.5, .5)]
        f = bm.faces.new([bm.verts.new(V(c) + V((x * w, 0, z * h))) for x, z in q])
        for l, (x, z) in zip(f.loops, q):
            l[uv].uv = (x + .5, z + .5)
        ob = from_bm('vidrio', bm)
        ob.hide_render = True
        self.glass.append(ob)

    def light(self, kind, c, color, power, size=.1, aim=None, spot=80, blend=.6):
        d = bpy.data.lights.new('luz', kind)
        d.color, d.energy = hexc(color), power
        if kind == 'AREA':
            if hasattr(size, '__len__'):
                d.shape, d.size, d.size_y = 'RECTANGLE', *size
            else:
                d.size = size
        else:
            d.shadow_soft_size = size
        if kind == 'SPOT':
            d.spot_size, d.spot_blend = math.radians(spot), blend
        o = link('luz', d)
        o.location = c
        if aim is not None:
            look_at(o, aim)
        return o

    def bulb(self, c, r=.035, color='#ffcf80', power=6):
        self.glow(lambda bm: ell(bm, c, (r, r, r * 1.2), seg=16, rings=10), color)
        if power:
            self.light('POINT', c, color, power, size=r)

    # ---------- Muebles ----------

    def lamp(self, c, r=.26, power=130, color='#ffb765', shade='#1f3a2c', top=3.0, spot=True):
        x, y, z = c
        prof = [(.03, z + .16), (.05, z + .15), (.06, z + .1), (r * .55, z + .075), (r * .9, z + .01), (r, z - .03), (r * .97, z - .035), (r * .86, z), (r * .5, z + .06), (.03, z + .08)]
        self.mesh('pantalla', M.plain(shade, .3, .35), lambda bm: lathe(bm, prof, (x, y, 0), 48), 1.4)
        self.mesh('cable', M.plain('#15110f', .1), lambda bm: tube(bm, [(x, y, z + .15), (x + .01, y, top)], .008, 6, 4), .5)
        self.glow(lambda bm: ell(bm, (x, y, z + .005), (.05, .05, .058), seg=20, rings=14), '#ffdc9a')
        if spot:
            self.light('SPOT', (x, y, z - .01), color, power, size=.06, aim=(x, y, 0), spot=140, blend=.9)
            self.light('POINT', (x, y, z + .3), color, power * .05, size=.1)

    def stool(self, c, h=.62, r=.17, color='#5a3018', rot=0):
        x, y = c

        def fn(bm):
            lathe(bm, [(0, h), (r * .93, h), (r, h - .012), (r, h - .04), (r * .92, h - .05), (0, h - .05)], (x, y, 0), 36)
            for i in range(4):
                t = rot + TAU * (i + .5) / 4
                p = lambda k, z, t=t: (x + k * math.cos(t), y + k * math.sin(t), z)
                tube(bm, [p(r * .68, h - .04), p(r * .9, h * .5), p(r * 1.12, 0)], [.017, .022, .016], 12, 7)
                u = t + TAU / 4
                k = r * .97
                tube(bm, [p(k, h * .33), (x + k * math.cos(u), y + k * math.sin(u), h * .33)], .012, 9, 7)
        self.mesh('banco', M.wood(color, 'z'), fn, .8)

    BOT = ['#6b3410', '#234f27', '#a8571a', '#39241a', '#7a1a1a', '#23496b', '#b98a35']

    def bottle(self, c, h=.27, dens=.9):
        x, y, z = c
        r = self.rnd.uniform(.030, .038)
        col = self.rnd.choice(self.BOT)
        k = h * self.rnd.uniform(.85, 1.12)
        self.mesh('botella', M.plain(col, .2, .15, dirt=.3, edge=.8), lambda bm: lathe(bm, [(r * .95, z), (r * 1.02, z + .008), (r * 1.02, z + k * .55), (r * .96, z + k * .61), (r * .78, z + k * .67), (r * .52, z + k * .74), (r * .4, z + k * .81), (r * .36, z + k * .955), (r * .45, z + k * .96), (r * .46, z + k), (0, z + k)], (x, y, 0), 18), dens)
        lab = self.rnd.randrange(4)
        cols = [('#e8d9b0', '#9c1f1f'), ('#b3252b', '#f0c040'), ('#1f5a3a', '#efe2c2'), ('#f0b040', '#2a1408')][lab]
        self.mesh('etiqueta', M.plain(cols[0], .1, .7, dirt=.2), lambda bm: lathe(bm, [(r * 1.05, z + k * .16), (r * 1.05, z + k * .44)], (x, y, 0), 18), dens)
        self.mesh('franja', M.plain(cols[1], .1, .7, dirt=.2), lambda bm: lathe(bm, [(r * 1.08, z + k * .27), (r * 1.08, z + k * .34)], (x, y, 0), 18), dens)

    def crate(self, c, rot=0, color='#a81f1c', full=.8):
        """Caja plástica de cerveza con sus botellas."""
        x, y, z = c
        m = Matrix.Translation(c) @ Matrix.Rotation(math.radians(rot), 4, 'Z')

        def fn(bm):
            for sx, sy, w, dd in ((0, .15, .42, .018), (0, -.15, .42, .018), (.20, 0, .018, .30), (-.20, 0, .018, .30)):
                for h, t in ((.035, .07), (.135, .05), (.225, .055)):
                    box(bm, (sx, sy, h), (w, dd, t), bevel=.006, segs=2)
            for sx in (-.2, .2):
                for sy in (-.15, .15):
                    box(bm, (sx, sy, .125), (.03, .03, .25), bevel=.006, segs=2)
            box(bm, (0, 0, .012), (.40, .29, .02), bevel=.004)
            bmesh.ops.transform(bm, verts=bm.verts, matrix=m)
        self.mesh('caja', M.plain(color, .2, .45), fn, 1.0)
        for i in range(4):
            for j in range(3):
                if self.rnd.random() < full:
                    q = m @ V((-.145 + .097 * i, -.095 + .095 * j, .024))
                    self.bottle(tuple(q), .27)

    def shelf(self, a, b, z, depth, mat, n=8, face=(0, -1), bottles=True):
        """Repisa de a a b (xy) con botellas."""
        a, b = V((*a, z)), V((*b, z))
        mid, d = (a + b) / 2, b - a
        ang = math.degrees(math.atan2(d.y, d.x))
        self.slab(mat, mid, (d.length, depth, .035), (0, 0, ang), dens=1.0)
        if bottles:
            for i in range(n):
                p = a.lerp(b, (i + .5) / n)
                if self.rnd.random() < .9:
                    self.bottle((p.x + face[0] * self.rnd.uniform(-.02, .03) + self.rnd.uniform(-.01, .01), p.y + face[1] * self.rnd.uniform(-.02, .03), z + .018))

    def window(self, c, w, h, face, wood_mat, emit=1.0):
        """Ventana con la vista nocturna del Cusco y marco con relieve."""
        self.pic('ventana-cusco', c, w, h, face, dens=2.2, emit=emit, off=.085)
        n = {'-y': V((0, -1, 0)), '+x': V((1, 0, 0)), '-x': V((-1, 0, 0)), '+y': V((0, 1, 0))}[face]
        u = V((0, 0, 1)).cross(n)
        c = V(c)
        ang = math.degrees(math.atan2(u.y, u.x))
        for du, dz, lu, lz, t in ((0, h / 2 + .06, w + .34, .13, .13), (0, -h / 2 - .06, w + .4, .11, .2), (w / 2 + .05, 0, .11, h + .1, .11), (-w / 2 - .05, 0, .11, h + .1, .11), (-.005, 0, .05, h, .06), (0, h * .3 - .035, w, .05, .06)):
            self.slab(wood_mat, c + u * du + V((0, 0, dz)) + n * .10, (lu, t, lz), (0, 0, ang), bevel=.012, dens=1.2)

    def plant(self, c, s=1.0, pot='#a34a26', leaf='#2f5a26', n=16, hang=False):
        x, y, z = c
        self.mesh('maceta', M.plain(pot, .35, .8), lambda bm: lathe(bm, [(0, z), (.10 * s, z), (.15 * s, z + .1 * s), (.16 * s, z + .2 * s), (.13 * s, z + .27 * s), (.145 * s, z + .29 * s), (.12 * s, z + .29 * s), (.11 * s, z + .25 * s), (0, z + .25 * s)], (x, y, 0), 36))

        def leaves(bm):
            for i in range(n):
                t = i * 2.4
                ln = s * self.rnd.uniform(.35, .6)
                up = self.rnd.uniform(.35, 1.0) if not hang else self.rnd.uniform(-.1, .5)
                d = V((math.cos(t), math.sin(t), 0))
                o = V((x, y, z + .26 * s))
                pts = [o, o + d * ln * .3 + V((0, 0, ln * up * .8)), o + d * ln * .7 + V((0, 0, ln * up * (1 if not hang else .1))), o + d * ln + V((0, 0, ln * up * (.75 if not hang else -1.2)))]
                tube(bm, pts, [.008 * s, .038 * s, .05 * s, .03 * s, .002], 10, 16, flat=.12)
        self.mesh('hojas', M.plain(leaf, .5, .6, 9, edge=.8), leaves, .8)

    def proxy(self, fn):
        """Bulto que solo proyecta sombra en el horneado (la mesa y los bancos son dinámicos)."""
        bm = bmesh.new()
        fn(bm)
        ob = from_bm('proxy', bm)
        set_mat(ob, M.plain('#3a2a1a', dirt=0, edge=0))
        self.proxies.append(ob)

    # ---------- Horneado y exportación ----------

    def split_fine(self, size):
        """Separa las piezas de caras más chicas que un píxel de la textura: ahí se horneaban en negro."""
        area = sum(p.area * at.value ** 2 / 1e4 for ob in self.obs for p, at in zip(ob.data.polygons, ob.data.attributes['part'].data))
        texel = 1.5 * math.sqrt(area) / (size * .7)
        fine = []
        for ob in self.obs:
            if any(n.type == 'TEX_IMAGE' for m in ob.data.materials for n in m.node_tree.nodes):
                continue
            me, k = ob.data, ob.data.attributes['part'].data[0].value / 100
            long_ = [max((me.vertices[a].co - me.vertices[b].co).length for a, b in p.edge_keys) for p in me.polygons]
            wide = [p.area / max(l, 1e-6) for p, l in zip(me.polygons, long_)]
            # Una tabla grande con sus cantos menudos se queda en la textura: en cuatro vértices no cabe la luz
            big = sum(p.area for p, l, w in zip(me.polygons, long_, wide) if l * k > 8 * texel and w * k > 2.5 * texel)
            if big > .2 * sum(p.area for p in me.polygons):
                continue
            wide.sort()
            if sorted(long_)[len(long_) // 2] * k < 5 * texel or wide[len(wide) // 2] * k < 1.6 * texel:
                fine.append(ob)
        self.obs = [o for o in self.obs if o not in fine]
        names = {}
        for o in fine:
            names[o.name.split('.')[0]] = names.get(o.name.split('.')[0], 0) + 1
        print(f'FINAS {len(fine)}, píxel {texel * 1000:.1f} mm', names)
        return fine

    def finish(self, work, vista, size, samples, world=(.02, .025, .05), strength=1.0):
        sc = bpy.context.scene
        for ob in [*self.obs, *self.glows, *self.sky, *self.glass]:
            for v in ob.data.vertices:
                v.co = self.warp(v.co)
            ob.data.update()
        sc.world = bpy.data.worlds.new('w')
        sc.world.use_nodes = True
        bg = next(n for n in sc.world.node_tree.nodes if n.type == 'BACKGROUND')
        bg.inputs['Color'].default_value = (*world, 1)
        bg.inputs['Strength'].default_value = strength
        gm = bpy.data.materials.new('glow')
        gm.use_nodes = True
        nt = gm.node_tree
        nt.nodes.clear()
        a = nt.nodes.new('ShaderNodeAttribute')
        a.attribute_name = 'Col'
        em = nt.nodes.new('ShaderNodeEmission')
        em.inputs['Strength'].default_value = 5
        o = nt.nodes.new('ShaderNodeOutputMaterial')
        nt.links.new(a.outputs['Color'], em.inputs['Color'])
        nt.links.new(em.outputs[0], o.inputs[0])
        for g in self.glows:
            set_mat(g, gm)
            g.visible_shadow = g.visible_diffuse = False
        sm = attr_material('cielo', 'Col')
        for s in self.sky:
            set_mat(s, sm)
            s.visible_shadow = s.visible_diffuse = False
        print('OBJETOS', len(self.obs), 'TRI', sum(len(p.vertices) - 2 for ob in self.obs for p in ob.data.polygons), 'BRILLO', sum(len(p.vertices) - 2 for ob in self.glows for p in ob.data.polygons))
        tally = {}
        for ob in self.obs:
            n = ob.name.split('.')[0]
            tally[n] = tally.get(n, 0) + sum(len(p.vertices) - 2 for p in ob.data.polygons)
        print('PESO', sorted(((v, k) for k, v in tally.items()), reverse=True)[:14])
        if vista:
            cams = [((0, -1.05, 1.42), (0, 1, 1.15)), ((1.05, 0, 1.42), (-1, 0, 1.15)), ((0, 1.05, 1.42), (0, -1, 1.15)), ((-1.05, 0, 1.42), (1, 0, 1.15))]
            for i, (e, t) in enumerate(cams):
                cam = bpy.data.cameras.get('pcam')
                preview(f'{work}/{self.name}_{i}.png', e, t, (800, 520), 21, 32, strength, warm=False)
                bg.inputs['Color'].default_value = (*world, 1)
            print('VISTA LISTA')
            return
        fine = join(self.split_fine(size), f'{self.name}_fino')
        room = join(self.obs, self.name)
        room.data.uv_layers.new(name='bake')
        room.data.uv_layers.active = room.data.uv_layers['bake']
        room.data.uv_layers['bake'].active_render = True
        dens = {a.value: a.value / 100 for a in room.data.attributes['part'].data}
        unwrap(room, dens, margin=.0012, angle=66)
        img = new_image(f'{self.name}_luz', size)
        for slot in room.material_slots:
            n = slot.material.node_tree.nodes.new('ShaderNodeTexImage')
            n.image = img
            slot.material.node_tree.nodes.active = n
        sc.cycles.samples = samples
        sc.cycles.max_bounces, sc.cycles.diffuse_bounces = 6, 4
        sc.cycles.sample_clamp_indirect = 4
        select([room])
        bpy.ops.object.bake(type='COMBINED', pass_filter={'DIFFUSE', 'DIRECT', 'INDIRECT', 'COLOR', 'EMIT'}, use_clear=False, margin=4)
        fine.data.color_attributes.new('Luz', 'FLOAT_COLOR', 'POINT')
        fine.data.color_attributes.active_color = fine.data.color_attributes['Luz']
        select([fine])
        bpy.ops.object.bake(type='COMBINED', pass_filter={'DIFFUSE', 'DIRECT', 'INDIRECT', 'COLOR', 'EMIT'}, use_clear=False, target='VERTEX_COLORS')
        # Los vértices metidos dentro de otra pieza salen negros y manchan a su vecino visible
        light = fine.data.color_attributes['Luz'].data
        near = {}
        for a, b in (e.vertices for e in fine.data.edges):
            near.setdefault(a, []).append(b)
            near.setdefault(b, []).append(a)
        dark = {i for i, c in enumerate(light) if sum(c.color[:3]) < .012}
        for _ in range(4):
            lit = {i: [light[j].color[:3] for j in near.get(i, ()) if j not in dark] for i in dark}
            for i, cs in lit.items():
                if cs:
                    light[i].color = [.8 * sum(x) / len(cs) for x in zip(*cs)] + [1]
                    dark.discard(i)
        img.filepath_raw, img.file_format = f'{work}/{img.name}.png', 'PNG'
        img.save()
        mat = bpy.data.materials.new('escena')
        mat.use_nodes = True
        nt = mat.node_tree
        t = nt.nodes.new('ShaderNodeTexImage')
        t.image = img
        nt.links.new(t.outputs[0], next(n for n in nt.nodes if n.type == 'BSDF_PRINCIPLED').inputs['Base Color'])
        for layer in [l.name for l in room.data.uv_layers if l.name != 'bake']:
            room.data.uv_layers.remove(room.data.uv_layers[layer])
        set_mat(room, mat)
        for p in room.data.polygons:
            p.material_index = 0
        room.data.attributes.remove(room.data.attributes['part'])
        # Para el GLB los colores van en un material que sí los exporte
        for layer in [l.name for l in fine.data.uv_layers]:
            fine.data.uv_layers.remove(fine.data.uv_layers[layer])
        fine.data.attributes.remove(fine.data.attributes['part'])
        for extra in [a.name for a in fine.data.color_attributes if a.name != 'Luz']:
            fine.data.color_attributes.remove(fine.data.color_attributes[extra])
        for c in fine.data.color_attributes['Luz'].data:
            c.color = [min(max(x, 0), 1) for x in c.color[:3]] + [1]
        set_mat(fine, attr_material('fino_v', 'Luz', emit=False))
        for p in fine.data.polygons:
            p.material_index = 0
        keep = [room, fine]
        for lst, nm in ((self.glows, 'glow'), (self.sky, 'cielo')):
            if lst:
                j = join(lst, f'{self.name}_{nm}')
                for extra in [a.name for a in j.data.color_attributes if a.name != 'Col']:
                    j.data.color_attributes.remove(j.data.color_attributes[extra])
                m = attr_material(f'{nm}_glb', 'Col', emit=False)
                bs = next(n for n in m.node_tree.nodes if n.type == 'BSDF_PRINCIPLED')
                for l in list(bs.inputs['Roughness'].links):
                    m.node_tree.links.remove(l)
                m.name = nm + '_v'
                set_mat(j, m)
                keep.append(j)
        if self.glass:
            keep.append(join(self.glass, f'{self.name}_vidrio'))
        out = os.path.join(HERE, '..', 'recursos', 'modelos')
        os.makedirs(out, exist_ok=True)
        select(keep)
        bpy.ops.export_scene.gltf(filepath=os.path.join(out, f'{self.name}.glb'), use_selection=True, export_format='GLB', export_animations=False, export_yup=True, export_vertex_color='MATERIAL')
        print('EXPORTADO', self.name)


def panel(s, name, mat, o, a, b, look, cuts=12, dens=1.0):
    """Plano de o a o+a+b, subdividido para que se tuerza y mirando hacia `look`."""
    o, a, b = V(o), V(a), V(b)
    bm = bmesh.new()
    g = [[bm.verts.new(o + a * i / cuts + b * j / cuts) for i in range(cuts + 1)] for j in range(cuts + 1)]
    for j in range(cuts):
        for i in range(cuts):
            bm.faces.new((g[j][i], g[j][i + 1], g[j + 1][i + 1], g[j + 1][i]))
    ob = from_bm(name, bm)
    if (V(look) - ob.data.polygons[0].center).dot(ob.data.polygons[0].normal) < 0:
        ob.data.flip_normals()
    return s.add(ob, mat, dens)


def room(s, floor, walls, ceil, half=3.4, height=3.0, cuts=12):
    """Cuarto por dentro: piso, cuatro paredes y techo."""
    H, L = half, 2 * half
    for name, mat, o, a, b in (('piso', floor, (-H, -H, 0), (L, 0, 0), (0, L, 0)), ('techo', ceil, (-H, -H, height), (0, L, 0), (L, 0, 0)),
                               ('fondo', walls, (-H, H, 0), (L, 0, 0), (0, 0, height)), ('frente', walls, (H, -H, 0), (-L, 0, 0), (0, 0, height)),
                               ('izq', walls, (-H, -H, 0), (0, L, 0), (0, 0, height)), ('der', walls, (H, H, 0), (0, -L, 0), (0, 0, height))):
        panel(s, name, mat, o, a, b, (0, 0, height / 2), cuts)
    s.proxy(lambda bm: [lathe(bm, [(0, .74), (.9, .74), (.9, .69), (.2, .69), (.1, .4), (.3, .05), (0, .05)], seg=32)])


def wainscot(s, mat, cap, half=3.4, h=1.0, skip=()):
    for side, (c, size, rot) in {'fondo': ((0, half - .025, h / 2), (2 * half, .05, h), 0), 'frente': ((0, -half + .025, h / 2), (2 * half, .05, h), 0),
                                 'izq': ((-half + .025, 0, h / 2), (.05, 2 * half, h), 0), 'der': ((half - .025, 0, h / 2), (.05, 2 * half, h), 0)}.items():
        if side in skip:
            continue
        s.slab(mat[0 if side in ('fondo', 'frente') else 1], c, size, cuts=8, dens=.9, name='zocalo')
        k = tuple(x if x > .06 else .1 for x in size[:2])
        s.slab(cap, (c[0] * .994, c[1] * .994, h + .025), (*k, .06), cuts=8, dens=.8)


# ---------- Cantina ----------

def cantina():
    s = Set('cantina', 1.0)
    dark = '#4a2614'
    W = lambda ax, p=0, pa=None, c=dark: M.wood(c, ax, p, paxis=pa)
    wall = M.plaster('#b9853f')
    room(s, W('y', .17, 'x', '#6b3a1c'), wall, W('x', .28, 'y', '#33190c'))
    wainscot(s, (W('z', .16, 'x'), W('z', .16, 'y')), W('x'))
    for y in (-2.4, -.9, .75, 2.3):  # vigas
        s.slab(W('x', c='#3a1d0f'), (0, y, 2.88), (6.9, .22, .24), cuts=8, bevel=0)
    for x, y in ((-3.3, -3.3), (3.3, 3.3), (-3.3, 3.3), (3.3, -3.3)):
        s.slab(W('z', c='#3a1d0f'), (x, y, 1.5), (.24, .24, 3), cuts=5)
    # Fondo (+Y): puerta con cortina tejida, letreros y neón
    s.slab(W('z', .19, 'x', '#3d2010'), (-1.3, 3.34, 1.02), (.98, .08, 2.04), dens=1.1)
    for c, z in (((-1.85, 3.32, 1.06), (.13, .16, 2.2)), ((-.75, 3.32, 1.06), (.13, .16, 2.2)), ((-1.3, 3.32, 2.16), (1.34, .18, .16))):
        s.slab(W('z', c='#2f170b'), c, z)
    # Solo dos mantos en todo el cuarto: la cortina de la puerta y el grande de la izquierda
    s.pic('manto-rojo', (-1.3, 3.28, 1.45), .78, 1.04, '-y', dens=2.4)
    s.mesh('manija', M.plain('#c98f35', .3, .3, metal=.5), lambda bm: ell(bm, (-.92, 3.27, 1.0), .032))
    s.pic('pizarra-tragos', (.12, 3.36, 1.78), .72, 1.36, '-y', 1.5, 3, (.045, W('z', c='#2f170b')))
    s.pic('cuadro-machupicchu', (-1.3, 3.34, 2.52), .82, .52, '-y', -2, 2.4, (.05, W('x', c='#6b3f1c')), gain=3)
    s.neon('CHICHA', (1.55, 3.27, 2.2), '-y', .46, '#ff3aa8', power=20, tilt=-3, outline='#35e0ff')
    s.pic('reglas', (2.55, 3.36, 1.7), .52, .72, '-y', -4, 2.6, (.035, W('z', c='#2f170b')))
    s.plant((.78, 3.05, 0), 1.35)
    # Mesita del fondo a la derecha, con tejido y botellas
    s.slab(W('x', .14, 'y', '#6b3a1c'), (2.05, 2.75, .74), (1.1, .7, .05))
    for x in (1.6, 2.5):
        for y in (2.48, 3.02):
            s.slab(W('z'), (x, y, .36), (.07, .07, .72), dens=.6)
    for x, y in ((1.8, 2.8), (1.95, 2.65), (2.35, 2.85)):
        s.bottle((x, y, .765), .28)
    s.stool((1.45, 2.3), .46)
    s.stool((2.5, 2.2), .46)
    # Izquierda (-X): ventana al Cusco y tapiz
    s.window((-3.38, .35, 1.75), 1.0, 1.35, '+x', W('z', c='#3a1d0f'), emit=.9)
    s.light('AREA', (-3.2, .35, 1.75), '#5a7cff', 16, size=(1, 1.3), aim=(0, .35, 1))
    s.pic('manto-paracas', (-3.36, 2.14, 1.98), 1.72, .74, '+x', 0, 2.4)
    s.mesh('vara', W('y', c='#7a4a20'), lambda bm: tube(bm, [(-3.33, 1.2, 2.37), (-3.33, 3.08, 2.37)], .022, 8, 5))
    s.pic('letrero-chicha', (-3.36, -1.05, 1.82), .62, .9, '+x', 2, 2.8, (.045, W('z', c='#2f170b')))
    s.neon('PICANTERÍA', (-3.27, -2.2, 2.35), '+x', .26, '#ffb52e', power=10, tilt=4)
    # Rocola: el toque de neón en la esquina
    jx, jy = -2.95, -2.3
    s.mesh('rocola', W('z', c='#7a2016'), lambda bm: [box(bm, (jx, jy, .55), (.5, .78, 1.1), bevel=.05), tube(bm, [(jx - .22, jy, 1.08), (jx + .24, jy, 1.08)], .38, 28, 3)], 1.2)
    s.mesh('rejilla', M.plain('#c98f35', .4, .4), lambda bm: [box(bm, (jx + .255, jy + d, .42), (.02, .035, .5), bevel=.004, segs=1) for d in (-.24, -.16, -.08, 0, .08, .16, .24)])
    s.glow(lambda bm: tube(bm, [V((jx + .26, jy + .33 * math.cos(t), 1.06 + .33 * math.sin(t))) for t in (math.pi * i / 14 for i in range(15))], .018, 8), '#ff5a2e')
    s.glow(lambda bm: tube(bm, [V((jx + .26, jy + .26 * math.cos(t), 1.06 + .26 * math.sin(t))) for t in (math.pi * i / 14 for i in range(15))], .012, 8), '#38e8ff')
    s.glow(lambda bm: box(bm, (jx + .252, jy, 1.02), (.01, .42, .13)), '#ffc45a', .55)
    s.light('AREA', (jx + .5, jy, 1.0), '#ff7a45', 13, size=.6, aim=(0, 0, .6))
    # Derecha (+X): barra, botellas y congeladora
    s.slab(W('z', .17, 'y', '#552a14'), (2.35, .2, .5), (.12, 3.2, 1.0), dens=1.1, cuts=6)
    s.slab(W('y', c='#7a431f'), (2.42, .2, 1.04), (.52, 3.4, .075), bevel=.015, dens=1.3)
    for y in (-1.0, -.1, .8):
        s.stool((1.92, y), .66, .165, '#6b3a1c', y)
    for z in (1.32, 1.72, 2.12, 2.5):
        s.shelf((3.24, -.75), (3.24, 1.85), z, .28, W('y', c='#5a3018'), 15, (-1, 0))
    for y in (-.78, .55, 1.88):
        s.slab(W('z', c='#4a2614'), (3.24, y, 1.75), (.3, .06, 1.7))
    s.light('AREA', (3.0, .55, 2.75), '#ffa84a', 26, size=(.2, 2.2), aim=(3.24, .55, 1.4))
    fx, fy = 3.0, -1.65
    s.mesh('congeladora', M.plain('#8f1f22', .25, .35), lambda bm: [box(bm, (fx, fy, 1.0), (.66, .82, 2.0), bevel=.03)], 1.2)
    s.glow(lambda bm: box(bm, (fx - .338, fy, 1.0), (.01, .6, 1.2)), '#bfe9ff', .42)
    s.mesh('cierre', M.plain('#1c1a1c', .2, .4), lambda bm: [box(bm, (fx - .345, fy + a, 1.0), (.03, .045, 1.3), bevel=.006) for a in (-.33, .33)] + [box(bm, (fx - .345, fy, z), (.03, .66, .04), bevel=.006) for z in (.38, .8, 1.2, 1.62)])
    for z in (.42, .82, 1.22):
        for i in range(6):
            s.bottle((fx - .385, fy - .24 + .096 * i, z), .25)
    s.light('AREA', (fx - .55, fy, 1.05), '#a8e4ff', 16, size=(.55, 1.2), aim=(0, fy, .8))
    s.neon('HELADAS', (fx - .36, fy, 1.82), '-x', .15, '#ffffff', power=2, thick=.005)
    s.pic('bandera', (3.33, -2.65, 2.2), .75, .5, '-x', 3, 1.8)
    s.bottle((2.4, 1.4, 1.08)), s.bottle((2.5, 1.25, 1.08)), s.bottle((2.42, -.5, 1.08))
    s.mesh('jarra', M.plain('#5a1238', .2, .15), lambda bm: lathe(bm, [(0, 1.08), (.11, 1.08), (.13, 1.12), (.13, 1.34), (.1, 1.4), (.11, 1.44), (0, 1.44)], (2.45, .35, 0), 36))
    # Frente (-Y): afiches, neón y barriles
    s.neon('LA CANTINA', (0, -3.27, 2.3), '+y', .42, '#35e0ff', power=20, tilt=2, outline='#ff3a6e')
    s.pic('pizarra-quispe', (0, -3.36, 1.55), 1.15, .72, '+y', 1, 2.6, (.05, W('x', c='#2f170b')))
    s.pic('afiche-machupicchu', (-1.45, -3.36, 1.65), .58, .87, '+y', -4, 2.2)
    s.pic('afiche-guitarra', (1.45, -3.36, 1.7), .52, .95, '+y', 3, 2.2)
    for x, y in ((1.5, -2.9), (2.15, -2.95), (1.85, -2.45)):
        s.mesh('barril', W('z', .09, 'x', '#6b3a1c'), lambda bm, x=x, y=y: lathe(bm, [(0, .02), (.22, .02), (.27, .2), (.285, .36), (.27, .52), (.22, .7), (.2, .7), (.2, .67), (0, .67)], (x, y, 0), 40))
        s.mesh('aros', M.plain('#3a3432', .3, .4, metal=.3), lambda bm, x=x, y=y: [lathe(bm, [(r, z - .018), (r + .008, z - .016), (r + .008, z + .016), (r, z + .018)], (x, y, 0), 40) for r, z in ((.245, .1), (.283, .28), (.283, .45), (.247, .62))])
    s.plant((-2.2, -2.95, 0), 1.1, '#7a3018')
    s.crate((-1.15, -3.05, 0), 8), s.crate((-1.12, -3.07, .255), -5, '#b98a25'), s.crate((-.55, -3.0, 0), -12, '#a81f1c', .5)
    s.crate((-2.55, 2.95, 0), 14, '#b98a25'), s.crate((-2.5, 2.93, .255), 4)
    s.bottle((-.2, -2.75, 0)), s.bottle((-2.15, 2.55, 0)), s.bottle((-2.3, 2.45, 0))
    # Lo que la hace vivida: sobre las mesas y la barra
    D.plate(s, (2.12, 2.62, .765)), D.glass(s, (1.72, 2.58, .765), .7), D.glass(s, (2.28, 2.55, .765), .35), D.candle(s, (2.12, 2.92, .765))
    for i, b in enumerate((.9, .6, 0)):
        D.glass(s, (2.34, -.95 + .13 * i, 1.08), b)
    D.napkins(s, (2.32, .85, 1.08), 80), D.plate(s, (2.36, 1.08, 1.08), '#c9562a'), D.radio(s, (2.52, -.2, 1.08), '-x')
    for i, col in enumerate(('#a8321c', '#c98a2a', '#5a7a2a')):
        D.jar(s, (2.55, 1.6 + .13 * i, 1.08), col)
    # Colgado: ristras en la repisa y en las vigas del fondo, sombreros, reloj y charango
    for y, kind in ((-.95, 'aji'), (-1.12, 'ajo'), (2.08, 'choclo'), (2.25, 'aji')):
        D.ristra(s, (3.18, y, 2.45), kind=kind)
    for x, kind in ((-2.35, 'aji'), (-2.55, 'ajo'), (-2.72, 'aji')):
        D.ristra(s, (x, 3.26, 2.35), kind=kind)
    D.hat(s, (-2.4, 3.30, 1.42), '-y', '#5a3420', '#d8a83a', -10)
    D.clock(s, (-3.34, -.42, 2.28), '+x', .95, 4), D.guitar(s, (-2.75, -3.33, 1.62), '+y', -14, .85, '#a8541f')
    D.buntings(s, (-3.2, 3.18, 2.88), (3.2, 3.18, 2.88), .08, 26), D.buntings(s, (-3.2, -3.18, 2.88), (3.2, -3.18, 2.88), .08, 26)
    # En el piso
    D.broom(s, (2.95, 2.95, 0), -9, -40)
    D.pot(s, (-2.95, 1.35, 0), 1.15), D.pot(s, (-2.98, 1.78, 0), .8, '#7a3a20'), D.speaker(s, (-3.0, -1.15, 0), '+x')
    D.litter(s, (-2.0, 1.6, 1.7, 2.6)), D.litter(s, (-1.8, 1.2, -2.6, -1.7)), D.litter(s, (1.6, 2.1, -1.5, 1.6), 12)
    D.candle(s, (1.85, -2.45, .67)), D.glass(s, (1.98, -2.36, .67), .5)
    s.lamp((0, 0, 2.18), .3, 330)
    s.lamp((2.35, 1.5, 2.25), .19, 80)
    s.lamp((-1.4, 2.3, 2.3), .19, 80, shade='#6b1c18')
    s.lamp((-1.6, -2.1, 2.3), .19, 75, shade='#6b1c18')
    return s, (.055, .048, .08), 1.45


# ---------- Bar uni ----------

def bar():
    """Bar uni: un salón largo en un segundo piso, según el plano de Flavio. La mesa de juego está
    cerca de la esquina de los ventanales (-Y, la calle); la barra, enfrente (+Y), pegada a los
    baños. Paredes blancas, cielo raso negro con focos, losetas y neón."""
    s = Set('bar', .45)
    W = lambda ax, p=0, pa=None, c='#9a5a2a': M.wood(c, ax, p, paxis=pa)
    pine = '#c08a4a'
    wall = M.plain('#b9b3ad', .10, .9, 2.5, dirt=.45, edge=0)
    black, white = M.plain('#2a2628', .2, .4), M.plain('#e4e0d8', .08, .5, dirt=.35)
    X0, X1, Y0, Y1, H = -7.2, 4.7, -3.3, 5.8, 3.0
    BX, BY, WX, WY = -3.7, 3.7, 1.6, 3.4  # esquina de los baños y del muro macizo
    here = V((0, .5, 1.5))
    panel(s, 'piso', M.ceramic('#b4aa9c', .52), (X0, Y0, 0), (X1 - X0, 0, 0), (0, Y1 - Y0, 0), here, 24)
    panel(s, 'techo', M.ceramic('#1e1a1d', 1.13, '#0b090a', .8, .05), (X0, Y0, H), (X1 - X0, 0, 0), (0, Y1 - Y0, 0), here, 24)
    s.proxy(lambda bm: [lathe(bm, [(0, .74), (.9, .74), (.9, .69), (.2, .69), (.1, .4), (.3, .05), (0, .05)], seg=32)])
    for a, b in (((X1, Y0), (X1, WY)), ((WX, WY), (X1, WY)), ((WX, WY), (WX, Y1)), ((BX, Y1), (WX, Y1)), ((BX, BY), (BX, Y1)), ((X0, BY), (BX, BY)), ((X0, Y0), (X0, BY))):
        a, b = V((*a, 0)), V((*b, 0))
        panel(s, 'pared', wall, a, b - a, (0, 0, H), here, 12)
        mid, along = (a + b) / 2, (b - a)
        s.slab(black, mid + V((0, 0, .07)), (abs(along.x) + .05, abs(along.y) + .05, .14), cuts=6, bevel=0)
    for x, y in ((-6.5, 2.6), (-4.9, 2.6), (-4.7, .3), (-4.7, -2.0), (-2.9, 1.9), (-2.9, -.4), (-2.4, -2.5), (-1.2, 3.3), (.8, 2.3), (1.2, 3.2), (3.35, 2.0), (3.35, -.4), (3.5, -2.4), (.6, -2.7)):
        D.downlight(s, (x, y, 2.985), 46)
    s.light('SPOT', (0, 0, 2.9), '#ffe2bc', 150, size=.08, aim=(0, 0, 0), spot=95, blend=.8)
    s.glow(lambda bm: lathe(bm, [(.10, 2.975), (0, 2.975)], (0, 0, 0), 30), '#ffe6c4')

    # La barra, pegada a la pared de los baños. Se entra por el otro lado, junto al muro
    x0, x1, fy = BX, .62, 3.95
    mid, L = (x0 + x1) / 2, x1 - x0
    s.slab(W('x', .22, 'z', '#8a4a22'), (mid, fy + .05, .62), (L, .08, .76), dens=1.2, cuts=6)
    s.slab(M.plain('#5a4470', .2, .5), (mid, fy + .11, .13), (L, .05, .26), dens=1.2, cuts=6)
    s.slab(W('x', c=pine), (mid + .05, fy + .20, 1.09), (L + .12, .60, .075), bevel=.015, dens=1.4)
    s.slab(W('z', .2, 'y', '#a8672e'), (x1 - .03, fy + .28, .52), (.08, .5, 1.04), dens=1.1)
    s.slab(W('z', .2, 'x', '#b87a3a'), (x0 + .30, fy - .005, .54), (.50, .05, 1.0), dens=1.2)
    s.pic('placas', (x0 + .30, fy - .032, .58), .40, .74, '-y', 0, 3, off=.004)
    s.glow(lambda bm: tube(bm, [(x0 + .6, fy - .02, 1.005), (x1, fy - .02, 1.005)], .010, 8, 12), '#ff2a1a')
    s.glow(lambda bm: tube(bm, [(x0 + .1, fy + .07, .262), (x1, fy + .07, .262)], .008, 8, 12), '#a040ff', .8)
    s.light('AREA', (mid, fy - .16, .97), '#ff3418', 17, size=(L, .10), aim=(mid, fy + .2, .55))
    s.light('AREA', (mid, fy - .03, .24), '#8a2cff', 46, size=(L, .10), aim=(mid, fy - .7, -.12))
    s.light('AREA', (mid, fy - .25, .16), '#8a2cff', 28, size=(L, .16), aim=(mid, fy + .5, .12))
    nx = -1.15
    s.slab(M.plain('#120e10', .1, .4), (nx, fy - .03, .60), (2.50, .05, .66), bevel=.012, dens=1.2)
    s.neon('Bar Uni', (nx, fy - .075, .595), '-y', .63, '#ff5206', 'OLDENGL.TTF', 19, outline=None, thick=.0100)
    q = [V((nx + a * 1.2, fy - .07, .60 + b * .29)) for a, b in ((-1, -1), (1, -1), (1, 1), (-1, 1))]
    s.glow(lambda bm: [tube(bm, [a, b], .012, 10) for a, b in zip(q, q[1:] + q[:1])], '#ff7a10')
    for x in (-3.1, -2.62, .30):  # sin tapar el letrero
        s.stool((x, fy - .42), .74, .165, pine, x)
    top = 1.128
    D.laptop(s, (-1.9, fy + .26, top), 176)
    s.mesh('monitor', M.plain('#161518', .2, .4), lambda bm: [box(bm, (-2.75, fy + .30, 1.37), (.56, .04, .34), (6, 0, 0), bevel=.010), box(bm, (-2.75, fy + .33, 1.18), (.06, .04, .14), bevel=.004), box(bm, (-2.75, fy + .31, 1.135), (.22, .16, .014), bevel=.004)], 1.1)
    s.mesh('taper', M.plain('#c8504a', .2, .4), lambda bm: [box(bm, (-3.35, fy + .12, 1.175), (.30, .20, .09), bevel=.02, segs=3), box(bm, (-3.35, fy + .12, 1.23), (.32, .22, .022), bevel=.008)], 1)
    D.carboy(s, (-.15, fy + .18, top)), D.carboy(s, (.12, fy + .22, top), .85), D.tumbler(s, (-.38, fy + .06, top), .7), D.tumbler(s, (.36, fy + .04, top), .4), D.teapot(s, (-.95, fy + .14, top), '#b8206a', 20)
    D.napkins(s, (-1.4, fy + .10, top), 10)
    # Repisas de fierro con las teteras de colores, a lo ancho de la pared del fondo
    rx0, rx1, sy = -3.35, .55, Y1 - .19
    n = 17
    step = (rx1 - rx0 - .3) / (n - 1)
    for i in range(5):
        s.slab(M.plain('#8a7a6c', .3, .4), (rx0 + (rx1 - rx0) * i / 4, sy - .01, 1.92), (.035, .26, 1.62), dens=.8)
    for z in (1.32, 1.70, 2.08, 2.46, 2.72):
        s.slab(M.plain('#7a6c60', .3, .4), ((rx0 + rx1) / 2, sy, z), (rx1 - rx0, .27, .024), dens=1)
    for z, palette in {1.332: ('#c0207a', '#a81c8a', '#d03058', '#b8206a'), 1.712: ('#3a2f9a', '#1c1a22', '#1f7a3a', '#5a2f9a', '#2f9a4a')}.items():
        for i in range(n):
            D.teapot(s, (rx0 + .15 + step * i, sy - .01, z), palette[(i * 3 + int(z * 9)) % len(palette)], 25 * math.sin(i * 2.3), .95)
    for i in range(26):
        D.tumbler(s, (rx0 + .12 + .146 * i, sy - .02 + .03 * (i % 2), 2.092), 0)
    for i in range(12):
        s.bottle((rx0 + .22 + .31 * i, sy, 2.472), .22)
    s.light('AREA', (-1.4, Y1 - .45, 2.88), '#ffe0b8', 40, size=(3.6, .2), aim=(-1.4, Y1 - .1, 1.7))

    # El muro macizo: el cuadro con su foco, y la pizarra a la entrada de la barra
    s.pic('cuadro-raaa', (3.0, WY - .005, 1.92), 1.25, 1.25, '-y', 0, 3.4, (.05, M.plain('#17120f', .2, .4)), gain=1.1)
    s.light('SPOT', (3.0, 2.3, 2.9), '#fff0dc', 75, size=.05, aim=(3.0, WY, 1.88), spot=56, blend=.7)
    s.pic('pizarra-turbo', (WX - .005, 4.45, 1.70), .80, 1.11, '-x', 1, 2.4, (.045, W('z', c='#6a3a1a')))
    D.emergency_light(s, (4.25, WY, 2.6), '-y')

    # Los baños
    s.slab(M.plain('#34506a', .2, .45), (-4.45, BY - .02, 1.02), (.86, .05, 2.04), dens=1)
    for dx, z, lx, lz in ((-.47, 1.05, .08, 2.12), (.47, 1.05, .08, 2.12), (0, 2.09, 1.02, .08)):
        s.slab(white, (-4.45 + dx, BY - .03, z), (lx, .08, lz), dens=.8)
    s.mesh('manija', M.plain('#c8b070', .2, .3), lambda bm: [ell(bm, (-4.12, BY - .075, 1.02), .028, seg=12, rings=8)], 1)
    s.neon('Baños', (-4.45, BY - .05, 2.42), '-y', .24, '#38c8ff', power=8)
    s.pic('afiche-chullo', (-5.75, BY - .005, 1.75), .60, .82, '-y', -2, 2)
    D.drum(s, (-5.55, 3.2, 0)), D.teapot(s, (-5.60, 3.22, .875), '#1f7a3a', 200), D.tumbler(s, (-5.42, 3.08, .875), .6)

    # Las gradas por donde se sube quedan tras un tabique: solo se ve su baranda y la salida
    px = -5.85
    s.slab(wall, (px, (Y0 + 1.3) / 2, H / 2), (.14, 1.3 - Y0, H), cuts=8, bevel=0)
    s.slab(black, (px + .08, (Y0 + 1.3) / 2, .07), (.03, 1.3 - Y0, .14), cuts=6, bevel=0)
    s.mesh('baranda', black, lambda bm: [tube(bm, [(px - .05, 1.42, 1.0), (X0 + .1, 1.42, 1.0)], .022, 10, 6), tube(bm, [(px - .05, 1.42, .55), (X0 + .1, 1.42, .55)], .012, 8, 6)] + [tube(bm, [(x, 1.42, 0), (x, 1.42, 1.0)], .014, 8, 3) for x in (px - .05, -6.5)], .8)
    s.slab(M.plain('#123a22', .1, .5), (X0 + .05, 2.35, 2.35), (.05, .74, .26), bevel=.01)
    s.neon('SALIDA', (X0 + .10, 2.35, 2.35), '+x', .15, '#3dff8a', power=4, thick=.007)
    s.pic('pizarra-quispe', (px + .075, -1.55, 1.85), 1.25, .78, '+x', -1, 2.2, (.045, W('x', c='#6a3a1a')))
    s.pic('afiche-guitarra', (px + .075, .55, 1.72), .52, .92, '+x', 1, 2)
    s.pic('reglas', (px + .075, -2.72, 1.75), .50, .68, '+x', 2, 2, (.04, W('z', c='#6a3a1a')))

    # Derecha: la tele con el partido y las dos mesas largas con sus bancas sin espaldar
    s.slab(M.plain('#141216', .2, .4), (X1 - .05, .80, 2.12), (.06, 1.56, .92), bevel=.012, dens=1)
    s.pic('tele', (X1 - .085, .80, 2.12), 1.46, .84, '-x', 0, 1.8, emit=.9, off=.006)
    s.pic('afiche-machupicchu', (X1 - .005, -1.55, 1.85), .62, .93, '-x', 1, 2)
    s.pic('bandera', (X1 - .005, 2.65, 2.05), .66, .44, '-x', -1, 2)
    s.light('AREA', (X1 - .3, .80, 2.1), '#8affa0', 14, size=(1.2, .7), aim=(0, .80, 1))
    for y in (1.95, -.40):
        D.long_table(s, (3.35, y, 0))
        for x in (2.70, 4.02):
            D.bench(s, (x, y, 0))
    D.carboy(s, (3.32, 2.10, .74), .7), D.plate(s, (3.45, 1.66, .74), k=.9), D.carboy(s, (3.40, -.30, .74), .3)
    for x, y, f in ((3.16, 2.34, .6), (3.55, 2.30, .3), (3.14, 1.86, .8), (3.56, -.02, .5), (3.18, -.62, .7), (3.52, -.72, 0)):
        D.tumbler(s, (x, y, .74), f)
    D.backpack(s, (2.70, 2.50, .47), -70, '#7a2f3a')

    # Las otras mesas, con sus sillas a medio acomodar. A menos de 2.5 del centro no va nada: ahí
    # cae de espaldas quien queda fuera
    rnd = random.Random(21)
    for (x, y), chairs, fill in (((-2.95, 1.75), 4, .55), ((1.35, 2.75), 3, .35), ((-3.35, -.70), 4, .75), ((-4.75, .55), 3, 0), ((-4.65, -2.10), 3, .9)):
        D.round_table(s, (x, y, 0))
        turn = rnd.uniform(.3, 1.1)
        for i in range(chairs):
            a = turn + TAU * i / chairs + rnd.uniform(-.12, .12)
            r = .62 + rnd.uniform(-.03, .14)
            D.chair(s, (x + r * math.cos(a), y + r * math.sin(a), 0), math.degrees(a) - 90 + rnd.uniform(-9, 9))
        if fill:
            D.carboy(s, (x + rnd.uniform(-.06, .06), y + rnd.uniform(-.06, .06), .74), fill)
        for i in range(chairs):
            a = turn + TAU * (i + .3) / chairs
            D.tumbler(s, (x + .27 * math.cos(a), y + .27 * math.sin(a), .74), rnd.choice((0, .3, .6, .8)))
    D.napkins(s, (-4.72, .60, .74), 30), D.plate(s, (-3.52, -.52, .74), k=.8)
    s.slab(M.plain('#aeb4ae', .1, .8), (-1.75, -2.35, 1.5), (.26, .26, 3), cuts=4, bevel=0)

    # Los ventanales: casi toda la pared, de marcos blancos y con la mitad de abajo dividida
    out = Y0 - .12
    s.slab(wall, ((X0 + X1) / 2, out, .16), (X1 - X0, .24, .32), cuts=10, bevel=0)
    s.slab(wall, ((X0 + X1) / 2, out, 2.87), (X1 - X0, .24, .26), cuts=10, bevel=0)
    s.slab(white, ((X0 + X1) / 2, Y0 + .03, .335), (X1 - X0, .34, .035), cuts=10, bevel=0, dens=1.2)
    spans = ((X0 + .25, px - .1), (px + .12, -2.62), (-2.34, .92), (1.20, X1 - .22))
    edges = [X0, *[e for sp in spans for e in sp], X1]
    for a, b in zip(edges[::2], edges[1::2]):
        s.slab(wall, ((a + b) / 2, out, 1.5), (b - a, .24, 2.5), cuts=5, bevel=0)
    for a, b in spans:
        n, w = max(1, round((b - a) / 1.1)), b - a
        for i in range(n + 1):
            s.slab(white, (a + w * i / n, out, 1.54), (.055, .07, 2.42), bevel=.006, dens=.9)
        for z in (.345, .72, 1.12, 2.73):
            s.slab(white, ((a + b) / 2, out, z), (w, .07, .055), bevel=.006, dens=.9)
        for i in range(n):
            s.pane((a + w * (i + .5) / n, out, 1.54), w / n - .05, 2.36)
        s.light('AREA', ((a + b) / 2, Y0 + .1, 1.6), '#7a8cff', 11, size=(w, 2), aim=((a + b) / 2, 0, .9))
    s.neon('ABIERTO', (3.0, Y0 - .02, 2.28), '+y', .24, '#ff2f5a', power=8, outline='#38c8ff')
    # La mesa alta corrida, con vista a la calle
    s.slab(W('x', c=pine), (-1.15, Y0 + .32, 1.04), (5.6, .46, .06), bevel=.012, dens=1.3)
    for x in (-3.8, -1.95, -.35, 1.5):
        s.slab(black, (x, Y0 + .30, .51), (.05, .36, 1.0), dens=.7)
    for x in (-3.3, -2.5, -.85, .05, .95):
        s.stool((x, Y0 + .58), .74, .165, pine, x)
    D.carboy(s, (-2.85, Y0 + .28, 1.07), .6), D.tumbler(s, (-2.55, Y0 + .36, 1.07), .5), D.tumbler(s, (-3.15, Y0 + .38, 1.07), .8), D.teapot(s, (.45, Y0 + .30, 1.07), '#3a2f9a', 40), D.tumbler(s, (.72, Y0 + .38, 1.07), .3), D.tumbler(s, (-.9, Y0 + .36, 1.07), 0)

    # El futbolín, en la esquina de la calle
    gx, gy = 3.45, -2.35
    s.slab(W('x', c='#8a4a20'), (gx, gy, .78), (1.25, .74, .24), bevel=.02, dens=1.1)
    s.slab(M.plain('#2f7a35', .25), (gx, gy, .905), (1.10, .60, .012), bevel=0)
    for a in (-1, 1):
        for b in (-1, 1):
            s.slab(W('z', c='#5a2f16'), (gx + a * .52, gy + b * .28, .33), (.09, .09, .66), dens=.6)
    for i in range(6):
        x = gx - .45 + .18 * i
        s.mesh('barra', M.plain('#b8b4b0', .2, .2), lambda bm, x=x: tube(bm, [(x, gy - .52, .96), (x, gy + .52, .96)], .01, 6, 9), .6)
        s.mesh('jugadores', M.plain('#c22a24' if i % 2 else '#2f5d9e', .15, .4), lambda bm, x=x, i=i: [box(bm, (x, gy + d, .945), (.025, .045, .1), bevel=.008, segs=1) for d in (-.18, 0, .18)] + [ell(bm, (x, gy + (.54 if i % 2 else -.54), .96), .024, seg=8, rings=6)], .8)
    D.speaker(s, (4.36, 3.02, 0), '-y')
    s.crate((-5.45, -3.0, 0), 8), s.crate((-5.42, -3.02, .255), -6, '#b98a25'), s.crate((1.30, 3.12, 0), 84, '#a81f1c', .6)
    D.litter(s, (-2.0, 1.6, 1.3, 1.8), 9), D.litter(s, (-1.6, 1.6, -2.2, -1.5), 9)

    street(s, -3.35, -14.0)
    # Más textura cerca de la mesa, que es desde donde se mira
    for ob in s.obs:
        at = ob.data.attributes['part'].data
        for p in ob.data.polygons:
            r = p.center.xy.length
            if r > 3.5 and p.center.y > Y0 - .5:
                at[p.index].value = max(20, round(at[p.index].value * (.75 if r < 5.5 else .6)))
    return s, (.075, .066, .072), 1.25


def street(s, z, far):
    """La calle peatonal vista desde un segundo piso, al anochecer. z: el suelo; far: las fachadas."""
    rnd = random.Random(5)
    pave = M.ceramic('#8a8078', 1.0, '#5a524c', .9, .12)
    panel(s, 'calle', pave, (-19, far - 1, z), (36, 0, 0), (0, -far - 2.4, 0), V((0, -8, 5)), 10, .16)
    # De derecha a izquierda, mirando desde el bar
    x = -17.6
    for name, w, floors, slab in (('ocre', 7, 3, '#6a5430'), ('blanca', 7, 2, '#7a2a26'), ('celeste', 9, 4, '#24427a'), ('adobe', 8, 3, '#5a2a18'), ('verde', 8, 2, '#2a4a3a')):
        cx, h = x + w / 2, floors * 3
        y = far + rnd.uniform(-.25, .25)
        s.pic(f'fachada-{name}', (cx, y, z + h / 2), w, h, '+y', 0, .36, emit=.62, off=.02)
        s.slab(M.plain(slab, .2, .8), (cx, y - 1.0, z + h / 2), (w, 1.4, h), bevel=0, dens=.1)
        s.slab(M.plain(slab, .2, .8), (cx, y - .5, z + h + .1), (w + .2, 2.4, .22), bevel=0, dens=.3)
        for f in range(1, floors):  # losas que sobresalen y balcones con su reja
            s.slab(M.plain(slab, .2, .8), (cx, y + .22, z + 3 * f), (w, .5, .14), bevel=0, dens=.3)
        if name in ('celeste', 'adobe'):
            f = floors - 1
            s.mesh('reja', M.plain('#1f2a44', .2, .6), lambda bm: [tube(bm, [(cx + sx, y + .62, z + 3 * f + q), (cx - sx, y + .62, z + 3 * f + q)], .025, 5, 2) for sx in (w / 2 - .1,) for q in (.12, .95)]
                   + [tube(bm, [(cx - w / 2 + .1 + (w - .2) * i / 30, y + .62, z + 3 * f + .1), (cx - w / 2 + .1 + (w - .2) * i / 30, y + .62, z + 3 * f + .95)], .014, 4, 2) for i in range(31)], .4)
        x += w
    # Tanques y antenas en los techos
    s.mesh('tanques', M.plain('#1c1c22', .2, .5), lambda bm: [lathe(bm, [(0, h), (.5, h), (.55, h + .1), (.55, h + 1.0), (.3, h + 1.25), (0, h + 1.3)], (a, far - .6, 0), 18) for a, h in ((-7, z + 6.2), (9.8, z + 9.2), (-14, z + 9.2))], .2)
    # Jardineras amarillas con pasto, y sus árboles
    for x0, x1 in ((-14, -8.6), (-6.6, -.6), (1.6, 7.4), (9.2, 14)):
        cx, w = (x0 + x1) / 2, x1 - x0
        s.slab(M.plain('#d8a02c', .3, .8), (cx, -8.2, z + .22), (w, 2.4, .44), bevel=.04, dens=.3)
        s.slab(M.grass('#33521f', '#5f7a28'), (cx, -8.2, z + .44), (w - .4, 2.0, .08), bevel=0, dens=.3)
        for _ in range(2):
            D.agave(s, (rnd.uniform(x0 + .5, x1 - .5), -8.2 + rnd.uniform(-.7, .7), z + .46), rnd.uniform(1.1, 1.7), '#4a7a3a')
    for x, y, k in ((-11.6, -8.2, 1.05), (-4.6, -8.3, 1.0), (3.2, -8.1, 1.15), (6.9, -8.4, .9), (12.2, -8.2, 1.1)):
        D.street_tree(s, (x, y, z + .4), k)
    # Postes de luz y su maraña de cables
    lamps = [(-8.0, -6.4), (.6, -6.4), (8.6, -6.4)]
    for x, y in lamps:
        s.mesh('poste_luz', M.plain('#7a7670', .2, .8), lambda bm: [tube(bm, [(x, y, z), (x, y, z + 7.4)], [.13, .08], 10, 2), tube(bm, [(x, y, z + 6.0), (x, y - .7, z + 6.35), (x, y - 1.2, z + 6.3)], .035, 8, 8)], .3)
        s.glow(lambda bm: ell(bm, (x, y - 1.25, z + 6.24), (.13, .22, .06), seg=12, rings=8), '#ffc878')
        s.light('POINT', (x, y - 1.3, z + 5.9), '#ffb060', 420, size=.15)
    ends = [(-19, -6.4), *lamps, (17, -6.4)]
    s.mesh('cables', M.plain('#121218', .1), lambda bm: [tube(bm, [V((*a, z + 7.2 - .22 * k)).lerp(V((*b, z + 7.2 - .22 * k)), i / 10) - V((0, 0, (.5 + .13 * k) * 4 * (i / 10) * (1 - i / 10))) for i in range(11)], .016, 4) for a, b in zip(ends, ends[1:]) for k in range(4)]
           + [tube(bm, [(x, y, z + 7.0), (x + dx, far, z + 5.2)], .014, 4, 2) for x, y in lamps for dx in (-3, 2.4)], .3)
    # Luz del cielo ya oscuro: viene por encima del techo del bar y no entra por los ventanales
    sun = s.light('SUN', (0, 0, 10), '#8a9cff', 1.5, aim=V((3, -8, 5)))
    sun.data.angle = .4
    bm = bmesh.new()
    bmesh.ops.create_uvsphere(bm, u_segments=48, v_segments=40, radius=60)
    bmesh.ops.delete(bm, geom=[v for v in bm.verts if v.co.z < -9 or v.co.y > -5], context='VERTS')
    sky = from_bm('cielo', bm)
    sky.data.flip_normals()
    stops = [(-.2, '#e08a5a'), (.05, '#d87a62'), (.16, '#8a5a86'), (.32, '#3f4486'), (.6, '#1c2352'), (1, '#141838')]

    def sky_c(co, n):
        q = co.normalized().z
        for (a, ca), (b, cb) in zip(stops, stops[1:]):
            if q <= b:
                return mix(hexc(ca), hexc(cb), max(0, (q - a) / (b - a)))
        return hexc(stops[-1][1])
    paint(sky, sky_c)
    s.sky.append(sky)


# ---------- Valle andino ----------

def andino():
    """Casa de campo del Valle Sagrado al atardecer: adobe sobre zócalo de piedra y techos de teja.
    La casa va a la izquierda (-X) con su montaña pegada detrás; hacia el otro lado baja la pampa
    de cultivos, y las cordilleras quedan lejísimos."""
    s = Set('andino', .55)
    rnd, d = s.rnd, math.radians
    away = lambda x, y: smooth(.15, .70, -x / max(math.hypot(x, y), 1e-6))  # 1 hacia la montaña, 0 hacia la pampa

    def height(x, y):
        """Jardín plano. La pampa baja un poco y vuelve a subir a lo lejos, para que se vea entera."""
        r = math.hypot(x, y)
        h = away(x, y)
        return .02 * fbm(V((x, y, 0)), .8) + (1.7 * smooth(15, 48, r) - .75 * smooth(8, 13, r)) * (1 - h) + .10 * max(0, r - 10) * h

    def ground(bm):
        rr = [0, .8, 1.6, 2.4, 3.2, 4, 5, 6, 7, 8, 9, 10, 11.5, 13, 15, 17, 19, 23, 28, 34, 41, 50]
        seg, rows = 72, []
        for r in rr:
            rows.append([bm.verts.new((r * math.cos(t), r * math.sin(t), height(r * math.cos(t), r * math.sin(t)))) for t in (TAU * i / seg for i in range(seg))] if r else [bm.verts.new((0, 0, 0))])
        for A, B in zip(rows, rows[1:]):
            for i in range(seg):
                j = (i + 1) % seg
                bm.faces.new((A[0], B[i], B[j]) if len(A) == 1 else (A[i], B[i], B[j], A[j]))
    ob = s.mesh('suelo', M.grass('#46602a', '#7a8434', '#a09a48'), ground, .42)
    at = ob.data.attributes['part'].data
    for p in ob.data.polygons:
        r = p.center.xy.length
        at[p.index].value = 100 if r < 3.5 else 70 if r < 6 else 40 if r < 9.5 else 18 if r < 18 else 7
    s.proxy(lambda bm: lathe(bm, [(0, .74), (.9, .74), (.9, .69), (.2, .69), (.1, .4), (.3, .05), (0, .05)], seg=32))

    # Lajas: el ruedo de la mesa y la vereda que bordea la casa
    def slabs(spots):
        def fn(bm):
            for i, (x, y, k) in enumerate(spots):
                vs = lathe(bm, [(0, .05), (k * .86, .049), (k * .95, .044), (k, .03), (k, -.05)], (0, 0, 0), 12)
                for v in vs:
                    q = 1 + .10 * noise.noise(V((v.co.x * 7, v.co.y * 7, i)))
                    v.co.x, v.co.y = v.co.x * q, v.co.y * q
                bmesh.ops.transform(bm, verts=vs, matrix=Matrix.Translation((x, y, 0)) @ Matrix.Rotation(rnd.random() * 6, 4, 'Z') @ Matrix.Diagonal((1.15, .9, 1, 1)))
        return fn
    ring_ = [(r * math.cos(i * 2.4), r * math.sin(i * 2.4), rnd.uniform(.2, .3)) for i, r in ((i, .341 * math.sqrt(i + .3)) for i in range(44))]
    s.mesh('lajas', M.stone('#94806a', 6), slabs(ring_), 1.3)
    walk = [(x + rnd.uniform(-.05, .05), -4.6 + .46 * j + rnd.uniform(-.05, .05), rnd.uniform(.22, .28)) for j in range(17) for x in (-3.98, -3.52, -3.06)]
    walk += [(-3.9 + .46 * i + rnd.uniform(-.05, .05), y + rnd.uniform(-.05, .05), rnd.uniform(.22, .28)) for i in range(1, 12) for y in (2.72, 3.12)]
    s.mesh('vereda', M.stone('#a86a54', 6), slabs(walk), .9)

    # ---------- La casa ----------
    adobe = M.plaster('#98563c', '#6a3424', brick='#b87850')
    Wd = lambda ax='z', c='#5a2c1a': M.wood(c, ax)
    log = '#a87a44'
    stone = M.stone('#a48a74', 6)

    def boulders(a, b, rows=2, r=.175, mat=stone, dens=.8, lift=0.0):
        """Zócalo o pirca de piedras redondas entre dos puntos."""
        a, b = V((*a, 0)), V((*b, 0))
        L, t = (b - a).length, (b - a).normalized()
        ang = math.atan2(t.y, t.x)

        def fn(bm):
            for row in range(rows):
                x = -(row % 2) * r * .8
                while x < L:
                    w = r * rnd.uniform(.85, 1.35)
                    q = a + t * min(max(x + w, w * .4), L - w * .4)
                    vs = ell(bm, (0, 0, 0), (w * 1.12, r * .62, r * rnd.uniform(1.0, 1.2)), seg=11, rings=7)
                    bmesh.ops.transform(bm, verts=vs, matrix=Matrix.Translation(q + V((0, 0, lift + r * .8 + row * r * 1.55))) @ Matrix.Rotation(ang + rnd.uniform(-.1, .1), 4, 'Z') @ Matrix.Rotation(rnd.uniform(-.2, .2), 4, 'Y'))
                    x += w * 1.9
        ob = s.mesh('piedras', mat, fn, dens)
        displace(ob, lambda co, n: r * .22 * fbm(co, 6))

    def tiles(a, b, up, rows, dens=.8):
        """Techo de teja: del alero a-b hacia arriba por `up`. Cada columna es media caña, y cada
        teja levanta su borde sobre la de abajo."""
        a, b, up = V(a), V(b), V(up)
        L = (b - a).length
        t, n = (b - a).normalized(), round(L / .20)
        nor = t.cross(up).normalized()
        nor = nor if nor.z > 0 else -nor
        w = L / n

        def fn(bm):
            for i in range(n):
                o = a + t * w * (i + .5)
                wob = rnd.uniform(-.012, .012)
                for k in range(rows):
                    A, B = [], []
                    for j in range(6):
                        q = math.pi * j / 5
                        side, hgt = t * (math.cos(q) * w * .54), nor * (math.sin(q) * w * .40)
                        A.append(bm.verts.new(o + up * (k / rows) + side + hgt + nor * (.034 + wob)))
                        B.append(bm.verts.new(o + up * ((k + 1.06) / rows) + side * .9 + hgt * .9 + nor * .004))
                    for j in range(5):
                        bm.faces.new((A[j], A[j + 1], B[j + 1], B[j]))
                    bm.faces.new([bm.verts.new(v.co) for v in A])
        ob = s.mesh('teja', M.plain('#c0603a', .42, .85, 4, edge=.2), fn, dens)
        faces = ob.data.polygons  # por teja: 5 tiras de caña y la tapa del borde, hacia el alero
        for i in range(0, len(faces), 6):
            if faces[i + 2].normal.dot(nor) < 0:
                [faces[i + j].flip() for j in range(5)]
            if faces[i + 5].normal.dot(up) > 0:
                faces[i + 5].flip()
        s.mesh('entablado', Wd('x', '#7a4a28'), lambda bm: (lambda q: bmesh.ops.solidify(bm, geom=[bm.faces.new([bm.verts.new(v) for v in q])], thickness=.05))([a - nor * .01, b - nor * .01, b + up - nor * .01, a + up - nor * .01]), .5)

    def ridge(a, b, r=.10):
        a, b = V(a), V(b)
        n = round((b - a).length / .34)
        s.mesh('cumbrera', M.plain('#c0603a', .42, .85, 4), lambda bm: [tube(bm, [a.lerp(b, i / n), a.lerp(b, (i + 1.1) / n)], [r, r * .86], 10, 2) for i in range(n)], .7)

    def on_wall(c, face):
        """Marco de una pieza apoyada en la pared: x a lo largo, -y hacia afuera."""
        return D.at(c, face)

    def window(c, face, w, h, cols=3, rows=3, lit=True, beam=True):
        m = on_wall(c, face)
        D.piece(s, 'ventana', Wd(c='#6a2e1c'), lambda bm: [box(bm, (sx * w / 2, -.04, 0), (.07, .11, h + .07), bevel=.008) for sx in (-1, 1)] + [box(bm, (0, -.04, sz * h / 2), (w + .07, .11, .07), bevel=.008) for sz in (-1, 1)]
                + [box(bm, (w * (i / cols - .5), -.03, 0), (.032, .06, h), bevel=0) for i in range(1, cols)] + [box(bm, (0, -.03, h * (j / rows - .5)), (w, .06, .032), bevel=0) for j in range(1, rows)], m, .9)
        if beam:
            D.piece(s, 'dintel', Wd('x', log), lambda bm: box(bm, (0, -.03, h / 2 + .13), (w + .46, .12, .13), bevel=.02), m, .9)
        if lit:
            s.glow(lambda bm: (box(bm, (0, -.006, 0), (w, .012, h)), bmesh.ops.transform(bm, verts=bm.verts, matrix=m)), '#ff9a30', .30)
            s.light('AREA', m @ V((0, -.35, 0)), '#ffa040', 13, size=.7, aim=m @ V((0, -3, -.8)))
        else:
            D.piece(s, 'vidrio_oscuro', M.plain('#2c3040', .3, .2, 3, dirt=.2, edge=0), lambda bm: box(bm, (0, -.006, 0), (w, .012, h)), m, .8)

    def door(c, face, w=.92, h=2.0, color='#8a3c1e'):
        m = on_wall(c, face)
        D.piece(s, 'puerta', Wd(c=color), lambda bm: [box(bm, (w * ((i + .5) / 5 - .5), -.03, h / 2), (w / 5 - .012, .05, h), bevel=.006) for i in range(5)], m, 1)
        D.piece(s, 'marco', Wd(), lambda bm: [box(bm, (sx * (w / 2 + .05), -.05, h / 2), (.10, .13, h), bevel=.01) for sx in (-1, 1)], m, .9)
        D.piece(s, 'dintel', Wd('x', log), lambda bm: box(bm, (0, -.05, h + .08), (w + .5, .15, .16), bevel=.02), m, .9)
        D.piece(s, 'aldaba', M.plain('#c8a050', .2, .3), lambda bm: [ring(bm, (w * .34, -.075, 1.02), .045, .009, (0, 1, 0), 16, 6)], m, 1)

    def block(x0, x1, y0, y1, h, dens=.8):
        def fn(bm):
            box(bm, ((x0 + x1) / 2, (y0 + y1) / 2, h / 2 - .3), (x1 - x0, y1 - y0, h + .6))
            bmesh.ops.subdivide_edges(bm, edges=bm.edges[:], cuts=6, use_grid_fill=True)
        s.mesh('adobe', adobe, fn, dens)

    def gable(x, y0, y1, z, top, face):
        """Triángulo del mojinete, en la pared que mira a ±X."""
        s.mesh('mojinete', adobe, lambda bm: bmesh.ops.solidify(bm, geom=[bm.faces.new([bm.verts.new(q) for q in ((x, y0, z), (x, y1, z), (x, (y0 + y1) / 2, top))])], thickness=.12 * face), .8)

    FX = -4.3
    # Cuerpo de adelante, bajo, con un agua que baja hacia el jardín
    block(-7.1, FX, -4.4, 3.4, 2.62)
    tiles((-3.55, -4.85, 2.36), (-3.55, 3.05, 2.36), (-3.6, 0, 1.42), 11)
    s.mesh('mojinete', adobe, lambda bm: bmesh.ops.solidify(bm, geom=[bm.faces.new([bm.verts.new(q) for q in ((FX, -4.38, 2.5), (-7.1, -4.38, 2.5), (-7.1, -4.38, 3.7), (FX, -4.38, 2.62))])], thickness=.12), .7)
    s.mesh('vigas', Wd('x', log), lambda bm: [tube(bm, [(-4.5, y, 2.60), (-3.50, y, 2.215)], .055, 9, 2) for y in (-4.3 + .78 * i for i in range(10))], .8)
    # Cuerpo de atrás, de dos pisos
    block(-10.6, -7.1, .9, 5.6, 5.3, .6)
    tiles((-6.45, .4, 5.12), (-6.45, 6.1, 5.12), (-2.4, 0, 1.15), 8, .6)
    tiles((-11.25, 6.1, 5.12), (-11.25, .4, 5.12), (2.4, 0, 1.15), 6, .25)
    ridge((-8.85, .35, 6.30), (-8.85, 6.15, 6.30))
    for y in (.9, 5.6):
        s.mesh('mojinete', adobe, lambda bm: bmesh.ops.solidify(bm, geom=[bm.faces.new([bm.verts.new(q) for q in ((-10.6, y, 5.28), (-7.1, y, 5.28), (-8.85, y, 6.2))])], thickness=.1), .5)
    s.mesh('vigas', Wd('x', log), lambda bm: [tube(bm, [(-7.2, y, 5.32), (-6.42, y, 4.97)], .05, 8, 2) for y in (.7 + .95 * i for i in range(6))], .6)
    # Detrás de lo bajo, la otra agua del techo
    tiles((-10.4, .9, 2.55), (-10.4, -4.85, 2.55), (3.3, 0, 1.23), 5, .25), ridge((-7.13, -4.9, 3.84), (-7.13, .85, 3.84)), block(-10.0, -7.1, -4.4, .9, 2.6, .3)
    for y, lit in ((1.75, True), (3.1, False)):
        window((-7.1, y, 4.50), '+x', .95, .72, 3, 2, lit, False)
    # Ala que cierra el jardín por el fondo, con el mojinete mirando a la pampa
    block(-7.1, -1.9, 3.4, 6.9, 2.75)
    tiles((-7.0, 2.72, 2.50), (-1.30, 2.72, 2.50), (0, 2.43, 1.42), 8)
    tiles((-1.30, 7.58, 2.50), (-7.0, 7.58, 2.50), (0, -2.43, 1.42), 6, .3)
    ridge((-1.25, 5.15, 3.95), (-7.0, 5.15, 3.95))
    gable(-1.95, 3.4, 6.9, 2.7, 3.82, 1)
    s.mesh('vigas', Wd('y', log), lambda bm: [tube(bm, [(x, 3.5, 2.78), (x, 2.66, 2.33)], .055, 9, 2) for x in (-4.0 + .52 * i for i in range(6))] + [tube(bm, [(-1.36, 5.15 + sy * 2.4, 2.47), (-1.36, 5.15, 3.86)], .06, 8, 2) for sy in (-1, 1)], .8)
    # Zócalos
    for a, b in (((FX, -4.4), (FX, 3.4)), ((FX, 3.4), (-1.9, 3.4)), ((-1.9, 3.4), (-1.9, 6.9)), ((-7.1, -4.4), (FX, -4.4))):
        boulders(a, b)
    # Puertas y ventanas
    door((FX, .55, .05), '+x')
    window((FX, 2.15, 1.45), '+x', 1.15, 1.05)
    window((FX, -1.15, 1.45), '+x', 1.25, 1.05)
    window((FX, -3.15, 1.45), '+x', 1.0, 1.05, lit=False)
    window((-3.05, 3.4, 1.45), '-y', 1.25, 1.05)
    window((-1.9, 4.35, 1.45), '+x', .9, 1.05, lit=False)
    door((-1.9, 5.75, .05), '+x', 1.2, 2.05, '#6a2e1c')
    # Porche de troncos
    posts_ = [(.65, 4.7), (.65, 7.0)]
    s.mesh('porche', Wd('z', log), lambda bm: [tube(bm, [(x, y, 0), (x, y, 2.25)], [.075, .065], 10, 3) for x, y in posts_] + [tube(bm, [(.65, 4.4, 2.30), (.65, 7.3, 2.30)], .07, 9, 2)] + [tube(bm, [(-1.95, y, 2.52), (.95, y, 2.34)], .05, 8, 2) for y in (4.6, 5.2, 5.85, 6.5, 7.1)], .8)
    tiles((1.0, 4.35, 2.36), (1.0, 7.35, 2.36), (-2.4, 0, .22), 7, .6)

    def lantern(c, k=1.0, power=16):
        x, y, z = c
        s.mesh('farol', M.plain('#1a1614', .3, .4), lambda bm: [lathe(bm, [(0, z + .17 * k), (.03 * k, z + .16 * k), (.09 * k, z + .1 * k), (.085 * k, z + .09 * k), (0, z + .09 * k)], (x, y, 0), 6), lathe(bm, [(0, z - .12 * k), (.06 * k, z - .12 * k), (.065 * k, z - .1 * k), (0, z - .1 * k)], (x, y, 0), 6)] + [tube(bm, [(x + .062 * k * math.cos(t), y + .062 * k * math.sin(t), z - .11 * k), (x + .08 * k * math.cos(t), y + .08 * k * math.sin(t), z + .1 * k)], .006 * k, 4, 2) for t in (TAU * i / 6 for i in range(6))])
        s.bulb((x, y, z - .01), .042 * k, '#ffb850', power)
    # El palo con plástico rojo, junto a la puerta: aquí hay chicha
    D.chicha_flag(s, D.at((FX, 1.28, 1.60), '+x'))
    # Banca con su manto, tinajas, sombrero, choclos y ajíes secándose
    m = D.at((FX, -1.15, 0), '+x')
    D.piece(s, 'banca', M.wood('#6b4426', 'x'), lambda bm: [box(bm, (0, -.50, .42), (1.15, .30, .06), bevel=.012)] + [box(bm, (a, -.50, .21), (.08, .26, .42), bevel=.01) for a in (-.45, .45)], m)
    D.rug(s, 'manto-chumpi', tuple(m @ V((0, -.50, .445))), .70, .30, 90)
    D.pot(s, (-3.85, 1.42, .04), 1.1), D.pot(s, (-3.95, -2.25, .04), .95), D.pot(s, (-2.05, 3.0, .04), .85, '#7a3a20')
    D.hat(s, (FX + .03, -.18, 1.75), '+x', tilt=6)
    for i, (y, kind) in enumerate(((-2.12, 'choclo'), (-2.28, 'aji'), (3.02, 'ajo'), (2.95, 'aji'), (-4.0, 'choclo'))):
        D.ristra(s, (FX + .13, y, 2.02), 18, kind)
    top = 3.95 + .10
    for x, turn in ((-3.0, 8), (-3.4, -8)):
        D.torito(s, D.at((x, 5.15, top), turn, k=1.5))
    s.mesh('cruz', M.wood('#3a2012', 'z'), lambda bm: [box(bm, (-3.2, 5.15, top + .22), (.045, .045, .56), bevel=.006), box(bm, (-3.2, 5.15, top + .32), (.28, .045, .045), bevel=.006)])
    for c, k in (((-3.72, -.10, .04), 1.0), ((-3.6, -3.9, .04), 1.2), ((-3.75, 2.98, .04), .95), ((-1.35, 3.75, 0), 1.25)):
        s.plant(c, k, n=20)

    # ---------- El jardín ----------
    def bush(c, k, leaf, flower=None, dens=.7):
        x, y, z = c
        def fn(bm):
            for _ in range(14):
                ell(bm, (x + rnd.gauss(0, .16 * k), y + rnd.gauss(0, .16 * k), z + rnd.uniform(.06, .40) * k), k * rnd.uniform(.10, .19), seg=12, rings=8)
        ob = s.mesh('mata', D.leafy(leaf), fn, dens)
        displace(ob, lambda co, n: .05 * k * fbm(co, 9) + .035 * k * fbm(co, 34))
        if flower:
            s.mesh('flores', M.plain(flower, .25, .6, dirt=.2), lambda bm: [ell(bm, (x + math.cos(t) * k * rnd.uniform(.12, .34), y + math.sin(t) * k * rnd.uniform(.12, .34), z + k * rnd.uniform(.25, .58)), (.036, .036, .02), (rnd.uniform(-60, 60), rnd.uniform(-60, 60), 0), 8, 6) for t in (rnd.random() * TAU for _ in range(22))], 1)
    # Pirca baja que separa el jardín de la chacra, con un paso al medio
    pirca = [(7.4 * math.cos(d(a)), 7.4 * math.sin(d(a))) for a in range(-104, 73, 11)]
    for i, (a, b) in enumerate(zip(pirca, pirca[1:])):
        if i in (0, 1, 2, 5, 6, 12, 15):
            boulders(a, b, 2, .15, M.stone('#8f7a68', 6, moss='#5a6a2a'), .5)
    for a, r, k, f in ((62, 6.6, 1.3, '#d8262e'), (43, 6.7, .8, '#f0b030'), (17, 6.75, .7, '#e85a9a'), (-22, 6.7, .8, '#e85a9a'), (-38, 6.6, 1.0, '#d8262e'), (-62, 6.6, 1.3, '#f0b030'), (-85, 6.7, 1.2, None), (-112, 6.4, 1.3, '#e85a9a')):
        bush((r * math.cos(d(a)), r * math.sin(d(a)), 0), k, rnd.choice(['#2c4a1c', '#3a5a22', '#24401f']), f)
    for a, r, k in ((53, 6.7, 1.3), (-30, 6.7, .9), (-50, 6.7, 1.0), (-98, 6.6, 1.3)):
        D.agave(s, (r * math.cos(d(a)), r * math.sin(d(a)), 0), k)
    D.sapo(s, (2.75, 3.55, 0), -38, 1.12)
    D.hammock(s, (1.6, -4.7, 0), 12)
    D.firewood(s, (4.7, -1.9, 0), 70), D.brazier(s, (4.0, 1.1, 0), 1.15)

    def tufts(bm):
        for _ in range(620):
            t, r = rnd.random() * TAU, rnd.uniform(2.6, 7.0)
            c = V((r * math.cos(t), r * math.sin(t), 0))
            if c.x < -2.8 or c.y > 2.4 and c.x < -1.2:
                continue
            for _ in range(6):
                a = rnd.random() * TAU
                h = rnd.uniform(.06, .16)
                o = c + V((math.cos(a), math.sin(a), 0)) * .03
                e = o + V((math.cos(a) * h * .5, math.sin(a) * h * .5, h))
                w = V((-math.sin(a), math.cos(a), 0)) * .009
                bm.faces.new([bm.verts.new(x) for x in (o - w, o + w, e)])
    s.mesh('pasto', M.plain('#6a8a2c', .5, .9, 3, dirt=0, edge=0), tufts, .5)

    # ---------- La pampa: chacras hasta perderse ----------
    crops = [('#7a9a34', .5), ('#c8a03c', .4), ('#4f7a2c', .7), ('#7a4434', .5), ('#8a5a34', .05), ('#a8b04a', .3), ('#5f8a3a', .35), ('#d8b858', .35)]
    turn = Matrix.Rotation(d(16), 2)
    us, vs = [-54], [-54]
    while us[-1] < 54:
        us.append(us[-1] + rnd.uniform(4.2, 7.5))
    while vs[-1] < 54:
        vs.append(vs[-1] + rnd.uniform(3.2, 5.6))
    plots = {}
    for i in range(len(us) - 1):
        for j in range(len(vs) - 1):
            q = [turn @ Vector(p) for p in ((us[i] + .3, vs[j] + .3), (us[i + 1] - .3, vs[j] + .3), (us[i + 1] - .3, vs[j + 1] - .3), (us[i] + .3, vs[j + 1] - .3))]
            rs = [p.length for p in q]
            if min(rs) < 8.6 or max(rs) > 48 or max(away(*p) for p in q) > .25:
                continue
            kind = rnd.randrange(len(crops))
            near = 0 if min(rs) < 15 else 1 if min(rs) < 26 else 2
            plots.setdefault((kind, near), []).append(q)
    for (kind, near), quads in plots.items():
        color, tall = crops[kind]

        def fields(bm):
            for q in quads:
                n = 5
                g = [[q[0].lerp(q[1], a / n).lerp(q[3].lerp(q[2], a / n), b / n) for a in range(n + 1)] for b in range(n + 1)]
                T = [[bm.verts.new((*p, height(*p) + .04 + tall * (.12 if near == 0 else .3))) for p in row] for row in g]
                for a in range(n):
                    for b in range(n):
                        bm.faces.new((T[b][a], T[b][a + 1], T[b + 1][a + 1], T[b + 1][a]))
                rim = [*T[0], *[r_[-1] for r_ in T[1:]], *T[-1][-2::-1], *[r_[0] for r_ in T[-2:0:-1]]]
                low = [bm.verts.new(v.co - V((0, 0, tall + .3))) for v in rim]
                for a in range(len(rim)):
                    b = (a + 1) % len(rim)
                    bm.faces.new((rim[a], low[a], low[b], rim[b]))
        s.mesh('chacra', M.crop(color, 16), fields, (.30, .18, .11)[near])
    # En las primeras chacras, plantas de verdad: maíz y quinua
    maize, quinoa = [], {'#8f1f3f': [], '#c8902c': [], '#b5482a': []}
    for _ in range(1500):
        t, r = d(rnd.choice((rnd.uniform(-88, -40), rnd.uniform(-40, 66), rnd.uniform(44, 66)))), rnd.uniform(8.6, 13.5)
        x, y = r * math.cos(t), r * math.sin(t)
        u = turn.inverted() @ Vector((x, y))
        u.x = round(u.x / .55) * .55  # en surcos
        x, y = turn @ u
        k = noise.noise(V((x * .22, y * .22, 4)))
        p = (x, y, height(x, y) - .03)
        if k > -.05 and not -40 < math.degrees(t) < 44:
            maize.append(p)
        elif k < -.12:
            quinoa[list(quinoa)[int(abs(k) * 31) % 3]].append(p)
    D.maize(s, maize[:480])
    for col, where in quinoa.items():
        D.plumes(s, where[:110], col, .9)
    # Eucaliptos: en hilera junto a la casa y a la orilla de las chacras
    for x, y, k in ((-9.5, 8.2, 1.15), (-6.4, 9.4, 1.0), (-3.4, 10.2, 1.2), (-11.8, -6.2, 1.1), (-8.6, -7.6, 1.25), (-5.2, -8.9, .95), (9.8, 10.6, .95), (12.5, 8.8, .85), (13.5, -9.5, 1.0), (11.2, -11.6, .9)):
        D.eucalyptus(s, (x, y, height(x, y) - .1), k)
    lines = [(rnd.choice(us[1:-1]), None) for _ in range(5)] + [(None, rnd.choice(vs[1:-1])) for _ in range(6)]
    trees = []
    for u0, v0 in lines:
        w = -48
        while w < 48:
            w += rnd.uniform(1.6, 4.2)
            p = turn @ Vector((u0 if u0 is not None else w, v0 if v0 is not None else w))
            if 15 < p.length < 47 and away(*p) < .2:
                trees.append((p.x, p.y, rnd.uniform(.7, 1.25)))
    D.far_trees(s, [(x, y, height(x, y), k) for x, y, k in trees])
    # Un par de casitas perdidas entre las chacras
    for a, r, w in ((38, 22, 2.4), (-22, 27, 2.6), (8, 34, 3.0), (60, 30, 2.6), (-58, 24, 2.4), (-46, 36, 3.0), (24, 40, 3.2)):
        x, y = r * math.cos(d(a)), r * math.sin(d(a))
        m = D.at((x, y, height(x, y) + .1), rnd.uniform(0, 180))
        D.piece(s, 'casita', M.plaster('#c88a5a', '#7a4a2a'), lambda bm: box(bm, (0, 0, .7), (w, w * .6, 1.8)), m, .25)
        D.piece(s, 'techito', M.plain('#b0502c', .4, .9, 3), lambda bm: [bm.faces.new([bm.verts.new(q) for q in ((-w * .58, sd * w * .42, 1.45), (w * .58, sd * w * .42, 1.45), (w * .58, 0, 2.2), (-w * .58, 0, 2.2))]) for sd in (-1, 1)] + [bm.faces.new([bm.verts.new(q) for q in ((sx * w * .5, -w * .3, 1.55), (sx * w * .5, w * .3, 1.55), (sx * w * .5, 0, 2.15))]) for sx in (-1, 1)], m, .25)

    # ---------- Montañas ----------
    def mountain(r0, r1, a0, a1, prof, seed, color, n, rows, dens, base=-4.0, snow=None, haze=0.0, terraces=0):
        """Ladera entre dos ángulos, del pie (r0) a la cresta (r1). haze: cuánto la aclara el aire."""
        def fn(bm):
            grid = []
            for k in range(rows + 1):
                f = k / rows
                row = []
                for i in range(n + 1):
                    t = d(a0 + (a1 - a0) * i / n)
                    r = r0 + (r1 - r0) * f + 1.2 * noise.noise(V((t * 6, f * 4, seed))) * (1 - f)
                    h = prof(t)
                    rough = 1 + (.18 * noise.noise(V((t * 12, f * 5, seed))) - .30 * abs(noise.noise(V((t * 18, f * 2.6, seed + 7))))) * math.sin(math.pi * f) ** .6
                    z = base + (h - base) * f ** 1.25 * rough
                    if terraces and f < .42:  # andenes al pie
                        q = z / .8
                        z = mix(V((z, 0, 0)), V(((math.floor(q) + smooth(.75, 1, q % 1)) * .8, 0, 0)), smooth(.42, .30, f) * smooth(-.1, .15, noise.noise(V((t * 3, 0, seed + 2))))).x
                    row.append(bm.verts.new((r * math.cos(t), r * math.sin(t), z)))
                grid.append(row)
            for A, B in zip(grid, grid[1:]):
                for i in range(n):
                    bm.faces.new((A[i], A[i + 1], B[i + 1], B[i]))
        g = M.G('cerro')
        sep = g.n('SeparateXYZ', {0: g.pos.outputs['Position']})
        z = sep.outputs[2]
        nz, fine = g.noise(.35, 7), g.noise(2.2, 5)
        c = hexc(color)
        col = g.mix(g.ramp(nz, .32, .68), c * .60, c * 1.25)
        if not haze:  # el cerro cercano: matorral y tierra pelada
            col = g.mix(g.math('MULTIPLY', g.ramp(fine, .50, .60), .75), col, hexc('#2f4a1c'))
            col = g.mix(g.math('MULTIPLY', g.ramp(nz, .56, .66), .7), col, hexc('#8a6038'))
        if snow:
            col = g.mix(g.ramp(g.math('ADD', z, g.math('MULTIPLY', g.math('SUBTRACT', nz, .5), 5)), snow - .3, snow + .3), col, hexc('#f4e6e4'))
        if haze:
            col = g.mix(haze, col, hexc('#cf96a0'))
        ob = s.mesh('cerros', g.finish(col, .95, None if haze else fine, .8, dirt=0, edge=0), fn, dens)
        ob.visible_shadow = False
        for p in ob.data.polygons:
            if p.normal.dot(V((-p.center.x, -p.center.y, 8))) < 0:
                p.flip()

    def crest(c, w, h, seed, low=0.0):
        """Perfil de cresta: una mole centrada en el ángulo c (grados), con su dentado."""
        def f(t):
            u = math.atan2(math.sin(t - d(c)), math.cos(t - d(c))) / d(w)
            v = math.exp(-abs(u) ** 2.4) * (1 + .22 * math.sin(4.3 * u + seed) + .10 * math.sin(11 * u + seed * 2))
            return low + h * v + .5 * noise.noise(V((t * 14, seed, 0))) + .3 * noise.noise(V((t * 38, seed, 1)))
        return f
    mountain(13, 33, 88, 272, crest(188, 62, 25, 1.3), 3, '#6f6a38', 150, 34, .20, terraces=1)
    mountain(30, 44, 70, 292, crest(210, 66, 31, 4.1), 11, '#7a6a58', 110, 14, .26, haze=.42)
    jag = lambda h, amp, seed: lambda t: h * (1 + .30 * math.sin(3 * t + seed) + .16 * math.sin(7 * t + seed * 2)) + amp * abs(noise.noise(V((math.cos(t) * 7, math.sin(t) * 7, seed)))) + .3 * amp * noise.noise(V((math.cos(t) * 26, math.sin(t) * 26, seed)))
    mountain(45, 50, -112, 112, jag(1.6, 3.4, 2.0), 21, '#5a5a4c', 260, 7, .10, haze=.50)
    mountain(51, 55, -112, 112, jag(4.2, 7.5, 5.2), 34, '#7a6a88', 300, 8, .10, snow=7.0, haze=.58)

    # Cielo de atardecer y nubes, sin luz: color puro
    bm = bmesh.new()
    bmesh.ops.create_uvsphere(bm, u_segments=72, v_segments=56, radius=60)
    bmesh.ops.delete(bm, geom=[v for v in bm.verts if v.co.z < -9], context='VERTS')
    sky = from_bm('cielo', bm)
    sky.data.flip_normals()
    stops = [(-.2, '#f2a040'), (0.0, '#ffbf4a'), (.13, '#ff9440'), (.30, '#e0664a'), (.52, '#8a4a78'), (.8, '#3d3a78'), (1, '#26285e')]
    sun = V((.35, .9, .10)).normalized()

    def sky_c(co, n):
        dv = co.normalized()
        z = dv.z
        for (a, ca), (b, cb) in zip(stops, stops[1:]):
            if z <= b:
                c = mix(hexc(ca), hexc(cb), (z - a) / (b - a))
                break
        k = max(0, dv.dot(sun))
        return c * (.62 + .38 * k) + hexc('#ffd070') * (.55 * k ** 14)
    paint(sky, sky_c)
    s.sky.append(sky)
    # Las primeras estrellas y la luna, del lado contrario al sol
    bm = bmesh.new()
    for _ in range(150):
        v = V((rnd.gauss(0, 1), rnd.gauss(0, 1), rnd.uniform(.35, 1.3))).normalized()
        if v.dot(sun) > .45 or v.z < .36:
            continue
        u = v.orthogonal().normalized()
        w, k = v.cross(u), rnd.uniform(.05, .13)
        bm.faces.new([bm.verts.new(v * 58 + q * k) for q in (u, w, -u, -w)])
    stars = from_bm('estrellas', bm)
    paint(stars, hexc('#ffe9c8'))
    s.sky.append(stars)
    v = V((-.62, -.62, .48)).normalized()
    u = v.cross(V((0, 0, 1))).normalized()
    w = u.cross(v)
    bm = bmesh.new()
    arc = [(math.sin(t), math.cos(t)) for t in (math.pi * i / 24 for i in range(25))]
    bm.faces.new([bm.verts.new(v * 57 + (u * (a * .8 + b * .6) + w * (b * .8 - a * .6)) * 2.1) for a, b in [*arc, *[(x * .55 - .02, y * .96) for x, y in arc[::-1]][1:-1]]])
    moon = from_bm('luna', bm)
    paint(moon, hexc('#fff0d0'))
    s.sky.append(moon)
    D.birds(s, [((20, 33, 15), 1.5, .25), ((14, 38, 18), 1.1, -.2), ((-30, 24, 17), 1.3, .3)])
    for a, z, w, r in ((112, 17, 9, 50), (128, 12, 7, 50), (72, 21, 8, 52), (40, 14, 9, 50), (20, 20, 7, 52), (190, 15, 10, 50), (230, 20, 8, 50), (280, 14, 9, 50), (330, 19, 8, 52), (355, 12, 6, 50), (155, 22, 7, 52)):
        bm = bmesh.new()
        t = d(a)
        r, z = r + 5, z + 8  # detrás y por encima de los nevados
        c, u = V((r * math.cos(t), r * math.sin(t), z)), V((-math.sin(t), math.cos(t), 0))
        for i in range(9):
            f = i / 8 - .5
            k = w * .24 * (1 - 1.5 * abs(f)) * rnd.uniform(.75, 1.2) + .35
            ell(bm, c + u * f * w * 1.7 + V((0, 0, k * .55)), (k * 1.25, k * 1.25, k * .85), seg=14, rings=10)
        cl = from_bm('nube', bm)
        for v in cl.data.vertices:
            v.co.z = max(v.co.z, z + .06 * math.sin(v.co.x))
        fuse(cl, .42, 3)
        paint(cl, lambda co, n, z=z: mix(hexc('#c65a48'), hexc('#ffd27a'), smooth(-.35, .75, n.dot(sun) * .6 + n.z * .55)) * 1.0)
        dec = cl.modifiers.new('d', 'DECIMATE')
        dec.ratio = .6
        apply_mods(cl)
        s.sky.append(cl)

    # Banderines y faroles colgados sobre la mesa
    posts = [V((r * math.cos(d(a)), r * math.sin(d(a)), 2.75)) for a, r in ((40, 3.6), (135, 3.3), (222, 3.6), (318, 3.6))]
    for q in posts:
        s.mesh('poste', M.wood('#5a3820', 'z'), lambda bm, q=q: tube(bm, [(q.x, q.y, 0), (q.x + .03, q.y, 1.4), (q.x, q.y, 2.9)], [.055, .05, .04], 16, 8))
    cols = ['#c23a2b', '#f2c230', '#2f5d9e', '#e85a9a', '#2c8a4a', '#f4ead7']
    for k, (a, b) in enumerate(((0, 2), (1, 3), (0, 1), (2, 3))):
        a, b = posts[a], posts[b]
        dip = .42 if k < 2 else .3
        L = lambda t: a.lerp(b, t) - V((0, 0, dip * 4 * t * (1 - t) - (.12 * k if k < 2 else 0)))
        s.mesh('soga', M.plain('#3a2a1c', .2), lambda bm: tube(bm, [L(i / 24) for i in range(25)], .008, 5), .4)
        n = 22 if k < 2 else 17
        for ci, cc in enumerate(cols):
            def flags(bm):
                for i in range(n):
                    if i % 6 != ci:
                        continue
                    p0, p1 = L((i + .12) / n), L((i + .88) / n)
                    mid = (p0 + p1) / 2 - V((0, 0, .26))
                    f = bm.faces.new([bm.verts.new(x) for x in (p0, p1, mid)])
                    bmesh.ops.solidify(bm, geom=[f], thickness=.004)
            s.mesh('banderin', M.plain(cc, .15, .9, dirt=.1, edge=0), flags, .8)
    for t, (a, b) in ((.5, (0, 1)), (.5, (2, 3)), (.22, (0, 2)), (.78, (1, 3))):
        q = posts[a].lerp(posts[b], t) - V((0, 0, .72))
        s.mesh('hilo', M.plain('#3a2a1c', .2), lambda bm, q=q: tube(bm, [q + V((0, 0, .18)), q + V((0, 0, .42))], .006, 4, 2), .3)
        lantern(q, 1.15, 20)
    s.light('SUN', (0, 0, 10), '#ffa860', 5.5, size=.03, aim=-V((.85, .55, .5)) * 5 + V((0, 0, 10)))
    for l in bpy.data.lights:
        if l.type == 'SUN':
            l.angle = .05
    return s, (.46, .38, .56), 1.35


if __name__ == '__main__':
    args = sys.argv[sys.argv.index('--') + 1:]
    reset()
    s, world, st = {'cantina': cantina, 'bar': bar, 'andino': andino}[args[0]]()
    nums = [int(a) for a in args[2:] if a.isdigit()]
    s.finish(args[1], 'vista' in args, nums[0] if nums else 4096, nums[1] if len(nums) > 1 else 192, world, st)
