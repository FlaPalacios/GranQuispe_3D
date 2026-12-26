"""Materiales procedurales con acabado de maqueta pintada a mano: mugre en las esquinas y
aristas gastadas más claras. Se hornean, así que en el navegador no cuestan nada."""
import os

import bpy

from lib import hexc

TEX = os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'recursos', 'texturas')


class G:
    """Constructor corto de nodos."""

    def __init__(self, name):
        self.mat = bpy.data.materials.new(name)
        self.mat.use_nodes = True
        self.nt = self.mat.node_tree
        self.nt.nodes.clear()
        self.out = self.n('OutputMaterial')
        self.pos = self.n('NewGeometry')
        self.tc = self.n('TexCoord')

    def n(self, kind, inputs=None, **props):
        node = self.nt.nodes.new('ShaderNode' + kind)
        for k, v in props.items():
            setattr(node, k, v)
        for k, v in (inputs or {}).items():
            self.set(node.inputs[k], v)
        return node

    def set(self, sock, v):
        if hasattr(v, 'is_output') or isinstance(v, bpy.types.NodeSocket):
            self.nt.links.new(v, sock)
        elif hasattr(v, 'outputs'):
            self.nt.links.new(v.outputs[0], sock)
        else:
            if sock.type == 'RGBA' and len(v) == 3:
                v = (*v, 1)
            sock.default_value = v

    def math(self, op, a, b=0.0, c=0.0, clamp=False):
        m = self.n('Math', operation=op, use_clamp=clamp)
        for i, v in enumerate((a, b, c)):
            self.set(m.inputs[i], v)
        return m.outputs[0]

    def mix(self, f, a, b, blend='MIX'):
        m = self.n('Mix', data_type='RGBA', blend_type=blend)
        f_s = next(s for s in m.inputs if s.name == 'Factor' and s.type == 'VALUE')
        a_s, b_s = [s for s in m.inputs if s.type == 'RGBA']
        self.set(f_s, f)
        self.set(a_s, a)
        self.set(b_s, b)
        return next(s for s in m.outputs if s.type == 'RGBA')

    def ramp(self, f, lo, hi, a=0.0, b=1.0):
        m = self.n('MapRange', {0: f, 1: lo, 2: hi, 3: a, 4: b}, interpolation_type='SMOOTHSTEP')
        return m.outputs[0]

    def noise(self, scale, detail=4, stretch=(1, 1, 1), vec=None, dist=0.0):
        mp = self.n('Mapping', {'Vector': vec or self.pos.outputs['Position'], 'Scale': stretch})
        return self.n('TexNoise', {'Vector': mp, 'Scale': scale, 'Detail': detail, 'Distortion': dist}).outputs[0]

    def finish(self, color, rough=.8, height=None, bump=.3, dirt=.55, edge=.35, metal=0.0, dirt_dist=.18):
        if dirt:
            ao = self.n('AmbientOcclusion', {'Distance': dirt_dist}, samples=8)
            d = self.ramp(ao.outputs['AO'], .15, .85, 1 - dirt, 1)
            color = self.mix(1.0, color, self.n('CombineColor', {0: d, 1: self.math('POWER', d, 1.15), 2: self.math('POWER', d, 1.3)}), 'MULTIPLY')
        if edge:
            bv = self.n('Bevel', {'Radius': .012}, samples=6)
            dot = self.n('VectorMath', {0: bv, 1: self.pos.outputs['Normal']}, operation='DOT_PRODUCT').outputs['Value']
            w = self.ramp(dot, .995, .9, 0, 1)
            wear = self.ramp(self.noise(9, 3), .35, .6)
            color = self.mix(self.math('MULTIPLY', self.math('MULTIPLY', w, wear), edge), color, self.mix(1.0, color, (2.6, 2.3, 1.9), 'MULTIPLY'))
        bs = self.n('BsdfPrincipled', {'Base Color': color, 'Roughness': rough, 'Metallic': metal})
        if height is not None:
            b = self.n('Bump', {'Height': height, 'Strength': bump, 'Distance': .01})
            self.set(bs.inputs['Normal'], b.outputs[0])
        self.set(self.out.inputs[0], bs)
        return self.mat


_cache = {}


def cached(fn):
    def w(*a, **k):
        key = (fn.__name__, str(a), str(k))
        if key not in _cache:
            _cache[key] = fn(*a, **k)
        return _cache[key]
    return w


@cached
def plain(color, var=.25, rough=.75, scale=6, metal=0.0, dirt=.55, edge=.35):
    g = G('plain')
    n = g.noise(scale, 5)
    c = hexc(color)
    return g.finish(g.mix(g.ramp(n, .3, .7), c * (1 - var), c * (1 + var)), rough, metal=metal, dirt=dirt, edge=edge)


@cached
def wood(color, axis='z', plank=0.0, var=.45, rough=.6, scale=1.0, edge=.45, paxis=None):
    """Madera con veta a lo largo de `axis`; plank = ancho de tabla (0: pieza entera)."""
    g = G('wood')
    st = {'x': (.12, 1, 1), 'y': (1, .12, 1), 'z': (1, 1, .12)}[axis]
    grain = g.noise(26 * scale, 6, st, dist=.6)
    fine = g.noise(110 * scale, 3, st)
    c = hexc(color)
    v = g.math('ADD', g.math('MULTIPLY', grain, .75), g.math('MULTIPLY', fine, .25))
    col = g.mix(g.ramp(v, .36, .62), c * (1 - var), c * (1 + var * .9))
    big = g.noise(1.1, 3)
    col = g.mix(g.ramp(big, .35, .7, 0, .35), col, c * .55)
    h = v
    if plank:
        sep = g.n('SeparateXYZ', {0: g.pos.outputs['Position']})
        p = paxis or {'x': 'y', 'y': 'x', 'z': 'x'}[axis]
        u = g.math('DIVIDE', sep.outputs['XYZ'.index(p.upper())], plank)
        cell = g.math('FLOOR', u)
        rnd = g.n('TexWhiteNoise', {'W': cell}, noise_dimensions='1D').outputs[0]
        col = g.mix(1.0, col, g.n('CombineColor', {i: g.math('ADD', g.math('MULTIPLY', rnd, .5), .72) for i in range(3)}), 'MULTIPLY')
        gap = g.math('ABSOLUTE', g.math('SUBTRACT', g.math('FRACT', u), .5))
        line = g.ramp(gap, .455, .49)
        col = g.mix(line, col, c * .12)
        h = g.math('SUBTRACT', v, g.math('MULTIPLY', line, 3))
    return g.finish(col, rough, h, .35, edge=edge)


@cached
def plaster(color, stain='#5a3a20', low=None, split=0.0, brick='#8a4a30'):
    """Pared encalada con manchas, zonas peladas y una franja inferior opcional."""
    g = G('plaster')
    c = hexc(color)
    n1, n2, n3 = g.noise(1.4, 6, dist=.5), g.noise(5, 6), g.noise(38, 4)
    col = g.mix(g.ramp(n2, .3, .72), c * .74, c * 1.18)
    z = g.n('SeparateXYZ', {0: g.pos.outputs['Position']}).outputs[2]
    if low:
        l = hexc(low)
        edge = g.math('ADD', z, g.math('MULTIPLY', g.math('SUBTRACT', n2, .5), .08))
        col = g.mix(g.ramp(edge, split - .008, split + .008), g.mix(g.ramp(n2, .3, .72), l * .7, l * 1.2), col)
    col = g.mix(g.math('MULTIPLY', g.ramp(n1, .5, .72), .5), col, hexc(stain))
    # Escurridos bajo el techo
    drip = g.noise(7, 4, (1, 1, .12))
    col = g.mix(g.math('MULTIPLY', g.math('MULTIPLY', g.ramp(drip, .52, .68), g.ramp(z, 1.4, 3.0)), .55), col, hexc(stain) * .6)
    # Pelado hasta el adobe
    peel = g.ramp(g.math('ADD', n1, g.math('MULTIPLY', n2, .35)), .86, .875)
    br = g.n('TexBrick', {'Vector': g.n('CombineXYZ', {0: g.math('ADD', *[g.n('SeparateXYZ', {0: g.pos.outputs['Position']}).outputs[i] for i in (0, 1)]), 1: z}),
                          'Scale': 1.0, 'Brick Width': .32, 'Row Height': .12, 'Mortar Size': .012, 'Color1': hexc(brick), 'Color2': hexc(brick) * .6, 'Mortar': hexc('#4a3426')})
    col = g.mix(peel, col, br.outputs[0])
    h = g.math('SUBTRACT', g.math('ADD', g.math('MULTIPLY', n2, .6), g.math('MULTIPLY', n3, .25)), g.math('MULTIPLY', peel, 1.2))
    return g.finish(col, .92, h, .5, dirt=.6, edge=.2, dirt_dist=.5)


@cached
def ceramic(color, size=.5, grout='#4a443e', rough=.35, var=.10):
    """Losetas cuadradas y parejas: el piso de un local, o los paneles de un cielo raso."""
    g = G('ceramic')
    c = hexc(color)
    br = g.n('TexBrick', {'Vector': g.pos.outputs['Position'], 'Scale': 1.0, 'Brick Width': size, 'Row Height': size, 'Mortar Size': .006, 'Mortar Smooth': .2, 'Color1': c * (1 + var), 'Color2': c * (1 - var), 'Mortar': hexc(grout)}, offset=0)
    n = g.noise(3.5, 6)
    col = g.mix(g.ramp(n, .35, .7, 0, .5), br.outputs[0], g.mix(1.0, br.outputs[0], (.72, .68, .64), 'MULTIPLY'))
    return g.finish(col, rough, g.math('SUBTRACT', 0, br.outputs[1]), .4, dirt=.5, edge=0, dirt_dist=.5)


@cached
def stone(color, scale=7, rough=.9, moss=None):
    g = G('stone')
    c = hexc(color)
    n, m = g.noise(scale, 7), g.noise(scale * 6, 4)
    oi = g.n('ObjectInfo').outputs['Random']
    isl = g.pos.outputs['Random Per Island']
    col = g.mix(g.ramp(n, .3, .7), c * .55, c * 1.3)
    col = g.mix(1.0, col, g.mix(isl, (.65, .62, .66), (1.25, 1.15, 1.0)), 'MULTIPLY')
    if moss:
        up = g.n('SeparateXYZ', {0: g.pos.outputs['Normal']}).outputs[2]
        col = g.mix(g.math('MULTIPLY', g.ramp(up, .3, .9), g.ramp(n, .42, .55)), col, hexc(moss))
    return g.finish(col, rough, g.math('ADD', n, g.math('MULTIPLY', m, .4)), .7, dirt=.65, edge=.4)


@cached
def grass(a, b, c='#b08a30'):
    g = G('grass')
    n1, n2, n3 = g.noise(.5, 5), g.noise(6, 6, dist=1), g.noise(60, 3, (1, 1, .2))
    col = g.mix(g.ramp(n1, .35, .65), hexc(a), hexc(b))
    col = g.mix(g.math('MULTIPLY', g.ramp(n2, .5, .7), .5), col, hexc(c))
    col = g.mix(g.math('MULTIPLY', g.ramp(n3, .4, .65), .45), col, hexc(a) * .4)
    return g.finish(col, .95, g.math('ADD', n3, n2), .8, dirt=.5, edge=0, dirt_dist=.4)


@cached
def crop(color, turn=0):
    """Chacra vista de lejos: surcos a lo largo de Y, girados `turn` grados."""
    g = G('crop')
    c = hexc(color)
    v = g.n('VectorRotate', {'Vector': g.pos.outputs['Position'], 'Angle': -turn * .0174533}, rotation_type='Z_AXIS')
    row = g.math('SINE', g.math('MULTIPLY', g.n('SeparateXYZ', {0: v}).outputs[0], 7.4))
    n, isl = g.noise(.8, 5), g.pos.outputs['Random Per Island']
    col = g.mix(g.ramp(n, .3, .7), c * .75, c * 1.25)
    col = g.mix(1.0, col, g.mix(isl, (.72, .78, .8), (1.2, 1.12, 1.0)), 'MULTIPLY')
    col = g.mix(g.ramp(row, -.2, -.9, 0, .6), col, c * .35)
    return g.finish(col, .95, dirt=0, edge=0)


@cached
def picture(file, rough=.8, gain=1.0, dirt=.3, emit=0.0):
    g = G('pic')
    im = bpy.data.images.load(os.path.join(TEX, file + '.png'), check_existing=True)
    t = g.n('TexImage', {'Vector': g.n('UVMap', uv_map='img')}, image=im)
    if emit:
        g.set(g.out.inputs[0], g.n('Emission', {'Color': t.outputs[0], 'Strength': emit}))
        return g.mat
    col = g.mix(1.0, t.outputs[0], (gain, gain, gain), 'MULTIPLY')
    return g.finish(col, rough, dirt=dirt, edge=0)


@cached
def emission(color, strength=1.0):
    g = G('emit')
    g.set(g.out.inputs[0], g.n('Emission', {'Color': hexc(color), 'Strength': strength}))
    return g.mat


@cached
def leather(color='#5a2c17', rough=.5, lines=()):
    """Cuero curtido. lines: alturas donde lleva una línea repujada alrededor."""
    g = G('leather')
    c = hexc(color)
    n = g.noise(14, 6)
    vo = g.n('TexVoronoi', {'Vector': g.pos.outputs['Position'], 'Scale': 340}).outputs[0]
    scr = g.noise(60, 2, (1, 1, .06))
    col = g.mix(g.ramp(n, .3, .7), c * .55, c * 1.35)
    col = g.mix(g.math('MULTIPLY', g.ramp(scr, .62, .72), .35), col, c * 2.4)
    h = g.math('ADD', g.math('MULTIPLY', vo, .06), g.math('MULTIPLY', n, .5))
    z = g.n('SeparateXYZ', {0: g.pos.outputs['Position']}).outputs[2]
    for at in lines:
        groove = g.ramp(g.math('ABSOLUTE', g.math('SUBTRACT', z, at)), .0014, .0004)
        col = g.mix(g.math('MULTIPLY', groove, .7), col, c * .28)
        h = g.math('SUBTRACT', h, g.math('MULTIPLY', groove, 1.0))
    return g.finish(col, rough, h, .30, dirt=.4, edge=.6)
