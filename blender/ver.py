"""Arma los .blend para abrir y curiosear: uno por cada modelo de recursos/modelos, con sus texturas
dentro, en recursos/blend.

    blender -b --factory-startup --python ver.py [-- nombres]
"""
import sys
from pathlib import Path

import bpy

ROOT = Path(__file__).parent.parent
OUT = ROOT / 'recursos/blend'
OUT.mkdir(exist_ok=True)
names = sys.argv[sys.argv.index('--') + 1:] if '--' in sys.argv else [p.stem for p in (ROOT / 'recursos/modelos').glob('*.glb')]

for name in names:
    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.ops.import_scene.gltf(filepath=str(ROOT / f'recursos/modelos/{name}.glb'))
    sc = bpy.context.scene
    sc.render.fps = 24
    sc.world = bpy.data.worlds.new('mundo')
    sc.world.use_nodes = True
    next(n for n in sc.world.node_tree.nodes if n.type == 'BACKGROUND').inputs['Color'].default_value = (.5, .5, .5, 1)
    if name == 'objetos':  # vienen todos en el origen: en fila se ven mejor
        x = 0
        for ob in [o for o in sc.objects if o.parent is None]:
            size = max(max(d.dimensions.x, d.dimensions.y) for d in [ob, *ob.children_recursive])
            ob.location.x = x + size / 2
            x += size + .12
    # Al abrirlo se ve ya con sus texturas
    for screen in bpy.data.screens:
        for area in screen.areas:
            if area.type == 'VIEW_3D':
                area.spaces[0].shading.type = 'MATERIAL'
    bpy.ops.file.pack_all()
    bpy.ops.wm.save_as_mainfile(filepath=str(OUT / f'{name}.blend'), compress=True)
    print('LISTO', name, [o.name for o in sc.objects][:12], len(bpy.data.actions), 'animaciones')
