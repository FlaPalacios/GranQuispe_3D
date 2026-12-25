"""Herramientas comunes de modelado para Gran Quispe 3D (Blender 5.2 en segundo plano).

Cada pieza se esculpe densa (high) con color por vértice, se reduce (low) y al final todo
se hornea a un solo atlas por modelo: color con oclusión, normales y rugosidad.
"""
import math

import bmesh
import bpy
import numpy as np
from mathutils import Euler, Matrix, Vector, noise

V = Vector


def hexc(h):
    """'#rrggbb' a RGB lineal, que es lo que guardan los atributos de color."""
    h = h.lstrip('#')
    c = [int(h[i:i + 2], 16) / 255 for i in (0, 2, 4)]
    return V([x / 12.92 if x <= 0.04045 else ((x + 0.055) / 1.055) ** 2.4 for x in c])


def mix(a, b, t):
    t = min(max(t, 0), 1)
    return a * (1 - t) + b * t


def smooth(a, b, x):
    if a == b:
        return float(x >= a)
    t = min(max((x - a) / (b - a), 0), 1)
    return t * t * (3 - 2 * t)


def blob_at(co, c, r):
    """1 en el centro de una mancha suave de radio r, 0 fuera."""
    return math.exp(-((co - V(c)).length_squared) / (r * r))


def reset():
    bpy.ops.wm.read_factory_settings(use_empty=True)
    sc = bpy.context.scene
    sc.render.engine = 'CYCLES'
    prefs = bpy.context.preferences.addons['cycles'].preferences
    for kind in ('OPTIX', 'CUDA', 'HIP', 'ONEAPI'):
        try:
            prefs.compute_device_type = kind
            prefs.get_devices()
            if any(d.type == kind for d in prefs.devices):
                for d in prefs.devices:
                    d.use = d.type == kind
                sc.cycles.device = 'GPU'
                break
        except TypeError:
            continue
    sc.render.fps = 24
    return sc


def link(name, me):
    ob = bpy.data.objects.new(name, me)
    bpy.context.scene.collection.objects.link(ob)
    return ob


def from_bm(name, bm):
    me = bpy.data.meshes.new(name)
    bm.normal_update()
    bm.to_mesh(me)
    bm.free()
    me.shade_smooth()
    return link(name, me)


# ---------- Primitivas: todas agregan a un bmesh ----------

def ell(bm, c, r, rot=(0, 0, 0), seg=24, rings=16):
    """Elipsoide: centro, radios y giro en grados."""
    if not hasattr(r, '__len__'):
        r = (r, r, r)
    m = Matrix.Translation(c) @ Euler([math.radians(a) for a in rot]).to_matrix().to_4x4() @ Matrix.Diagonal((*r, 1))
    return bmesh.ops.create_uvsphere(bm, u_segments=seg, v_segments=rings, radius=1, matrix=m)['verts']


def frames_along(pts):
    """Marcos sin torsión a lo largo de una curva."""
    tans = []
    for i in range(len(pts)):
        a, b = pts[max(i - 1, 0)], pts[min(i + 1, len(pts) - 1)]
        tans.append((b - a).normalized())
    up = V((0, 0, 1)) if abs(tans[0].z) < 0.9 else V((0, 1, 0))
    n = tans[0].cross(up).normalized()
    out = []
    for i, tan in enumerate(tans):
        if i:
            n = tans[i - 1].rotation_difference(tan) @ n
        n = (n - tan * n.dot(tan)).normalized()
        out.append((tan, n, tan.cross(n)))
    return out


def spline(pts, n):
    """Catmull-Rom por los puntos dados, n muestras. Sirve para vectores y para números."""
    if len(pts) == 2:
        return [pts[0] * (1 - i / (n - 1)) + pts[1] * (i / (n - 1)) for i in range(n)]
    p = [pts[0] * 2 - pts[1], *pts, pts[-1] * 2 - pts[-2]]
    out = []
    for i in range(n):
        u = i / (n - 1) * (len(pts) - 1)
        k = min(int(u), len(pts) - 2)
        t = u - k
        a, b, c, d = p[k:k + 4]
        out.append((b * 2 + (c - a) * t + (a * 2 - b * 5 + c * 4 - d) * t * t + (b * 3 - a - c * 3 + d) * t ** 3) * 0.5)
    return out


def tube(bm, pts, radii, seg=16, n=None, flat=1.0, caps=True, closed=False):
    """Tubo por una curva suave. radii: número o lista; flat aplasta el segundo eje."""
    pts = [V(p) for p in pts]
    if n:
        pts = spline(pts, n)
    if not hasattr(radii, '__len__'):
        radii = [radii] * len(pts)
    if len(radii) != len(pts):
        radii = spline([float(r) for r in radii], len(pts))
    fr = frames_along(pts)
    rings = []
    for p, r, (_, a, b) in zip(pts, radii, fr):
        r = max(r, 1e-4)
        rings.append([bm.verts.new(p + a * math.cos(t) * r + b * math.sin(t) * r * flat)
                      for t in (2 * math.pi * k / seg for k in range(seg))])
    count = len(rings)
    for i in range(count if closed else count - 1):
        A, B = rings[i], rings[(i + 1) % count]
        for k in range(seg):
            bm.faces.new((A[k], A[(k + 1) % seg], B[(k + 1) % seg], B[k]))
    if caps and not closed:
        bm.faces.new(rings[0][::-1])
        bm.faces.new(rings[-1])
    return [v for r in rings for v in r]


def ring(bm, c, r, thick, axis=(0, 0, 1), seg=40, tseg=10, squash=(1, 1), flat=1.0):
    ax = V(axis).normalized()
    a = ax.orthogonal().normalized()
    b = ax.cross(a)
    pts = [V(c) + a * math.cos(t) * r * squash[0] + b * math.sin(t) * r * squash[1]
           for t in (2 * math.pi * i / seg for i in range(seg))]
    return tube(bm, pts, thick, seg=tseg, closed=True, flat=flat)


def box(bm, c, size, rot=(0, 0, 0), bevel=0.0, segs=2):
    m = Matrix.Translation(c) @ Euler([math.radians(a) for a in rot]).to_matrix().to_4x4() @ Matrix.Diagonal((*size, 1))
    res = bmesh.ops.create_cube(bm, size=1, matrix=m)
    verts = res['verts']
    if bevel:
        edges = list({e for v in verts for e in v.link_edges})
        out = bmesh.ops.bevel(bm, geom=edges, offset=bevel, segments=segs, affect='EDGES', profile=0.6)
        verts = out['verts']
    return verts


def lathe(bm, profile, c=(0, 0, 0), seg=32, axis='Z'):
    """Sólido de revolución: profile = [(radio, altura), ...]."""
    rings = []
    for r, z in profile:
        if r < 1e-5:
            rings.append([bm.verts.new(V(c) + V((0, 0, z)))])
        else:
            rings.append([bm.verts.new(V(c) + V((r * math.cos(t), r * math.sin(t), z)))
                          for t in (2 * math.pi * k / seg for k in range(seg))])
    for A, B in zip(rings, rings[1:]):
        for k in range(seg):
            q = (k + 1) % seg
            if len(A) == 1 and len(B) == 1:
                continue
            if len(A) == 1:
                bm.faces.new((A[0], B[q], B[k]))
            elif len(B) == 1:
                bm.faces.new((A[k], A[q], B[0]))
            else:
                bm.faces.new((A[k], A[q], B[q], B[k]))
    return [v for r in rings for v in r]


# ---------- Modificadores ----------

def apply_mods(ob):
    dg = bpy.context.evaluated_depsgraph_get()
    me = bpy.data.meshes.new_from_object(ob.evaluated_get(dg), depsgraph=dg)
    ob.modifiers.clear()
    old, ob.data = ob.data, me
    bpy.data.meshes.remove(old)
    me.shade_smooth()
    return ob


def fuse(ob, voxel=0.005, smooth_it=8, factor=0.5):
    """Une primitivas encimadas en una sola piel, como si fuera plastilina."""
    m = ob.modifiers.new('r', 'REMESH')
    m.mode, m.voxel_size = 'VOXEL', voxel
    if smooth_it:
        s = ob.modifiers.new('s', 'SMOOTH')
        s.factor, s.iterations = factor, smooth_it
    return apply_mods(ob)


def subdiv(ob, levels=1):
    m = ob.modifiers.new('s', 'SUBSURF')
    m.levels = m.render_levels = levels
    return apply_mods(ob)


def displace(ob, fn):
    """fn(co, normal) -> desplazamiento a lo largo de la normal (o un Vector completo)."""
    me = ob.data
    norms = [v.normal.copy() for v in me.vertices]
    for v, n in zip(me.vertices, norms):
        d = fn(v.co, n)
        v.co = v.co + (d if isinstance(d, Vector) else n * d)
    me.update()
    return ob


def paint(ob, color, rough=0.8):
    """Color y rugosidad por vértice. color: Vector o fn(co, normal) -> Vector."""
    me = ob.data
    for name in ('Col', 'Rough'):
        if name in me.color_attributes:
            me.color_attributes.remove(me.color_attributes[name])
    n = len(me.vertices)
    col = np.ones((n, 4), dtype=np.float32)
    rgh = np.ones((n, 4), dtype=np.float32)
    for v in me.vertices:
        c = color(v.co, v.normal) if callable(color) else color
        r = rough(v.co, v.normal) if callable(rough) else rough
        col[v.index, :3] = np.clip(c, 0, 1)  # glTF no admite colores mayores que 1
        rgh[v.index, :3] = r
    for name, data in (('Col', col), ('Rough', rgh)):
        me.color_attributes.new(name, 'FLOAT_COLOR', 'POINT').data.foreach_set('color', data.ravel())
    return ob


def fbm(co, scale=1.0, octaves=3):
    return noise.fractal(V(co) * scale, 1.0, 2.0, octaves)


def copy_ob(ob, name=None):
    new = ob.copy()
    new.data = ob.data.copy()
    if name:
        new.name = name
    bpy.context.scene.collection.objects.link(new)
    return new


def decimated(ob, tris):
    low = copy_ob(ob, ob.name + '_low')
    count = sum(len(p.vertices) - 2 for p in low.data.polygons)
    if count > tris:
        m = low.modifiers.new('d', 'DECIMATE')
        m.ratio = tris / count
        apply_mods(low)
    return low


def select(obs, active=None):
    bpy.ops.object.select_all(action='DESELECT')
    for o in obs:
        o.select_set(True)
    bpy.context.view_layer.objects.active = active or obs[0]


def join(obs, name):
    select(obs)
    if len(obs) > 1:
        bpy.ops.object.join()
    ob = bpy.context.view_layer.objects.active
    ob.name = ob.data.name = name
    return ob


def recalc(ob):
    bm = bmesh.new()
    bm.from_mesh(ob.data)
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    bm.to_mesh(ob.data)
    bm.free()
    ob.data.update()
    return ob


# ---------- Materiales ----------

def attr_material(name, attr, emit=True):
    """Muestra un atributo de color; como emisión sirve para hornearlo tal cual."""
    mat = bpy.data.materials.get(name) or bpy.data.materials.new(name)
    mat.use_nodes = True
    nt = mat.node_tree
    nt.nodes.clear()
    a = nt.nodes.new('ShaderNodeAttribute')
    a.attribute_name = attr
    out = nt.nodes.new('ShaderNodeOutputMaterial')
    if emit:
        s = nt.nodes.new('ShaderNodeEmission')
        nt.links.new(a.outputs['Color'], s.inputs['Color'])
    else:
        s = nt.nodes.new('ShaderNodeBsdfPrincipled')
        nt.links.new(a.outputs['Color'], s.inputs['Base Color'])
        r = nt.nodes.new('ShaderNodeAttribute')
        r.attribute_name = 'Rough'
        nt.links.new(r.outputs['Fac'], s.inputs['Roughness'])
    nt.links.new(s.outputs[0], out.inputs['Surface'])
    return mat


def set_mat(ob, mat):
    ob.data.materials.clear()
    ob.data.materials.append(mat)


def bake_ao_vertex(obs, strength=0.5, samples=48, distance=0.25, clean=None):
    """Oclusión horneada al color de las piezas densas, como la suciedad pintada en una maqueta.
    clean(punto): cuánto borrarla ahí (0 a 1), donde una pieza se encaja en otra y no debe verse."""
    sc = bpy.context.scene
    sc.cycles.samples = samples
    if not sc.world:
        sc.world = bpy.data.worlds.new('w')
    sc.world.light_settings.distance = distance
    for ob in obs:
        if 'AO' not in ob.data.color_attributes:
            ob.data.color_attributes.new('AO', 'FLOAT_COLOR', 'POINT')
        ob.data.color_attributes.active_color = ob.data.color_attributes['AO']
        if not ob.data.materials:
            set_mat(ob, attr_material('m_col', 'Col', emit=False))
    select(obs)
    bpy.ops.object.bake(type='AO', target='VERTEX_COLORS')
    for ob in obs:
        me = ob.data
        n = len(me.vertices)
        ao, col = np.empty(n * 4, np.float32), np.empty(n * 4, np.float32)
        me.color_attributes['AO'].data.foreach_get('color', ao)
        me.color_attributes['Col'].data.foreach_get('color', col)
        ao, col = ao.reshape(-1, 4), col.reshape(-1, 4)
        ao = np.clip(ao[:, :1], 0, 1)
        if clean:
            ao += (1 - ao) * np.array([clean(v.co) for v in me.vertices], np.float32)[:, None]
        f = 1 - strength * (1 - ao)
        # Las sombras se tiñen de cálido en vez de ir a negro
        col[:, :3] *= np.concatenate([f ** 0.85, f, f ** 1.1], axis=1)
        me.color_attributes['Col'].data.foreach_set('color', col.ravel())


def unwrap(low, scale_groups=None, margin=0.004, angle=62):
    select([low])
    bpy.ops.object.mode_set(mode='EDIT')
    bpy.ops.mesh.select_all(action='SELECT')
    bpy.ops.uv.smart_project(angle_limit=math.radians(angle), island_margin=margin, area_weight=0.0, scale_to_bounds=False)
    bpy.ops.object.mode_set(mode='OBJECT')
    if scale_groups:
        # Más resolución donde importa (cara, ojos): se agranda la isla y se reempaca
        uv = low.data.uv_layers.active.data
        idx = low.data.attributes['part'].data
        for p in low.data.polygons:
            s = scale_groups.get(idx[p.index].value, 1)
            if s != 1:
                for li in p.loop_indices:
                    uv[li].uv = uv[li].uv * s
        bpy.ops.object.mode_set(mode='EDIT')
        bpy.ops.mesh.select_all(action='SELECT')
        bpy.ops.uv.select_all(action='SELECT')
        bpy.ops.uv.pack_islands(margin=margin, rotate=True)
        bpy.ops.object.mode_set(mode='OBJECT')


def new_image(name, size, color=(0, 0, 0, 1), data=False):
    img = bpy.data.images.new(name, size, size, alpha=False, float_buffer=False)
    img.generated_color = color
    if data:
        img.colorspace_settings.name = 'Non-Color'
    return img


def far_groups(parts, gap=0.012):
    """Junta pares cuyas cajas no se tocan: se hornean de una vez sin contaminarse entre sí."""
    groups = []
    for pair in parts:
        cs = [v.co for v in pair[0].data.vertices]
        lo = [min(c[i] for c in cs) - gap for i in range(3)]
        hi = [max(c[i] for c in cs) + gap for i in range(3)]
        for g in groups:
            if all(any(hi[i] < l[i] or lo[i] > h[i] for i in range(3)) for l, h in g[1]):
                break
        else:
            g = ([], [])
            groups.append(g)
        g[0].append(pair)
        g[1].append((lo, hi))
    return [g[0] for g in groups]


def bake_parts(parts, size, name):
    """parts: [(high, low)] con los low ya desplegados en el mismo atlas. Devuelve 3 imágenes."""
    sc = bpy.context.scene
    imgs = {
        'color': new_image(f'{name}_color', size),
        'rough': new_image(f'{name}_rough', size, (0.8, 0.8, 0.8, 1), data=True),
        'normal': new_image(f'{name}_normal', size, (0.5, 0.5, 1, 1), data=True),
    }
    tgt = bpy.data.materials.new('target')
    tgt.use_nodes = True
    node = tgt.node_tree.nodes.new('ShaderNodeTexImage')
    tgt.node_tree.nodes.active = node
    sc.render.bake.use_clear = False
    sc.render.bake.margin = max(4, size // 256)
    m_col, m_rough = attr_material('e_col', 'Col'), attr_material('e_rough', 'Rough')
    sc.cycles.samples = 1
    # Cycles sincroniza todo lo visible en cada horneado: se deja a la vista solo el par en turno
    for high, low in parts:
        set_mat(low, tgt)
        high.hide_render = low.hide_render = True
    groups = []
    for g in far_groups(parts):
        copies = [copy_ob(low) for _, low in g]
        groups.append(([high for high, _ in g], join(copies, 'horno')))
        groups[-1][1].hide_render = True
    for kind, mat, btype in (('color', m_col, 'EMIT'), ('rough', m_rough, 'EMIT'), ('normal', m_col, 'NORMAL')):
        node.image = imgs[kind]
        for highs, low in groups:
            for o in (*highs, low):
                o.hide_render = False
            for high in highs:
                set_mat(high, mat)
            select([*highs, low], low)
            bpy.ops.object.bake(type=btype, use_selected_to_active=True, cage_extrusion=0.006,
                                max_ray_distance=0.02, use_clear=False, margin=sc.render.bake.margin)
            for o in (*highs, low):
                o.hide_render = True
    for _, low in groups:
        bpy.data.objects.remove(low)
    for _, low in parts:
        low.hide_render = False
    return imgs


def final_material(name, imgs, folder):
    """Material PBR para el GLB con las texturas horneadas."""
    mat = bpy.data.materials.new(name)
    mat.use_nodes = True
    nt = mat.node_tree
    bsdf = next(n for n in nt.nodes if n.type == 'BSDF_PRINCIPLED')
    for kind, img in imgs.items():
        img.filepath_raw = f'{folder}/{img.name}.png'
        img.file_format = 'PNG'
        img.save()
        t = nt.nodes.new('ShaderNodeTexImage')
        t.image = img
        if kind == 'color':
            nt.links.new(t.outputs['Color'], bsdf.inputs['Base Color'])
        elif kind == 'rough':
            sep = nt.nodes.new('ShaderNodeSeparateColor')
            nt.links.new(t.outputs['Color'], sep.inputs[0])
            nt.links.new(sep.outputs[1], bsdf.inputs['Roughness'])
        else:
            nm = nt.nodes.new('ShaderNodeNormalMap')
            nt.links.new(t.outputs['Color'], nm.inputs['Color'])
            nt.links.new(nm.outputs['Normal'], bsdf.inputs['Normal'])
    return mat


# ---------- Vista previa ----------

def look_at(ob, target):
    ob.rotation_euler = (V(target) - ob.location).to_track_quat('-Z', 'Y').to_euler()


def preview(path, eye, target, res=(700, 800), lens=50, samples=24, world=0.25, warm=True):
    sc = bpy.context.scene
    cam = bpy.data.objects.get('pcam') or link('pcam', bpy.data.cameras.new('pcam'))
    cam.data.lens = lens
    cam.location = eye
    look_at(cam, target)
    sc.camera = cam
    if warm and not bpy.data.objects.get('plight0'):
        for i, (loc, col, power, size) in enumerate([
            ((-0.9, -1.4, 2.4), (1, .78, .5), 45, .6), ((1.6, .9, 1.7), (.25, .75, 1), 30, .5), ((-1.6, .8, 1.4), (1, .2, .5), 22, .5)]):
            d = bpy.data.lights.new(f'plight{i}', 'AREA')
            d.color, d.energy, d.size = col, power, size
            o = link(f'plight{i}', d)
            o.location = loc
            look_at(o, (0, 0, 1.1))
    if not sc.world:
        sc.world = bpy.data.worlds.new('w')
    sc.world.use_nodes = True
    bg = next((n for n in sc.world.node_tree.nodes if n.type == 'BACKGROUND'), None)
    if bg:
        bg.inputs['Color'].default_value = (.2, .17, .25, 1)
        bg.inputs['Strength'].default_value = world
    sc.render.resolution_x, sc.render.resolution_y = res
    sc.cycles.samples = samples
    sc.cycles.use_denoising = True
    sc.view_settings.view_transform = 'AgX'
    sc.render.filepath = path
    bpy.ops.render.render(write_still=True)
