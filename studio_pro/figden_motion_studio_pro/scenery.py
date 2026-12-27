# SPDX-License-Identifier: GPL-3.0-or-later
"""Scenery made for FIGDEN: every piece is modelled by this file, from no outside asset."""
from math import cos, pi, radians, sin
import random
import bpy
import bmesh
from mathutils import Matrix, Vector, noise

TAG = 'figden_prop'
#        key: (label, what it is, y position: behind the cast, or 0 for around it)
ITEMS = {
    'PALM': ('Coconut Palm', 'Leaning coconut palm, about 6 m tall', 2.5),
    'CABIN': ('Forest Cabin', 'Log cabin with a porch and a chimney', 6),
    'HUT': ('Thatched Hut', 'Round clay house with a grass roof', 5),
    'TREE': ('Shade Tree', 'Broad tree, about 5 m tall', 4),
    'BUSH': ('Bush', 'Low round bush', 1.6),
    'ROCKS': ('Rocks', 'Three weathered rocks', 1.8),
    'STAGE': ('Show Stage', 'Dance floor with a light frame and speakers', 0),
    'GROUND': ('Grass Ground', 'Large round lawn to stand on', 0),
}
COLORS = {
    'Bark': (.30, .19, .11), 'Palm Bark': (.42, .32, .21), 'Leaf': (.10, .30, .07), 'Frond': (.16, .38, .08),
    'Coconut': (.22, .11, .045), 'Log': (.43, .25, .12), 'Plank': (.20, .115, .06), 'Trim': (.72, .60, .42),
    'Glass': (.95, .74, .36), 'Stone': (.36, .36, .35), 'Clay': (.60, .34, .19), 'Thatch': (.58, .44, .20),
    'Grass': (.13, .27, .07), 'Floor': (.035, .04, .075), 'Metal': (.32, .33, .36), 'Black': (.02, .02, .022),
    'Pink Light': (1, .12, .45), 'Blue Light': (.10, .40, 1), 'Gold Light': (1, .62, .10),
}


def material(name):
    full = 'FIGDEN ' + name
    m = bpy.data.materials.get(full)
    if m:
        return m
    m = bpy.data.materials.new(full)
    m.use_nodes = True
    color = (*COLORS[name], 1)
    m.diffuse_color = color
    b = next(n for n in m.node_tree.nodes if n.type == 'BSDF_PRINCIPLED')
    b.inputs['Base Color'].default_value = color
    b.inputs['Roughness'].default_value = {'Floor': .25, 'Metal': .35}.get(name, .85)
    if 'Light' in name or name == 'Glass':
        b.inputs['Emission Color'].default_value = color
        b.inputs['Emission Strength'].default_value = 4 if 'Light' in name else .8
    return m


class Build:
    def __init__(self):
        self.bm, self.names = bmesh.new(), []

    def paint(self, faces, name, smooth=False):
        if name not in self.names:
            self.names.append(name)
        for f in faces:
            f.material_index, f.smooth = self.names.index(name), smooth

    def box(self, name, size, at, turn=None):
        m = Matrix.Translation(at) @ (turn or Matrix()) @ Matrix.Diagonal((*size, 1))
        made = bmesh.ops.create_cube(self.bm, size=1, matrix=m)['verts']
        self.paint({f for v in made for f in v.link_faces}, name)

    def tube(self, name, points, radii, sides=10, smooth=True):
        """A round bar through points, closed at both ends."""
        rings = []
        for i, (p, r) in enumerate(zip(points, radii)):
            d = (Vector(points[min(i + 1, len(points) - 1)]) - Vector(points[max(i - 1, 0)])).normalized()
            side = d.cross((0, 1, 0) if abs(d.y) < .9 else (1, 0, 0)).normalized()
            up = side.cross(d)
            rings.append([self.bm.verts.new(Vector(p) + side * cos(a) * r + up * sin(a) * r)
                          for a in (2 * pi * k / sides for k in range(sides))])
        faces = [self.bm.faces.new((a[k], a[(k + 1) % sides], b[(k + 1) % sides], b[k]))
                 for a, b in zip(rings, rings[1:]) for k in range(sides)]
        self.paint(faces, name, smooth)
        self.paint([self.bm.faces.new(rings[0][::-1]), self.bm.faces.new(rings[-1])], name)

    def blob(self, name, at, size, rough=.18, seed=0, detail=3, smooth=True):
        made = bmesh.ops.create_icosphere(self.bm, subdivisions=detail, radius=1)['verts']
        for v in made:
            n = noise.noise(v.co * 1.7 + Vector((seed * 7.3, seed * 3.1, 0)))
            n += .5 * noise.noise(v.co * 4 + Vector((0, seed * 5.7, 0)))
            v.co = Vector(at) + Vector(c * s for c, s in zip(v.co * (1 + rough * n * 1.6), size))
        self.paint({f for v in made for f in v.link_faces}, name, smooth)

    def polygon(self, name, points):
        self.paint([self.bm.faces.new([self.bm.verts.new(p) for p in points])], name)

    def finish(self, label):
        self.bm.normal_update()
        bmesh.ops.recalc_face_normals(self.bm, faces=self.bm.faces)
        mesh = bpy.data.meshes.new(label)
        self.bm.to_mesh(mesh)
        self.bm.free()
        for n in self.names:
            mesh.materials.append(material(n))
        return mesh


def palm(b, rng):
    height, lean = 5.2, 1.3
    path = [(lean * (i / 26) ** 1.8, .12 * sin(i / 5), height * i / 26) for i in range(27)]
    b.tube('Palm Bark', path, [(.21 - .10 * i / 26 + .10 * (1 - min(i / 3, 1)))
                               * (1.10 if i % 2 else .95) for i in range(27)], 12)
    top = Vector(path[-1])
    for i in range(7):
        a = i * 2.4
        b.blob('Coconut', top + Vector((cos(a) * .19, sin(a) * .19, -.16 - .07 * (i % 2))),
               (.125, .125, .15), .03, i, 2)
    for i in range(15):
        turn, rise = i * 2.39996, radians(62 - i * 6)
        length = rng.uniform(2.1, 2.6)
        spine, p, pitch = [], top + Vector((0, 0, .05)), rise
        for k in range(15):
            spine.append(p.copy())
            p += Vector((cos(turn) * cos(pitch), sin(turn) * cos(pitch), sin(pitch))) * length / 14
            pitch -= radians(8.2)
        b.tube('Frond', spine, [.028 * (1 - k / 16) for k in range(15)], 5)
        across = Vector((-sin(turn), cos(turn), 0))
        for k in range(2, 15):
            along = (spine[k] - spine[k - 1]).normalized()
            size = .62 * sin(pi * min((k - .6) / 13.5, .97)) ** .6
            for s in (-1, 1):
                for h in (0, .5):
                    root = spine[k - 1].lerp(spine[k], h)
                    tip = root + (across * s * .86 + along * .5 + Vector((0, 0, -.38))) * size
                    mid = root.lerp(tip, .45) + Vector((0, 0, .05))
                    w = along * .045
                    b.polygon('Frond', (root - w, root + w, mid + w, tip, mid - w))


def tree(b, rng):
    b.tube('Bark', [(0, 0, 0), (.03, 0, .4), (.0, .03, 1.2), (.08, 0, 2.1), (.05, .05, 2.9)],
           [.36, .24, .20, .17, .12], 12)
    crown = [(.1, 0, 3.7, 1.35)]
    for i in range(7):
        a = i * 2 * pi / 7 + .3
        r, z = 1.25 + .15 * (i % 2), 3.0 + .45 * (i % 3)
        crown.append((cos(a) * r, sin(a) * r, z, .92))
        b.tube('Bark', [(.05, 0, 1.9), (cos(a) * r * .5, sin(a) * r * .5, 2.5), (cos(a) * r, sin(a) * r, z)],
               [.10, .07, .03], 7)
    for i, (x, y, z, r) in enumerate(crown):
        b.blob('Leaf', (x, y, z), (r, r, r * .78), .22, i)


def bush(b, rng):
    for i in range(6):
        a = i * 1.1
        b.blob('Leaf', (cos(a) * .42 * (i > 0), sin(a) * .34 * (i > 0), .34 + .1 * (i % 2)),
               (.45, .42, .40), .28, i + 20)


def rocks(b, rng):
    for i, (x, y, r) in enumerate(((0, 0, .55), (.78, -.18, .33), (-.62, -.28, .24))):
        b.blob('Stone', (x, y, r * .45), (r, r * .82, r * .72), .34, i + 40, 2, False)


def cabin(b, rng):
    w, d, h, r = 4.4, 3.6, 2.4, .12
    rows = round(h / (2 * r * .92))
    door, window = (-.55, .55, 2.05), (1.05, 1.85, 1.0, 1.75)
    for k in range(rows):
        z = r + k * 2 * r * .92
        for y in (-d / 2, d / 2):       # long walls, with gaps for the door and the window
            spans = [(-w / 2 - .22, w / 2 + .22)]
            if y < 0:
                holes = [(door[0], door[1])] if z < door[2] else []
                holes += [(window[0], window[1])] if window[2] < z < window[3] else []
                for a, c in holes:
                    spans = [s for lo, hi in spans for s in ((lo, min(hi, a)), (max(lo, c), hi))
                             if s[1] - s[0] > .05]
            for lo, hi in spans:
                b.tube('Log', [(lo, y, z), (hi, y, z)], [r, r], 10)
        for x in (-w / 2, w / 2):
            b.tube('Log', [(x, -d / 2 - .22, z + r * .9), (x, d / 2 + .22, z + r * .9)], [r, r], 10)
    top = rows * 2 * r * .92 + r
    peak = 1.45
    for x in (-w / 2, w / 2):           # gables
        b.polygon('Plank', ((x, -d / 2, top), (x, d / 2, top), (x, 0, top + peak * .93)))
    front = 1.35                        # the front roof reaches over the porch
    slope = peak / (d / 2 + .35)
    for s, reach in ((-1, d / 2 + front), (1, d / 2 + .4)):
        n = int(reach / .27)
        for k in range(n):
            y0 = s * reach * (k + .5) / n
            z0 = top + peak - abs(y0) * slope * (1 if s > 0 else .80) + .07 + .012 * (k % 2)
            tilt = Matrix.Rotation(-s * pi / 2 * 0 - s * slope * (1 if s > 0 else .80) * .85, 4, 'X')
            b.box('Plank', (w + .9, reach / n * 1.28, .06), (0, y0, z0), tilt)
    b.box('Plank', (w + .3, front, .14), (0, -d / 2 - front / 2, .07))
    edge = -d / 2 - front + .12
    beam = top + peak - (d / 2 + front) * slope * .80 - .05
    for x in (-w / 2, -.85, .85, w / 2):
        b.tube('Log', [(x, edge, 0), (x, edge, beam)], [.08, .08], 8)
    b.tube('Log', [(-w / 2 - .3, edge, beam), (w / 2 + .3, edge, beam)], [.08, .08], 8)
    for x0, x1 in ((-w / 2, -.85), (.85, w / 2)):
        b.tube('Log', [(x0, edge, .75), (x1, edge, .75)], [.045, .045], 8)
    b.box('Trim', (door[1] - door[0] - .1, .07, door[2] - .05), (0, -d / 2, door[2] / 2))
    for x in (-.25, .25):
        b.box('Plank', (.38, .10, .75), (x, -d / 2, 1.45))
        b.box('Plank', (.38, .10, .65), (x, -d / 2, .55))
    b.blob('Metal', (.40, -d / 2 - .08, 1.0), (.035, .035, .035), 0, 0, 1)
    x, z = (window[0] + window[1]) / 2, (window[2] + window[3]) / 2
    b.box('Glass', (.8, .05, .75), (x, -d / 2, z))
    for dx, dz, sx, sz in ((0, .42, 1, .1), (0, -.42, 1, .1), (.45, 0, .1, .94), (-.45, 0, .1, .94),
                           (0, 0, .05, .75), (0, 0, .8, .05)):
        b.box('Trim', (sx, .16, sz), (x + dx, -d / 2 - .04, z + dz))
    b.box('Stone', (.62, .62, 3.0), (-w / 2 + .9, .75, top + .75))
    b.box('Stone', (.76, .76, .14), (-w / 2 + .9, .75, top + 2.3))


def hut(b, rng):
    r, h, n = 1.75, 1.95, 48
    gap = 5                         # wall panels left open for the door
    ring = [(sin(2 * pi * k / n), -cos(2 * pi * k / n)) for k in range(n)]
    for k in range(n):
        side = min(k, n - 1 - k)
        x0, y0 = ring[k]
        x1, y1 = ring[(k + 1) % n]
        z = 1.62 if side < gap // 2 + 1 else 0
        out = [(x0 * r, y0 * r), (x1 * r, y1 * r)]
        inn = [(x1 * (r - .16), y1 * (r - .16)), (x0 * (r - .16), y0 * (r - .16))]
        low = [b.bm.verts.new((*p, z)) for p in out + inn]
        high = [b.bm.verts.new((*p, h)) for p in out + inn]
        faces = [b.bm.faces.new(low[::-1]), b.bm.faces.new(high)]
        faces += [b.bm.faces.new((low[i], low[(i + 1) % 4], high[(i + 1) % 4], high[i])) for i in range(4)]
        b.paint(faces, 'Clay')
    edge = gap // 2 + 1
    for s in (1, -1):
        x, y = ring[edge]
        b.tube('Plank', [(s * x * r, y * r, 0), (s * x * r, y * r, 1.68)], [.055, .055], 8)
    b.tube('Plank', [(-ring[edge][0] * r - .12, ring[edge][1] * r - .02, 1.66),
                     (ring[edge][0] * r + .12, ring[edge][1] * r - .02, 1.66)], [.055, .055], 8)
    b.box('Black', (1.0, .02, 1.6), (0, -r + .45, .8))
    layers = 6
    for i in range(layers):         # grass in overlapping skirts
        t0, t1 = i / layers, (i + 1.35) / layers
        lo, hi = 2.45 * (1 - t0) + .05, max(2.45 * (1 - t1), .04)
        z0, z1 = 1.72 + 2.0 * t0, 1.72 + 2.0 * min(t1, 1.04)
        m = 72
        a = [b.bm.verts.new((sin(2 * pi * k / m) * lo * (1 + rng.uniform(-.02, .02)), -cos(2 * pi * k / m) * lo,
                             z0 - rng.uniform(0, .10))) for k in range(m)]
        c = [b.bm.verts.new((sin(2 * pi * k / m) * hi, -cos(2 * pi * k / m) * hi, z1)) for k in range(m)]
        b.paint([b.bm.faces.new((a[k], a[(k + 1) % m], c[(k + 1) % m], c[k])) for k in range(m)], 'Thatch')
    b.tube('Thatch', [(0, 0, 3.6), (0, 0, 3.85), (0, 0, 4.0)], [.16, .12, .03], 10)
    for k in range(10):
        a = 2 * pi * (k + .5) / 10
        b.tube('Bark', [(sin(a) * 1.6, -cos(a) * 1.6, 2.25), (sin(a) * 2.35, -cos(a) * 2.35, 1.66)], [.035, .035], 6)


def stage(b, rng):
    b.box('Floor', (6.4, 4.6, .10), (0, .4, -.055))
    for k in range(5):
        b.box(('Pink Light', 'Blue Light')[k % 2], (6.4, .035, .012), (0, -1.9 + k * 1.15, -.004))
    y, w, h = 2.5, 3.0, 3.5

    def truss(a, c):
        a, c = Vector(a), Vector(c)
        d = (c - a).normalized()
        side = d.cross((0, 1, 0)).normalized() * .13
        deep = Vector((0, .13, 0))
        corners = [side + deep, side - deep, -side - deep, -side + deep]
        for o in corners:
            b.tube('Metal', [a + o, c + o], [.022, .022], 6)
        n = round((c - a).length / .35)
        for i in range(n):
            p, q = a.lerp(c, i / n), a.lerp(c, (i + 1) / n)
            for j in range(4):
                b.tube('Metal', [p + corners[j], q + corners[(j + 1) % 4]], [.012, .012], 4)
    truss((-w, y, 0), (-w, y, h))
    truss((w, y, 0), (w, y, h))
    truss((-w - .13, y, h), (w + .13, y, h))
    for i in range(6):
        x = -2.4 + i * .96
        aim = Vector((-x * .10, -.62, -.78)).normalized()
        p = Vector((x, y - .10, h - .22))
        b.tube('Black', [p, p + aim * .30], [.09, .13], 12)
        b.tube(('Pink Light', 'Blue Light', 'Gold Light')[i % 3], [p + aim * .30, p + aim * .31], [.115, .115], 12)
    for s in (-1, 1):
        for k, z in enumerate((.45, 1.32)):
            b.box('Black', (.72, .62, .84), (s * 2.35, 2.0, z))
            b.tube('Metal', [(s * 2.35, 1.685, z - .12), (s * 2.35, 1.66, z - .12)], [.25, .23], 20)
            b.tube('Black', [(s * 2.35, 1.662, z - .12), (s * 2.35, 1.640, z - .12)], [.20, .07], 20)
            b.tube('Metal', [(s * 2.35, 1.685, z + .27), (s * 2.35, 1.66, z + .27)], [.09, .08], 16)


def ground(b, rng):
    n, rings = 64, 8
    rows = [[b.bm.verts.new((cos(2 * pi * k / n) * 14 * (i / rings) ** 1.2, sin(2 * pi * k / n) * 14 * (i / rings) ** 1.2,
                             -.012 - .0 * i)) for k in range(n)] for i in range(1, rings + 1)]
    faces = [b.bm.faces.new(rows[0])]
    faces += [b.bm.faces.new((p[k], q[k], q[(k + 1) % n], p[(k + 1) % n]))
              for p, q in zip(rows, rows[1:]) for k in range(n)]
    for i, row in enumerate(rows[4:]):      # gentle rise far from the cast
        for v in row:
            v.co.z += .06 * (i + 1) * noise.noise(v.co * .35)
    b.paint(faces, 'Grass', True)


MAKERS = dict(PALM=palm, CABIN=cabin, HUT=hut, TREE=tree, BUSH=bush, ROCKS=rocks, STAGE=stage, GROUND=ground)


def width_of(objects):
    xs = [(o.matrix_world @ Vector(c)).x for o in objects if o.type == 'MESH' for c in o.bound_box]
    return min(xs), max(xs)


def free_x(context, width):
    """A clear place beside the scenery that already stands behind the cast."""
    taken = [width_of([o]) for o in context.scene.objects
             if o.get(TAG) and o.type == 'MESH' and o.get('figden_backdrop')]
    x, side = 0.0, 1
    for k in range(200):
        x = side * ((k + 1) // 2) * .5
        if all(x + width / 2 < a or x - width / 2 > c for a, c in taken):
            return x
        side = -side
    return x


def add(context, key):
    label, _, y = ITEMS[key]
    b = Build()
    MAKERS[key](b, random.Random(7))
    obj = bpy.data.objects.new(label, b.finish(label))
    obj[TAG] = key
    context.scene.collection.objects.link(obj)
    if y:
        lo, hi = width_of([obj])
        obj.location = free_x(context, hi - lo + .3) - (lo + hi) / 2, y, 0
        obj['figden_backdrop'] = True
    context.view_layer.update()
    return obj
