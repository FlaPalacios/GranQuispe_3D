"""El logo en 3D: cubilete volcado, dados y letras con volumen. Uso:

  blender -b --factory-startup --python logo.py -- <carpeta de trabajo> [ancho] [muestras]

Renderiza con fondo transparente a <carpeta>/logo.png. No entra al navegador como modelo: una
imagen se ve mejor (luz de estudio) y no cuesta nada al arrancar.
"""
import math
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import bmesh
import bpy
import materiales as M
import objetos
from lib import *  # noqa: F403

FONT = 'C:/Windows/Fonts/ROCKEB.TTF'


def letters(text, size, depth, bevel, mat, arc=0.0, gap=1.0, grow=0.0, name='letras'):
    """Texto con volumen, parado mirando a -Y. arc curva la línea de base; grow agranda las puntas."""
    obs, x = [], 0
    for ch in text:
        cu = bpy.data.curves.new(name, 'FONT')
        cu.body, cu.size = ch, size
        cu.font = bpy.data.fonts.load(FONT, check_existing=True)
        cu.extrude, cu.resolution_u = depth, 10
        t = link(name, cu)
        me = bpy.data.meshes.new_from_object(t.evaluated_get(bpy.context.evaluated_depsgraph_get()))
        bpy.data.objects.remove(t)
        xs = [v.co.x for v in me.vertices]
        w = max(xs) - min(xs)
        me.transform(Matrix.Translation((-min(xs), 0, 0)))
        obs.append((me, x, w))
        x += w + gap
    total = x - gap
    out = []
    for me, x0, w in obs:
        u = ((x0 + w / 2) / total - .5) * 2
        k = 1 + grow * u * u
        m = Matrix.Translation((x0 + w / 2 - total / 2, 0, -arc * u * u)) @ Matrix.Rotation(math.radians(90), 4, 'X') @ Matrix.Rotation(math.radians(-arc * 30 * u), 4, 'Z') @ Matrix.Diagonal((1, k, 1, 1)) @ Matrix.Translation((-w / 2, 0, 0))
        me.transform(m)
        o = link(name, me)
        # El biselado propio del texto saca púas en las esquinas cerradas (la cola de la Q): se
        # redondea remallando, y luego se engorda lo que un bisel habría crecido
        fuse(o, bevel * .22, 5)
        # Talla a mano: caras apenas onduladas y cantos con mordiscos
        displace(o, lambda co, n: bevel * .55 + .005 * fbm(co, 3) - .011 * max(0, fbm(co, 9) - .24) * (1.6 - abs(n.y)))
        o.data.shade_smooth()
        set_mat(o, mat)
        out.append(o)
    return out, total


def inflated(obs, r, mat, y=.0, name='borde'):
    """Contorno grueso detrás de las letras: todas unidas e infladas."""
    copies = [copy_ob(o, name) for o in obs]
    j = join(copies, name)
    j.data.transform(Matrix.Translation((0, y, 0)))
    fuse(j, .012, 2)
    displace(j, lambda co, n: r)
    fuse(j, .012, 8)
    set_mat(j, mat)
    return j


def carved_bone(color='#dcbf8c'):
    """Hueso envejecido, como los dados."""
    g = M.G('hueso')
    c = hexc(color)
    n, f = g.noise(3.2, 6), g.noise(30, 4, (1, 1, .25))
    col = g.mix(g.ramp(n, .3, .7), c * .86, c * 1.08)
    col = g.mix(g.ramp(f, .52, .70, 0, .5), col, hexc('#a8773c'))
    return g.finish(col, .86, g.math('ADD', n, g.math('MULTIPLY', f, .8)), .45, dirt=.7, edge=.45, dirt_dist=.10)


if __name__ == '__main__':
    args = sys.argv[sys.argv.index('--') + 1:]
    work = args[0]
    width, samples = (int(a) for a in (args[1:3] if len(args) > 2 else (900, 48)))
    sc = reset()
    # Todo mate, como piezas pintadas a mano: el metal pulido y los brillos lo hacían ver genérico
    gold = M.plain('#a86f26', .45, .78, 7, metal=.12, dirt=.85, edge=.8)
    dark = M.wood('#2a120a', 'x', var=.5, rough=.85)

    quispe, w = letters('QUISPE', 1.08, .10, .040, carved_bone(), arc=.13, gap=.065, grow=.20)
    gran, w2 = letters('GRAN', .52, .07, .018, carved_bone(), arc=.02, gap=.055, name='gran')
    for o in gran:
        o.location = (0, -.03, .875)
    bpy.context.view_layer.update()
    for o in gran:
        o.data.transform(o.matrix_world)
        o.location = (0, 0, 0)
    back = inflated([*quispe, *gran], .085, dark, .10)
    rim = inflated([*quispe, *gran], .115, gold, .18, 'filo')

    # Alas doradas a los lados de GRAN y la chakana de abajo
    def wings(bm):
        for s in (1, -1):
            vs = tube(bm, [(s * (w2 / 2 + .20), -.03, 1.06), (s * (w2 / 2 + .52), -.03, 1.04), (s * (w2 / 2 + .95), -.03, .965)], [.062, .048, .006], 20, 20, flat=1)
    objetos.obj('alas', gold, wings)

    def chakana(bm):
        for a, b in ((.075, .225), (.150, .150), (.225, .075)):
            box(bm, (0, -.10, -.30), (a * 2, .10, b * 2), bevel=.012, segs=3)
    ch = objetos.obj('chakana', gold, chakana)
    objetos.obj('hoyo', M.plain('#7a1512', .2, .3), lambda bm: ell(bm, (0, -.165, -.30), (.058, .03, .058), seg=32))
    for s in (1, -1):
        objetos.obj('raya', gold, lambda bm, s=s: tube(bm, [(s * .34, -.05, -.27), (s * .75, -.05, -.285), (s * 1.30, -.05, -.37)], [.028, .024, .004], 16, 20))

    # El cubilete volcado y los dados, a escala del letrero
    # Ya horneados: sus materiales leen la posición y aquí van girados
    bpy.ops.import_scene.gltf(filepath=os.path.join(objetos.HERE, '..', 'recursos', 'modelos', 'objetos.glb'))
    part = {o.name: o for o in bpy.context.scene.objects if o.name in ('mesa', 'banco', 'cubilete', 'dado', 'botella', 'canchita')}
    cup, die = part['cubilete'], part['dado']
    for o in (cup, die):
        for slot in o.material_slots:
            nt = slot.material.node_tree
            bs = next(n for n in nt.nodes if n.type == 'BSDF_PRINCIPLED')
            for name, value in (('Roughness', .85), ('Metallic', 0), ('Specular IOR Level', .2)):
                for l in list(bs.inputs[name].links):
                    nt.links.remove(l)
                bs.inputs[name].default_value = value
    for n in ('mesa', 'banco', 'botella', 'canchita'):
        bpy.data.objects.remove(part[n])
    axis = V((.86, -.62, -.20)).normalized()  # de la base a la boca
    rot = (-axis).to_track_quat('Z', 'Y').to_matrix().to_4x4()
    cup.matrix_world = Matrix.Translation((.44, -.02, 1.90)) @ rot @ Matrix.Rotation(math.radians(20), 4, 'Z') @ Matrix.Scale(9.6, 4)
    # Un 2 y un 1 de frente: el Quispe
    die2 = copy_ob(die, 'dado2')
    R = lambda x, y, z: Euler([math.radians(a) for a in (x, y, z)]).to_matrix().to_4x4()
    die.matrix_world = Matrix.Translation((.74, -.72, 1.50)) @ R(24, -8, 24) @ Matrix.Scale(9.4, 4)
    die2.matrix_world = Matrix.Translation((1.23, -.62, 1.47)) @ R(20, 10, -26) @ R(90, 0, 0) @ Matrix.Scale(9.4, 4)

    # Estudio: una lámpara cálida y suave, y relleno; sin filos de color
    def area(c, color, power, size, aim=(0, 0, .8)):
        l = bpy.data.lights.new('l', 'AREA')
        l.color, l.energy, l.size = hexc(color), power, size
        o = link('l', l)
        o.location = c
        look_at(o, aim)
    area((-2.6, -2.6, 4.4), '#ffdcb0', 380, 2.0)
    area((3.2, -3.4, 1.2), '#ffb070', 60, 3.0)
    area((2.6, 1.6, 3.4), '#ff8a5a', 45, 2.0)
    area((0, -5, .4), '#ffe2c0', 26, 4)
    sc.world = bpy.data.worlds.new('w')
    sc.world.use_nodes = True
    next(n for n in sc.world.node_tree.nodes if n.type == 'BACKGROUND').inputs['Color'].default_value = (.05, .04, .04, 1)
    cam = link('cam', bpy.data.cameras.new('cam'))
    cam.data.lens = 79
    cam.location = (0, -9.6, 1.35)
    look_at(cam, (0, 0, 1.03))
    sc.camera = cam
    sc.render.film_transparent = True
    sc.render.resolution_x, sc.render.resolution_y = width, round(width * .86)
    sc.cycles.samples = samples
    sc.cycles.use_denoising = True
    sc.view_settings.view_transform = 'AgX'
    sc.view_settings.look = 'None'
    sc.render.image_settings.file_format, sc.render.image_settings.color_mode = 'PNG', 'RGBA'
    sc.render.filepath = f'{work}/logo.png'
    bpy.ops.render.render(write_still=True)
    print('LOGO LISTO')
