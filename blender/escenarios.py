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
        self.obs, self.glows, self.sky, self.proxies = [], [], [], []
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
        for ob in [*self.obs, *self.glows, *self.sky]:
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
        out = os.path.join(HERE, '..', 'recursos', 'modelos')
        os.makedirs(out, exist_ok=True)
        select(keep)
        bpy.ops.export_scene.gltf(filepath=os.path.join(out, f'{self.name}.glb'), use_selection=True, export_format='GLB', export_animations=False, export_yup=True, export_vertex_color='MATERIAL')
        print('EXPORTADO', self.name)


def room(s, floor, walls, ceil, half=3.4, height=3.0, cuts=12):
    """Cuarto por dentro: piso, cuatro paredes y techo, subdivididos para que se tuerzan."""
    def plane(o, a, b, n):
        def fn(bm):
            g = [[bm.verts.new(V(o) + V(a) * i / n + V(b) * j / n) for i in range(n + 1)] for j in range(n + 1)]
            for j in range(n):
                for i in range(n):
                    bm.faces.new((g[j][i], g[j][i + 1], g[j + 1][i + 1], g[j + 1][i]))
        return fn
    H, L = half, 2 * half
    flat = [('piso', floor, (-H, -H, 0), (L, 0, 0), (0, L, 0)), ('techo', ceil, (-H, -H, height), (0, L, 0), (L, 0, 0)),
            ('fondo', walls, (-H, H, 0), (L, 0, 0), (0, 0, height)), ('frente', walls, (H, -H, 0), (-L, 0, 0), (0, 0, height)),
            ('izq', walls, (-H, -H, 0), (0, L, 0), (0, 0, height)), ('der', walls, (H, H, 0), (0, -L, 0), (0, 0, height))]
    for name, mat, o, a, b in flat:
        bm = bmesh.new()
        plane(o, a, b, cuts)(bm)
        ob = from_bm(name, bm)
        # Que miren hacia adentro
        c = V((0, 0, height / 2))
        if (c - ob.data.polygons[0].center).dot(ob.data.polygons[0].normal) < 0:
            ob.data.flip_normals()
        s.add(ob, mat, 1.0)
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
    """Bar de estudiantes: paredes blancas, cielo raso negro con focos, losetas y una barra con neón."""
    s = Set('bar', .45)
    W = lambda ax, p=0, pa=None, c='#9a5a2a': M.wood(c, ax, p, paxis=pa)
    pine = '#c08a4a'
    wall = M.plain('#b9b3ad', .10, .9, 2.5, dirt=.45, edge=0)
    room(s, M.ceramic('#b4aa9c', .52), wall, M.ceramic('#1e1a1d', 1.13, '#0b090a', .8, .05))
    for c, z in (((0, 3.375, .07), (6.8, .05, .14)), ((0, -3.375, .07), (6.8, .05, .14)), ((-3.375, 0, .07), (.05, 6.8, .14)), ((3.375, 0, .07), (.05, 6.8, .14))):
        s.slab(M.plain('#2a2628', .2), c, z, cuts=6, bevel=0)
    for x, y in ((-2.35, .55), (.15, 1.95), (1.95, .85), (-1.0, -1.6), (1.35, -1.75), (-2.5, 2.35), (2.55, 2.5), (-2.75, -2.4), (2.75, -2.7)):
        D.downlight(s, (x, y, 2.985))
    s.light('SPOT', (0, 0, 2.9), '#ffe2bc', 150, size=.08, aim=(0, 0, 0), spot=95, blend=.8)
    s.glow(lambda bm: lathe(bm, [(.10, 2.975), (0, 2.975)], (0, 0, 0), 30), '#ffe6c4')

    # Fondo: la barra, con el letrero de neón al frente, la tira roja arriba y la luz morada al pie
    x0, x1, fy = -2.05, 2.75, 2.28
    mid, L = (x0 + x1) / 2, x1 - x0
    s.slab(W('x', .22, 'z', '#8a4a22'), (mid, fy + .05, .62), (L, .08, .76), dens=1.2, cuts=6)
    s.slab(M.plain('#5a4470', .2, .5), (mid, fy + .11, .13), (L, .05, .26), dens=1.2, cuts=6)
    s.slab(W('x', c=pine), (mid, fy + .20, 1.09), (L + .12, .60, .075), bevel=.015, dens=1.4)
    s.slab(W('z', .2, 'y', '#a8672e'), (x0 + .03, fy + .28, .52), (.08, .5, 1.04), dens=1.1)
    s.slab(W('z', .2, 'x', '#b87a3a'), (x0 + .28, fy - .005, .54), (.50, .05, 1.0), dens=1.2)
    s.pic('placas', (x0 + .28, fy - .032, .58), .40, .74, '-y', 0, 3, off=.004)
    strip = [V((x0 + .56, fy - .02, 1.005)), V((1.55, fy - .02, 1.005)), V((1.85, fy - .02, .90)), V((x1, fy - .02, .885))]
    s.glow(lambda bm: [tube(bm, [a, b], .009, 8, 6) for a, b in zip(strip, strip[1:])], '#ff2a1a')
    s.glow(lambda bm: tube(bm, [(x0 + .1, fy + .07, .262), (x1, fy + .07, .262)], .007, 8, 12), '#a040ff', .8)
    s.light('AREA', (mid, fy - .16, .97), '#ff3418', 17, size=(L, .10), aim=(mid, fy + .2, .55))
    s.light('AREA', (mid, fy - .03, .24), '#8a2cff', 42, size=(L, .10), aim=(mid, fy - .7, -.12))
    s.light('AREA', (mid, fy - .25, .16), '#8a2cff', 26, size=(L, .16), aim=(mid, fy + .5, .12))
    s.slab(M.plain('#120e10', .1, .4), (.55, fy - .03, .60), (2.10, .05, .56), bevel=.012, dens=1.2)
    s.neon('Bar Uni', (.55, fy - .075, .595), '-y', .52, '#ff5206', 'OLDENGL.TTF', 16, outline=None, thick=.0085)
    q = [V((.55 + a * 1.0, fy - .07, .60 + b * .245)) for a, b in ((-1, -1), (1, -1), (1, 1), (-1, 1))]
    s.glow(lambda bm: [tube(bm, [a, b], .010, 10) for a, b in zip(q, q[1:] + q[:1])], '#ff7a10')
    for x in (-1.22, -.72, 1.62, 2.08, 2.54):  # sin tapar el letrero
        s.stool((x, 1.86), .74, .165, pine, x)
    # Sobre la barra: laptop, monitor, la caja de siempre y lo que ya salió
    D.laptop(s, (-.35, fy + .26, 1.128), 176)
    s.mesh('monitor', M.plain('#161518', .2, .4), lambda bm: [box(bm, (-1.35, fy + .30, 1.37), (.56, .04, .34), (6, 0, 0), bevel=.010), box(bm, (-1.35, fy + .33, 1.18), (.06, .04, .14), bevel=.004), box(bm, (-1.35, fy + .31, 1.135), (.22, .16, .014), bevel=.004)], 1.1)
    s.mesh('taper', M.plain('#c8504a', .2, .4), lambda bm: [box(bm, (-1.78, fy + .12, 1.175), (.30, .20, .09), bevel=.02, segs=3), box(bm, (-1.78, fy + .12, 1.23), (.32, .22, .022), bevel=.008)], 1)
    D.carboy(s, (1.62, fy + .16, 1.128)), D.tumbler(s, (1.82, fy + .06, 1.128), .7), D.tumbler(s, (1.44, fy + .04, 1.128), .4), D.teapot(s, (.45, fy + .14, 1.128), '#b8206a', 20)
    D.napkins(s, (2.4, fy + .12, 1.128), 10)
    # Repisa de fierro con las teteras de colores
    rx0, rx1 = -1.32, .52
    for x in (rx0, (rx0 + rx1) / 2, rx1):
        s.slab(M.plain('#8a7a6c', .3, .4), (x, 3.20, 1.92), (.035, .26, 1.62), dens=.8)
    shelf_y = 3.21
    for z in (1.32, 1.70, 2.08, 2.46, 2.72):
        s.slab(M.plain('#7a6c60', .3, .4), ((rx0 + rx1) / 2, shelf_y, z), (rx1 - rx0, .27, .024), dens=1)
    cols = {1.332: ('#c0207a', '#a81c8a', '#d03058', '#b8206a'), 1.712: ('#3a2f9a', '#1c1a22', '#1f7a3a', '#5a2f9a', '#2f9a4a')}
    for z, palette in cols.items():
        for i in range(8):
            D.teapot(s, (rx0 + .16 + .225 * i + (.03 if i > 3 else -.02), shelf_y - .01, z), palette[(i * 3 + int(z * 9)) % len(palette)], 25 * math.sin(i * 2.3), .92)
    for i in range(14):
        D.tumbler(s, (rx0 + .10 + .118 * i, shelf_y - .02 + .03 * (i % 2), 2.092), 0)
    for i in range(6):
        s.bottle((rx0 + .22 + .28 * i, shelf_y, 2.472), .22)
    s.light('AREA', (-.4, 2.95, 2.88), '#ffe0b8', 18, size=(1.7, .2), aim=(-.4, 3.3, 1.7))
    # El cuadro, en la pared blanca de al lado, con su foco
    s.pic('cuadro-raaa', (1.72, 3.375, 1.98), 1.02, 1.02, '-y', 0, 3.4, (.05, M.plain('#17120f', .2, .4)), gain=1.1)
    s.light('SPOT', (1.72, 2.35, 2.9), '#fff0dc', 60, size=.05, aim=(1.72, 3.4, 1.95), spot=52, blend=.7)
    D.emergency_light(s, (2.85, 3.38, 2.55), '-y')
    s.mesh('camara', M.plain('#d8d4cc', .1, .4), lambda bm: [lathe(bm, [(0, 2.93), (.05, 2.945), (.055, 3)], (2.45, 3.2, 0), 20)], 1)

    # Izquierda: columna, la tele con el partido, la pizarra y una mesa de otro grupo
    s.slab(M.plain('#aeb4ae', .1, .8), (-3.05, 1.35, 1.5), (.30, .30, 3), cuts=4, bevel=0)
    s.slab(M.plain('#141216', .2, .4), (-3.33, -.35, 2.05), (.06, 1.42, .84), bevel=.012, dens=1)
    s.pic('tele', (-3.295, -.35, 2.05), 1.32, .76, '+x', 0, 1.8, emit=.9, off=.006)
    s.light('AREA', (-3.1, -.35, 2.05), '#8affa0', 12, size=(1.2, .7), aim=(0, -.35, 1))
    s.pic('pizarra-turbo', (-3.37, -1.85, 1.75), .74, 1.03, '+x', 1, 2.8, (.045, W('z', c='#6a3a1a')))
    D.round_table(s, (-2.52, -.75, 0)), D.carboy(s, (-2.55, -.66, .74), 0), D.tumbler(s, (-2.36, -.92, .74), .5), D.tumbler(s, (-2.72, -.88, .74), .25), D.tumbler(s, (-2.36, -.60, .74), .8)
    D.chair(s, (-2.62, -1.42, 0), 172), D.chair(s, (-2.55, -.02, 0), -6), D.drum(s, (-2.62, 2.15, 0))
    D.teapot(s, (-2.68, 2.18, .875), '#1f7a3a', 200), D.tumbler(s, (-2.50, 2.06, .875), .6)
    s.pic('afiche-chullo', (-3.37, 2.35, 1.85), .52, .71, '+x', -2, 2.4)

    # Derecha: ventana a la noche, otra mesa y la pizarra del juego
    s.window((3.38, .35, 1.75), 1.5, 1.25, '-x', M.plain('#2a2628', .2, .4), emit=1.0)
    s.light('AREA', (3.2, .35, 1.75), '#6a7cff', 14, size=(1.4, 1.2), aim=(0, .35, 1))
    D.round_table(s, (2.55, -.55, 0)), D.carboy(s, (2.62, -.62, .74), .35), D.tumbler(s, (2.38, -.46, .74), .6), D.tumbler(s, (2.52, -.34, .74), .35), D.plate(s, (2.34, -.74, .74), k=.8)
    D.chair(s, (2.62, .16, 0), 5), D.chair(s, (2.48, -1.26, 0), 184)
    D.backpack(s, (2.98, .72, 0), -70, '#7a2f3a')
    s.pic('pizarra-quispe', (3.37, -1.85, 1.85), 1.15, .72, '-x', -1, 2.6, (.045, W('x', c='#6a3a1a')))
    D.speaker(s, (3.05, -2.75, 0), '-x')

    # Frente: puerta de vidrio, futbolín y el aviso de siempre
    s.slab(M.plain('#1c2436', .2, .2), (-1.55, -3.37, 1.05), (1.30, .05, 2.1), dens=1)
    for x in (-2.22, -1.55, -.88):
        s.slab(M.plain('#2a2628', .2, .4), (x, -3.34, 1.06), (.07, .09, 2.14), dens=.8)
    s.slab(M.plain('#2a2628', .2, .4), (-1.55, -3.34, 2.15), (1.42, .10, .09), dens=.8)
    s.neon('ABIERTO', (-1.55, -3.27, 2.48), '+y', .26, '#ff2f5a', power=9, outline='#38c8ff')
    s.pic('reglas', (-.30, -3.37, 1.75), .56, .76, '+y', -2, 2.6, (.04, W('z', c='#6a3a1a')))
    gx, gy = 1.35, -2.72
    s.slab(W('x', c='#8a4a20'), (gx, gy, .78), (1.25, .74, .24), bevel=.02, dens=1.1)
    s.slab(M.plain('#2f7a35', .25), (gx, gy, .905), (1.10, .60, .012), bevel=0)
    for a in (-1, 1):
        for b in (-1, 1):
            s.slab(W('z', c='#5a2f16'), (gx + a * .52, gy + b * .28, .33), (.09, .09, .66), dens=.6)
    for i in range(6):
        x = gx - .45 + .18 * i
        s.mesh('barra', M.plain('#b8b4b0', .2, .2), lambda bm, x=x: tube(bm, [(x, gy - .52, .96), (x, gy + .52, .96)], .01, 6, 9), .6)
        s.mesh('jugadores', M.plain('#c22a24' if i % 2 else '#2f5d9e', .15, .4), lambda bm, x=x, i=i: [box(bm, (x, gy + d, .945), (.025, .045, .1), bevel=.008, segs=1) for d in (-.18, 0, .18)] + [ell(bm, (x, gy + (.54 if i % 2 else -.54), .96), .024, seg=8, rings=6)], .8)
    s.crate((-2.75, -3.05, 0), 8), s.crate((-2.72, -3.07, .255), -6, '#b98a25'), s.crate((.35, -3.08, 0), 4, '#a81f1c', .6)
    D.litter(s, (-1.8, 1.6, 1.4, 1.8), 9), D.litter(s, (-1.4, 1.6, -2.2, -1.6), 9)
    return s, (.075, .066, .072), 1.25


# ---------- Valle andino ----------

def andino():
    s = Set('andino', .55)
    rnd = s.rnd

    def height(x, y):
        """Relieve: patio plano, andenes que suben y cerros al fondo."""
        r, a = math.hypot(x, y), math.atan2(y, x)
        if r < 5.2:
            return .02 * fbm(V((x, y, 0)), .8)
        side = .55 + .45 * math.cos(a + math.pi * .1 + .8 * math.sin(a * 2))  # más alto a los costados
        t = (r - 5.2) / 1.7
        steps = math.floor(t) + smooth(.80, 1, t % 1)
        return -.35 + steps * (.17 + .32 * side) * min(1, r / 9)

    def ground(bm):
        rr = [0, .8, 1.6, 2.4, 3.2, 4, 4.6, 5.0, 5.25] + [5.25 + .1417 * i for i in range(1, 108)]
        seg, rows = 96, []
        for r in rr:
            rows.append([bm.verts.new((r * math.cos(t) * (1 + (.04 * math.sin(3 * t) if r > 5 else 0)), r * math.sin(t) * (1 + (.04 * math.sin(3 * t) if r > 5 else 0)), height(r * math.cos(t), r * math.sin(t)))) for t in (TAU * i / seg for i in range(seg))] if r else [bm.verts.new((0, 0, 0))])
        for A, B in zip(rows, rows[1:]):
            for i in range(seg):
                j = (i + 1) % seg
                bm.faces.new((A[0], B[i], B[j]) if len(A) == 1 else (A[i], B[i], B[j], A[j]))
    ob = s.mesh('suelo', M.grass('#33521f', '#6f7a28'), ground, .42)
    # Los taludes de los andenes van de piedra
    ob.data.materials.append(M.stone('#8f7c48', 5, moss='#6f8a30'))
    for p in ob.data.polygons:
        if p.normal.z < .8 and p.center.length > 5:
            p.material_index = 1
    # El patio: más resolución cerca de la mesa
    at = ob.data.attributes['part'].data
    for p in ob.data.polygons:
        r = p.center.xy.length
        at[p.index].value = 100 if r < 3.3 else 60 if r < 5.3 else 45 if r < 9 else 24
    s.proxy(lambda bm: lathe(bm, [(0, .74), (.9, .74), (.9, .69), (.2, .69), (.1, .4), (.3, .05), (0, .05)], seg=32))
    # Lajas bajo la mesa

    def slabs(bm):
        for i in range(34):
            r = .55 * math.sqrt(i + .3) * .62
            t = i * 2.4
            if r > 2.25:
                continue
            k = rnd.uniform(.2, .3)
            vs = lathe(bm, [(0, .05), (k * .86, .049), (k * .95, .044), (k, .03), (k, -.05)], (0, 0, 0), 14)
            for v in vs:
                q = 1 + .09 * noise.noise(V((v.co.x * 7, v.co.y * 7, i)))
                v.co.x, v.co.y = v.co.x * q, v.co.y * q
            bmesh.ops.transform(bm, verts=vs, matrix=Matrix.Translation((r * math.cos(t), r * math.sin(t), 0)) @ Matrix.Rotation(rnd.random() * 6, 4, 'Z') @ Matrix.Diagonal((1.15, .9, 1, 1)))
    s.mesh('lajas', M.stone('#94806a', 6), slabs, 1.3)

    # Muros de piedra incaica alrededor, con aberturas
    def wall(a0, a1, r, h, name='muro'):
        def fn(bm):
            for row in range(h):
                z = .16 + row * .27
                t = a0 + (row % 2) * .035
                while t < a1:
                    w = rnd.uniform(.32, .52)
                    c = V((r * math.cos(t + w / r / 2), r * math.sin(t + w / r / 2), z))
                    ell_ = box(bm, (0, 0, 0), (.36, w * .97, .285 * rnd.uniform(.93, 1.03)), bevel=.085, segs=3)
                    bmesh.ops.transform(bm, verts=ell_, matrix=Matrix.Translation(c) @ Matrix.Rotation(t + w / r / 2 + rnd.uniform(-.05, .05), 4, 'Z') @ Matrix.Rotation(rnd.uniform(-.05, .05), 4, 'X'))
                    t += w / r
        s.mesh(name, M.stone('#8f7a68', 6, moss='#5a6a2a'), fn, .85)
    d = math.radians
    wall(d(25), d(66), 4.5, 3)
    wall(d(112), d(140), 4.5, 3)
    wall(d(200), d(250), 4.6, 3)
    wall(d(292), d(345), 4.5, 3)

    # Casa de adobe a la izquierda, con techo de teja
    def house(cx, cy, w, dp, h, rot, dens=1.0, near=True):
        m = Matrix.Translation((cx, cy, height(cx, cy) if not near else 0)) @ Matrix.Rotation(d(rot), 4, 'Z')

        def T(fn):
            def g(bm):
                fn(bm)
                bmesh.ops.transform(bm, verts=bm.verts, matrix=m)
            return g
        s.mesh('adobe', M.plaster('#d9b98a', '#7a4a2a', brick='#a06a45'), T(lambda bm: (box(bm, (0, 0, h / 2 - (0 if near else .5)), (w, dp, h + (0 if near else 1)), bevel=.03 if near else 0), bmesh.ops.subdivide_edges(bm, edges=bm.edges[:], cuts=3 if near else 0, use_grid_fill=True) if near else None)), dens)
        rise = dp * .34

        def roof(bm):
            for sd in (1, -1):
                n = int(w / (.17 if near else .2))
                for i in range(n):
                    x = -w / 2 - .12 + (w + .24) * (i + .5) / n
                    rows = 7 if near else 5
                    for k in range(rows):
                        f0, f1 = k / rows, (k + 1.12) / rows
                        p = lambda f: V((x, sd * (dp / 2 + .3) * (1 - f), h - .1 + (rise + .1) * f + (.02 if near else 0) * (1 - (f - f0) * rows)))
                        tube(bm, [p(min(f1, 1.02)), p(f0)], (w + .24) / n * .56, 14 if near else 6, 3 if near else 2)
            tube(bm, [(-w / 2 - .15, 0, h + rise + .03), (w / 2 + .15, 0, h + rise + .03)], .1 if near else .07, 14, 2)
            for sx in (-1, 1):
                bm.faces.new([bm.verts.new((sx * w / 2 * .995, y, z)) for y, z in ((-dp / 2, h - .02), (dp / 2, h - .02), (0, h + rise - .03))])
        s.mesh('teja', M.plain('#b5481f', .45, .8, 3), T(roof), dens * .8)
        return m, T
    m, T = house(-4.6, 2.0, 3.4, 2.4, 2.35, 68)
    # La cara que da al patio es la de -Y local girada: puerta, ventana y farol
    fr = lambda x, z, o=0: (x, -1.2 - o, z)
    Wd = lambda ax='z', c='#5a3018': M.wood(c, ax)
    s.mesh('puerta', Wd(c='#2f5d7a'), T(lambda bm: [box(bm, fr(-.75, .95, .02), (.82, .06, 1.9), bevel=.01)] + [box(bm, fr(-.75 + a, .95, .055), (.02, .03, 1.8), bevel=.004) for a in (-.2, 0, .2)]))
    s.mesh('marco', Wd(), T(lambda bm: [box(bm, fr(-.75, 1.96, .04), (1.12, .14, .14), bevel=.015), box(bm, fr(-1.22, .97, .04), (.11, .12, 1.95), bevel=.012), box(bm, fr(-.28, .97, .04), (.11, .12, 1.95), bevel=.012), box(bm, fr(.75, 1.75, .04), (1.0, .14, .11), bevel=.015), box(bm, fr(.75, .98, .06), (1.0, .2, .09), bevel=.015)] + [box(bm, fr(.75 + a, 1.36, .03), (.07, .09, .74), bevel=.01) for a in (-.4, 0, .4)]))
    s.glow(T(lambda bm: box(bm, fr(.75, 1.36, .005), (.8, .02, .72))), '#ffa63d', .55)
    p = m @ V(fr(.75, 1.36, .5))
    s.light('AREA', p, '#ffa040', 26, size=.8, aim=m @ V(fr(.75, .6, 3)))
    s.mesh('vigas', Wd(), T(lambda bm: [box(bm, (x, -1.36, 2.24), (.1, .4, .1), bevel=.01) for x in (-1.5, -.9, -.3, .3, .9, 1.5)]))

    def lantern(c, k=1.0, power=16):
        x, y, z = c
        s.mesh('farol', M.plain('#1a1614', .3, .4), lambda bm: [lathe(bm, [(0, z + .17 * k), (.03 * k, z + .16 * k), (.09 * k, z + .1 * k), (.085 * k, z + .09 * k), (0, z + .09 * k)], (x, y, 0), 6), lathe(bm, [(0, z - .12 * k), (.06 * k, z - .12 * k), (.065 * k, z - .1 * k), (0, z - .1 * k)], (x, y, 0), 6)] + [tube(bm, [(x + .062 * k * math.cos(t), y + .062 * k * math.sin(t), z - .11 * k), (x + .08 * k * math.cos(t), y + .08 * k * math.sin(t), z + .1 * k)], .006 * k, 4, 2) for t in (TAU * i / 6 for i in range(6))])
        s.bulb((x, y, z - .01), .042 * k, '#ffb850', power)
    # En vez de farol, el palo con plástico rojo: aquí hay chicha
    D.chicha_flag(s, m @ Matrix.Translation(fr(.02, 1.62)))
    # Flores y matas junto a los muros

    def leafy(color, scale=30):
        """Follaje: manchas de hojas claras y huecos oscuros, para que no parezca plastilina."""
        g = M.G('follaje')
        c = hexc(color)
        big, leaf = g.noise(scale * .16, 4), g.n('TexVoronoi', {'Vector': g.pos.outputs['Position'], 'Scale': scale}).outputs[0]
        col = g.mix(g.ramp(big, .3, .7), c * .55, c * 1.35)
        col = g.mix(g.ramp(leaf, .1, .75), g.mix(1.0, col, (1.7, 1.6, 1.1), 'MULTIPLY'), g.mix(1.0, col, (.35, .4, .4), 'MULTIPLY'))
        return g.finish(col, .9, g.math('SUBTRACT', 1, leaf), .8, dirt=.65, edge=0, dirt_dist=.25)

    def bush(c, k, leaf, flower=None, dens=.7):
        x, y, z = c
        def fn(bm):
            for _ in range(14):
                ell(bm, (x + rnd.gauss(0, .16 * k), y + rnd.gauss(0, .16 * k), z + rnd.uniform(.06, .40) * k), k * rnd.uniform(.10, .19), seg=14, rings=9)
        ob = s.mesh('mata', leafy(leaf), fn, dens)
        displace(ob, lambda co, n: .05 * k * fbm(co, 9) + .035 * k * fbm(co, 34))
        if flower:
            s.mesh('flores', M.plain(flower, .25, .6, dirt=.2), lambda bm: [ell(bm, (x + math.cos(t) * k * rnd.uniform(.12, .34), y + math.sin(t) * k * rnd.uniform(.12, .34), z + k * rnd.uniform(.25, .58)), (.036, .036, .02), (rnd.uniform(-60, 60), rnd.uniform(-60, 60), 0), 12, 8) for t in (rnd.random() * TAU for _ in range(22))], 1)
    for a, r, k, f in ((128, 3.95, 1.1, '#d8262e'), (118, 4.1, .9, '#d8262e'), (150, 3.6, .8, '#e85a9a'), (60, 4.0, 1.0, '#f0b030'), (33, 3.95, 1.1, None), (215, 4.05, 1.1, '#e85a9a'), (240, 4.05, .9, None), (300, 3.95, 1.0, '#d8262e'), (335, 3.9, 1.2, '#f0b030'), (20, 4.3, .8, None)):
        bush((r * math.cos(d(a)), r * math.sin(d(a)), 0), k, rnd.choice(['#2c4a1c', '#3a5a22', '#24401f']), f)

    # La casa habitada: banca, tinajas, leña, choclos y ajíes secándose, y los toritos en el techo
    put = lambda x, z, o: tuple(m @ V(fr(x, z, o)))
    s.mesh('banca', M.wood('#6b4426', 'x'), T(lambda bm: [box(bm, fr(.78, .43, .42), (1.05, .30, .06), bevel=.012)] + [box(bm, fr(.78 + a, .21, .42), (.08, .26, .42), bevel=.01) for a in (-.4, .4)]))
    D.rug(s, 'manto-chumpi', put(.78, .468, .42), .66, .30, 68), D.pot(s, put(-1.5, 0, .38), 1.1), D.pot(s, put(-1.62, 0, .85), .75, '#7a3a20'), D.pot(s, put(1.55, 0, .40), .9)
    D.hat(s, put(1.42, 1.72, .03), 68, tilt=6)
    for i, kind in enumerate(('choclo', 'aji', 'choclo', 'ajo', 'aji')):
        D.ristra(s, put(-1.62 + .13 * i if i < 2 else 1.02 + .16 * i, 2.02, .16), 18, kind)
    top = 2.35 + 2.4 * .34 + .125
    for x, turn in ((-.24, 98), (.24, 82)):
        D.torito(s, m @ D.at((x, 0, top), turn, k=1.5))
    s.mesh('cruz', M.wood('#3a2012', 'z'), T(lambda bm: [box(bm, (0, 0, top + .24), (.045, .045, .56), bevel=.006), box(bm, (0, 0, top + .34), (.28, .045, .045), bevel=.006)]))
    # Magueyes entre las piedras, leña y un brasero prendido
    for a, r, k in ((70, 4.35, 1.1), (109, 4.45, .9), (196, 4.4, 1.2), (254, 4.35, 1.0), (288, 4.5, 1.2), (348, 4.4, .9)):
        D.agave(s, (r * math.cos(d(a)), r * math.sin(d(a)), 0), k)
    D.firewood(s, (3.75 * math.cos(d(12)), 3.75 * math.sin(d(12)), 0), 100), D.brazier(s, (3.35 * math.cos(d(281)), 3.35 * math.sin(d(281)), 0), 1.15)
    # Chacras de quinua en los andenes, por parches de color
    spots = {'#8f1f3f': [], '#c8902c': [], '#b5482a': [], '#7a8a34': []}
    keys = list(spots)
    for ring_ in range(5):
        r = 5.25 + 1.7 * ring_ + .55
        for i in range(int(TAU * r / .24)):
            t = i * .24 / r
            patch = noise.noise(V((math.cos(t) * 2.2, math.sin(t) * 2.2, ring_ * 3.1)))
            x, y = (r + rnd.uniform(-.38, .55)) * math.cos(t), (r + rnd.uniform(-.38, .55)) * math.sin(t)
            if patch < -.02 or (m.inverted() @ V((x, y, 0))).xy.length < 2.6:
                continue
            spots[keys[int(patch * 37 + ring_) % 4]].append((x, y, height(x, y) - .03))
    for col, where in spots.items():
        D.plumes(s, where, col, .82)

    # Pasto suelto en el patio
    def tufts(bm):
        for _ in range(520):
            t, r = rnd.random() * TAU, rnd.uniform(1.9, 4.9)
            c = V((r * math.cos(t), r * math.sin(t), 0))
            for _ in range(7):
                a = rnd.random() * TAU
                h = rnd.uniform(.08, .2)
                o = c + V((math.cos(a), math.sin(a), 0)) * .03
                e = o + V((math.cos(a) * h * .5, math.sin(a) * h * .5, h))
                w = V((-math.sin(a), math.cos(a), 0)) * .009
                bm.faces.new([bm.verts.new(x) for x in (o - w, o + w, e)])
    s.mesh('pasto', M.plain('#5f7a28', .5, .9, 3, dirt=0, edge=0), tufts, .5)

    def tree(x, y, k, kind):
        z = height(x, y) - .1
        s.mesh('tronco', M.wood('#4a3020', 'z'), lambda bm: tube(bm, [(x, y, z), (x + .05 * k, y, z + .7 * k)], [.09 * k, .06 * k], 6, 2), .3)
        def crown(bm):
            if kind == 'cipres':
                lathe(bm, [(max(r, 0) * k, z + h * k) for r, h in ((.34 * math.sin(math.pi * min(u * 1.15, 1) ** .55) ** .8 * (1 - u * .35) + (.02 if 0 < u < 1 else 0), .3 + 2.75 * u) for u in (i / 26 for i in range(27)))], (x, y, 0), 26)
            else:
                for _ in range(7):
                    ell(bm, (x + rnd.gauss(0, .28 * k), y + rnd.gauss(0, .28 * k), z + rnd.uniform(.85, 1.55) * k), rnd.uniform(.26, .46) * k, seg=12, rings=8)
        ob = s.mesh('copa', leafy('#25401f' if kind == 'cipres' else rnd.choice(['#3a5a22', '#4a6424', '#2f4f22']), 7), crown, .3)
        displace(ob, lambda co, n: .10 * k * fbm(co, 2.8 / k) + .07 * k * fbm(co, 11 / k))
    for a, r, k in ((98, 9, 1.0), (103, 9.6, 1.25), (84, 10.5, 1.0), (52, 11, 1.2), (48, 11.6, 1.0), (165, 8, 1.2), (172, 8.7, 1.0), (268, 9, 1.1), (262, 9.8, 1.3), (5, 9.5, 1.2), (10, 10.2, 1.0), (315, 10, 1.1)):
        tree(r * math.cos(d(a)), r * math.sin(d(a)), k, 'cipres')
    for _ in range(26):
        a, r = rnd.random() * 360, rnd.uniform(6.5, 14)
        tree(r * math.cos(d(a)), r * math.sin(d(a)), rnd.uniform(.5, .85), 'copa')
    # Pueblo con campanario
    for a, r, w, dp, h, rot in ((62, 12.5, 2, 1.5, 1.3, 10), (55, 13.2, 1.6, 1.4, 1.2, -20), (68, 14, 2.2, 1.6, 1.5, 30), (58, 14.8, 2.4, 1.6, 1.6, 5), (49, 14.4, 1.8, 1.5, 1.3, 40), (285, 12, 2, 1.5, 1.3, 15), (278, 13, 1.7, 1.4, 1.2, -10), (350, 13, 2, 1.6, 1.4, 60)):
        house(r * math.cos(d(a)), r * math.sin(d(a)), w, dp, h, rot, .35, near=False)
    tx, ty = 15 * math.cos(d(64)), 15 * math.sin(d(64))
    tz = height(tx, ty)
    s.mesh('torre', M.plaster('#e0c08e', '#7a4a2a'), lambda bm: [box(bm, (tx, ty, tz + 1.6), (1.0, 1.0, 3.2)), box(bm, (tx, ty, tz + 3.25), (1.2, 1.2, .14)), lathe(bm, [(.5, tz + 3.3), (.48, tz + 3.6), (.34, tz + 3.9), (.1, tz + 4.08), (.05, tz + 4.35), (0, tz + 4.4)], (tx, ty, 0), 28)], .5)
    s.mesh('vanos', M.plain('#2a1810', .1, dirt=0, edge=0), lambda bm: [box(bm, (tx + a * .5, ty + b * .5, tz + 2.7), (.3 if b else .04, .3 if a else .04, .55)) for a, b in ((1, 0), (-1, 0), (0, 1), (0, -1))], .3)

    # Cerros y nevados
    ROWS = 16

    # El sol se pone por la quebrada: ahí los cerros bajan y a los lados se levantan, como en el
    # Valle Sagrado
    gorge = math.atan2(.9, .35)

    def range_(R, hh, n, seed, color, snow, dens, base=-1.0, dip=.5):
        r2 = random.Random(seed)
        ph = [r2.random() * 6 for _ in range(6)]

        def prof(t):
            v = .5 + .22 * math.sin(3 * t + ph[0]) + .16 * math.sin(7 * t + ph[1]) + .12 * math.sin(13 * t + ph[2])
            crag = noise.noise(V((math.cos(t) * 9, math.sin(t) * 9, seed))) * .16 + noise.noise(V((math.cos(t) * 24, math.sin(t) * 24, seed))) * .08
            away = math.atan2(math.sin(t - gorge), math.cos(t - gorge))
            open_ = 1 - dip * math.exp(-(away / .42) ** 2)
            return hh * open_ * (max(v, .28) + .10 * abs(math.sin(23 * t + ph[3])) + crag)

        def fn(bm):
            rows = []
            for k in range(ROWS):
                f = k / (ROWS - 1)
                rows.append([bm.verts.new((((R - 7 * (1 - f)) + 1.3 * noise.noise(V((t * 6, f * 4, seed))) * (1 - f)) * math.cos(t), ((R - 7 * (1 - f)) + 1.3 * noise.noise(V((t * 6, f * 4, seed))) * (1 - f)) * math.sin(t),
                                         base + (prof(t) - base) * f ** 1.35 * (1 + (.16 * noise.noise(V((t * 14, f * 5, seed))) - .20 * abs(noise.noise(V((t * 26, f * 3.2, seed + 7))))) * math.sin(math.pi * f) ** .6))) for t in (TAU * i / n for i in range(n))])
            for A, B in zip(rows, rows[1:]):
                for i in range(n):
                    j = (i + 1) % n
                    bm.faces.new((A[i], A[j], B[j]))
                    bm.faces.new((A[i], B[j], B[i]))
        g = M.G('cerro')
        z = g.n('SeparateXYZ', {0: g.pos.outputs['Position']}).outputs[2]
        nz = g.noise(.55, 6)
        c = hexc(color)
        col = g.mix(g.ramp(nz, .3, .7), c * .62, c * 1.25)
        if snow:
            lvl = g.math('ADD', z, g.math('MULTIPLY', g.math('SUBTRACT', nz, .5), 6))
            col = g.mix(g.ramp(lvl, snow - .25, snow + .25), col, hexc('#efe6ea'))
        ob = s.mesh('cerros', g.finish(col, .95, dirt=0, edge=0), fn, dens)
        ob.visible_shadow = False
    range_(23, 6.4, 300, 3, '#59602e', None, .13, dip=.62)
    range_(31, 12, 340, 8, '#76653e', None, .12, dip=.58)
    range_(40, 19, 380, 21, '#7c6478', 13.0, .12, dip=.45)
    range_(50, 28, 400, 34, '#a08aa4', 15.5, .10, dip=.40)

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
