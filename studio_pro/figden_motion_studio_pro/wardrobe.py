# SPDX-License-Identifier: GPL-3.0-or-later
"""Clothes that are made to measure from the character's own body, with cloth physics.

Tops, trousers and beanies are cut from a copy of the body surface, eased outwards and
smoothed, so they fit any shape and inherit its skin weights. Skirts and shoes are
lofted around the body. All geometry is worked out in body space (see rigmap.body_axes).
"""
import math
import os
from collections import OrderedDict
import bmesh
import bpy
import numpy as np
from mathutils import Vector
from mathutils.bvhtree import BVHTree
from mathutils.interpolate import poly_3d_calc
from mathutils.kdtree import KDTree
from .rigging import find_armature, object_mode, visible_copy
from .rigmap import SIDES
from .solver import SIGN, Skeleton
from .styles import DETAILS, HOOD, STYLES

TAG = 'figden_garment'
PROXY = 'figden_proxy'
PIN = 'FIGDEN Pin'
NORMAL_HEAD = .135       # head height / body height of a realistic adult
LOOSE = 'FIGDEN Loose'
COVER = 'FIGDEN Cover '
SMOOTH = 'FIGDEN Thickness'


# mass, stretch stiffness, shear, bending, roughness
FABRICS = OrderedDict((
    ('COTTON', ('Cotton', 'Everyday fabric', .30, 15, 15, .5, .85)),
    ('SILK', ('Silk', 'Light and flowing', .15, 5, 5, .05, .52)),
    ('DENIM', ('Denim', 'Heavy with stiff folds', 1.0, 40, 25, 10, .9)),
    ('LEATHER', ('Leather', 'Stiff, few folds', .40, 80, 80, 150, .4)),
    ('WOOL', ('Wool', 'Soft and heavy', .50, 20, 15, 3, .95)),
))
FABRIC_ITEMS = [(k, f[0], f[1]) for k, f in FABRICS.items()]

def smoothstep(x):
    x = np.clip(x, 0, 1)
    return x * x * (3 - 2 * x)


# -- Measuring the body ----------------------------------------------------------
class Body:
    """A clean rest-pose copy of the visible body, in body space, sorted into regions."""
    def __init__(self, context, mesh, rig):
        self.mesh, self.rig = mesh, rig
        self.skel = sk = Skeleton(rig)
        self.to_body = (sk.inv.to_4x4() @ rig.matrix_world.inverted() @ mesh.matrix_world)
        self.data, self.ids = visible_copy(context, mesh, keep_id=True)
        self.data.transform(self.to_body)
        n = len(self.data.vertices)
        co = np.empty(n * 3, np.float32)
        self.data.vertices.foreach_get('co', co)
        self.co = co.reshape(-1, 3).astype(float)
        self.names = {g.index: g.name for g in mesh.vertex_groups}
        self.region_of = self._regions()
        self.region = np.array([self.classify(v.groups) for v in self.data.vertices])
        self.H = sk.head
        # Millimetres in body-space units, from the character's own size (1.7 m adult).
        self.height = float(self.co[:, 2].max() - self.co[:, 2].min())
        self.mm = self.height / 1700
        self.world = self.height * (rig.matrix_world.to_scale().z)
        self.soft = self._smooth(14)
        self._drape()
        self.focus()
        self.under = []     # trees of garments worn beneath the one being made
        if not (self.region != '').any():
            raise ValueError('This character is not bound to its rig. '
                             'Select the body and use Bind Selected Meshes')

    def free(self):
        bpy.data.meshes.remove(self.data)

    def _drape(self):
        """Fabric spans small anatomy instead of tracing it: average the front of the torso
        over an area, and cut garments from that calmer surface."""
        torso = np.nonzero(self.region == 'torso')[0]
        self.fabric = self.co.copy()
        if len(torso) > 20:
            middle = self.co[torso, 1].mean()
            front = torso[self.co[torso, 1] < middle]
            area = np.zeros(len(self.co))
            for p in self.data.polygons:
                area[list(p.vertices)] += p.area / len(p.vertices)
            xz, y = self.co[front][:, [0, 2]], self.co[front, 1].copy()
            sigma = 17 * self.mm
            near = np.exp(-((xz[:, None] - xz[None]) ** 2).sum(2) / (2 * sigma ** 2)) * area[front]
            near /= near.sum(1, keepdims=True)
            for _ in range(2):
                y = near @ y
            w = smoothstep((middle - self.co[front, 1]) / (45 * self.mm))
            self.fabric[front, 1] += w * (y - self.co[front, 1])
            self.soft[front] = self.fabric[front]
            for i in front:
                self.data.vertices[int(i)].co = self.fabric[i]

    def focus(self, skip=()):
        """Build the surfaces that clothes are fitted to, leaving out some regions, so a
        hand hanging next to the hips is not mistaken for part of them."""
        out = {i for i, g in enumerate(self.region) if g.startswith(tuple(skip))} if skip else ()
        polys = [tuple(p.vertices) for p in self.data.polygons]
        self.face_ids = [i for i, p in enumerate(polys) if not any(v in out for v in p)]
        polys = [polys[i] for i in self.face_ids]
        self.tree = BVHTree.FromPolygons([Vector(c) for c in self.co], polys)
        self.soft_tree = BVHTree.FromPolygons([Vector(c) for c in self.soft], polys)

    def _smooth(self, rounds):
        """Body without small anatomy: what fabric rests on."""
        e = np.empty(len(self.data.edges) * 2, np.int32)
        self.data.edges.foreach_get('vertices', e)
        e, co = e.reshape(-1, 2), self.co.copy()
        count = np.maximum(np.bincount(e.ravel(), minlength=len(co)), 1)[:, None]
        for _ in range(rounds):
            for step in (.6, -.63):     # shrink then regrow: keeps limbs at full thickness
                total = np.zeros_like(co)
                np.add.at(total, e[:, 0], co[e[:, 1]])
                np.add.at(total, e[:, 1], co[e[:, 0]])
                co += step * (total / count - co)
        return co

    def _regions(self):
        """{vertex group name: region}: every bone belongs to its nearest known body part."""
        bones, m = self.rig.data.bones, self.skel.map
        slot = {b: s for s, b in m.items()}
        neck, b = set(), bones[m['head']].parent
        while b and b.name != m['chest']:
            neck.add(b.name)
            b = b.parent
        out = {}
        for bone in bones:
            b = bone
            while b and b.name not in slot and b.name not in neck:
                b = b.parent
            s = 'neck' if b and b.name in neck else slot.get(b.name, '') if b else 'hips'
            if s in ('hips', 'chest') or s.startswith('clavicle'):
                s = 'torso'
            out[bone.name] = s.replace('toe', 'foot')
        return out

    def classify(self, groups):
        total = {}
        for g in groups:
            r = self.region_of.get(self.names.get(g.group))
            if r:
                total[r] = total.get(r, 0) + g.weight
        return max(total, key=total.get) if total else ''

    def level(self, t):
        """Height between the hip joints (0) and the chest joint line (1)."""
        low = (self.H['thigh.L'].z + self.H['thigh.R'].z) / 2
        high = (self.H['upper_arm.L'].z + self.H['upper_arm.R'].z) / 2
        return low + (high - low) * t


# -- Cutting patterns from the body surface ---------------------------------------
class Cloth:
    """Working mesh of a garment in body space."""
    def __init__(self, body):
        self.body = body
        self.bm = bmesh.new()
        self.bm.from_mesh(body.data)
        self.deform = self.bm.verts.layers.deform.verify()
        self.id = self.bm.verts.layers.int.get('figden_id')
        self.edge = self.bm.verts.layers.float.new('figden_edge')     # neckline or hat rim
        self.stiff = self.bm.verts.layers.float.new('figden_stiff')   # collars, brims

    def region(self, v):
        total = {}
        for g, w in v[self.deform].items():
            r = self.body.region_of.get(self.body.names.get(g))
            if r:
                total[r] = total.get(r, 0) + w
        return max(total, key=total.get) if total else ''

    def keep(self, regions):
        """Drop everything outside the given regions."""
        drop = [v for v in self.bm.verts if self.region(v) not in regions]
        bmesh.ops.delete(self.bm, geom=drop, context='VERTS')

    def cut(self, point, normal, where):
        """Slice along a plane and discard the side the normal points to."""
        point, normal = Vector(point), Vector(normal).normalized()
        zone = {v for v in self.bm.verts if where(self.region(v), v.co)}
        faces = [f for f in self.bm.faces if any(v in zone for v in f.verts)]
        geom = list({e for f in faces for e in f.edges}) + faces + list(
            {v for f in faces for v in f.verts})
        if not geom:
            return
        tiny = 1e-5 * self.body.height
        bmesh.ops.bisect_plane(self.bm, geom=geom, dist=tiny, plane_co=point, plane_no=normal)
        drop = [v for v in self.bm.verts if (v.co - point).dot(normal) > tiny * 2
                and where(self.region(v), v.co)]
        bmesh.ops.delete(self.bm, geom=drop, context='VERTS')

    def slit(self, width, z0, slope, where):
        """Open the front: remove |x| < width + slope * (height above z0)."""
        mid = self.body.H['hips'].x
        zone = lambda r, c: where(r, c) and abs(c.x - mid) < .16 * self.body.height
        for k in (1, -1):
            n = Vector((k, 0, -slope)).normalized()
            faces = [f for f in self.bm.faces if any(zone(self.region(v), v.co) for v in f.verts)]
            geom = list({e for f in faces for e in f.edges}) + faces + list(
                {v for f in faces for v in f.verts})
            if geom:
                bmesh.ops.bisect_plane(self.bm, geom=geom, dist=1e-5 * self.body.height,
                                       plane_co=(mid + k * width, 0, z0), plane_no=n)
        tiny = 1e-4 * self.body.height
        drop = [v for v in self.bm.verts if abs(v.co.x - mid) < width + slope * (v.co.z - z0) - tiny
                and zone(self.region(v), v.co)]
        bmesh.ops.delete(self.bm, geom=drop, context='VERTS')

    def tag_edge(self, where):
        for v in self.bm.verts:
            if v.is_boundary and where(self.region(v), v.co):
                v[self.edge] = 1

    def grow(self, steps, factor=lambda co: (1, 1)):
        """Extrude the tagged edge step by step: collars, hoods, brims. steps in mm:
        (outward, up). factor(co) scales both around the edge."""
        mm = self.body.mm
        border = {v: [e.other_vert(v) for e in v.link_edges if e.is_boundary]
                  for v in self.bm.verts if v.is_boundary}
        tagged = {v for v in border if v[self.edge] > .99}
        # Merging vertices leaves small holes in the tag: close them (grow by 3, shrink by 3).
        for _ in range(3):
            tagged |= {o for v in tagged for o in border[v]}
        for _ in range(3):
            tagged -= {v for v in tagged if any(o not in tagged for o in border[v])}
        for v in tagged:
            v[self.edge] = 1
        rim = [e for e in self.bm.edges if e.is_boundary and all(v[self.edge] > .99 for v in e.verts)]
        if len(rim) < 6:
            return
        pts = [v.co for e in rim for v in e.verts]
        centre = (Vector(map(min, zip(*pts))) + Vector(map(max, zip(*pts)))) / 2
        for out, up in steps:
            made = bmesh.ops.extrude_edge_only(self.bm, edges=rim)['geom']
            new = {g for g in made if isinstance(g, bmesh.types.BMVert)}
            for v in new:
                v[self.edge] = v[self.stiff] = 1
                a = Vector((v.co.x - centre.x, v.co.y - centre.y, 0))
                a = a.normalized() if a.length > 1e-9 else Vector((0, -1, 0))
                fo, fu = factor(v.co)
                v.co += (a * out * fo + Vector((0, 0, up * fu))) * mm
            for f in {f for v in new for f in v.link_faces}:
                f.material_index = 1
            rim = [g for g in made if isinstance(g, bmesh.types.BMEdge) and g.is_boundary
                   and all(v in new for v in g.verts)]

    def tidy(self, target):
        """Keep the main piece, drop slivers, and refine until folds can form."""
        bm = self.bm
        bmesh.ops.delete(bm, geom=[v for v in bm.verts if not v.link_faces], context='VERTS')
        left, pieces = set(bm.verts), []
        while left:
            stack, piece = [left.pop()], set()
            while stack:
                v = stack.pop()
                piece.add(v)
                for e in v.link_edges:
                    o = e.other_vert(v)
                    if o in left:
                        left.discard(o)
                        stack.append(o)
            pieces.append(piece)
        if not pieces:
            raise ValueError('This garment does not fit the body: that area has no surface')
        big = max(pieces, key=len)
        # Off-the-shoulder sleeves are separate pieces; anything small is a scrap.
        bmesh.ops.delete(bm, geom=[v for p in pieces if len(p) < len(big) * .07 for v in p],
                         context='VERTS')
        bmesh.ops.dissolve_degenerate(bm, dist=target * .02, edges=bm.edges)
        # Merge the slivers a cut leaves right next to the hem.
        rim = [v for v in bm.verts if v.is_boundary]
        near = {o for v in rim for e in v.link_edges for o in e.verts}
        bmesh.ops.remove_doubles(bm, verts=list(near), dist=target * .22)
        for _ in range(3):
            long = [e for e in bm.edges if e.calc_length() > target * 1.9]
            if len(long) < len(bm.edges) * .08 or len(bm.verts) > 25000:
                break
            bmesh.ops.subdivide_edges(bm, edges=long, cuts=1, use_grid_fill=True)
        self.face_out()
        bm.verts.ensure_lookup_table()
        bm.verts.index_update()

    # -- Shaping
    def arrays(self):
        co = np.array([v.co for v in self.bm.verts])
        edges = np.array([[v.index for v in e.verts] for e in self.bm.edges])
        rim = np.array([v.is_boundary for v in self.bm.verts])
        return co, edges, rim

    def shape(self, layer, ease, rounds, lift=.35):
        """Smooth away anatomy, add room, then guarantee clearance from the skin."""
        co, edges, rim = self.arrays()
        inner = edges[~(rim[edges[:, 0]] & rim[edges[:, 1]])]
        outline = np.array([[v.index for v in e.verts] for e in self.bm.edges if e.is_boundary])

        def relax(co, factor=.5):
            total, count = np.zeros_like(co), np.zeros(len(co))
            for pairs, on_rim in ((inner, False), (outline, True)):
                if not len(pairs):
                    continue
                for a, b in ((0, 1), (1, 0)):
                    pick = rim[pairs[:, a]] == on_rim
                    np.add.at(total, pairs[pick, a], co[pairs[pick, b]])
                    np.add.at(count, pairs[pick, a], 1)
            good = count > 0
            out = co.copy()
            out[good] += factor * (total[good] / count[good, None] - co[good])
            return out

        for _ in range(rounds):
            co = relax(co)
        self.write(co)
        self.bm.normal_update()
        normal = np.array([v.normal for v in self.bm.verts])
        # Cloth hangs from the top of shoulders and hips, so room goes sideways, not up.
        normal[:, 2] *= lift
        co = co + normal * (layer + np.asarray(ease))[:, None]
        for _ in range(4):
            co = self.clear(relax(co, .35), layer)
        self.write(co)
        self.bm.normal_update()

    def face_out(self):
        """Point every face away from the body. Outer layers rely on this."""
        bmesh.ops.recalc_face_normals(self.bm, faces=self.bm.faces)
        # That can leave whole areas the wrong way round. Where the answer is clear, compare with the body...
        turn, sure = set(), set()
        for f in self.bm.faces:
            if any(v[self.stiff] for v in f.verts):
                continue
            hit, n, _, _ = self.body.soft_tree.find_nearest(f.calc_center_median())
            d = n.dot(f.normal) if hit is not None else 0
            if abs(d) > .4:
                sure.add(f)
                if d < 0:
                    turn.add(f)
        # ...and let the others, such as armpits and collars, agree with their neighbours.
        edge = list(sure)
        while edge:
            new = []
            for f in edge:
                for loop in f.loops:
                    other = loop.link_loop_radial_next
                    g = other.face
                    if g not in sure and len(loop.edge.link_faces) == 2:
                        sure.add(g)
                        new.append(g)
                        if (other.vert is loop.vert) != (f in turn):       # neighbours run along an edge in opposite directions
                            turn.add(g)
            edge = new
        bmesh.ops.reverse_faces(self.bm, faces=list(turn))

    def weld(self, dist):
        """Clearing the skin can squash points together, and edges with no length make
        cloth physics explode. Merge them."""
        bmesh.ops.remove_doubles(self.bm, verts=self.bm.verts, dist=dist)
        bmesh.ops.dissolve_degenerate(self.bm, dist=dist * .5, edges=self.bm.edges)
        loose = [v for v in self.bm.verts if not v.link_faces]
        bmesh.ops.delete(self.bm, geom=loose, context='VERTS')
        self.bm.verts.ensure_lookup_table()
        self.bm.verts.index_update()

    def clear(self, co, layer):
        """Push points that are inside, or too close to, the body back out."""
        body = self.body
        out = co.copy()
        surfaces = [(body.soft_tree, layer, None), (body.tree, layer * .4, None)]
        surfaces += [(tree, 7 * body.mm, 45 * body.mm) for tree in body.under]
        for tree, gap, limit in surfaces:
            for i, c in enumerate(out):
                p = Vector(c)
                hit, n, _, dist = tree.find_nearest(p) if limit is None else \
                    tree.find_nearest(p, limit)
                if hit is not None and ((p - hit).dot(n) < 0 or dist < gap):
                    out[i] = hit + n * gap
        return out

    def finish(self, name):
        """Hand over a plain mesh and its skin weights; frees the working mesh."""
        body, bm = self.body, self.bm
        # Helper, mask and shape groups of the body are dropped by rebuilding the weights.
        rows = [{body.names[i]: w for i, w in v[self.deform].items()
                 if body.names.get(i) in body.region_of and w > .001} for v in bm.verts]
        bm.verts.layers.int.remove(bm.verts.layers.int['figden_id'])
        for n in ('figden_edge', 'figden_stiff'):
            bm.verts.layers.float.remove(bm.verts.layers.float[n])
        bm.verts.layers.deform.remove(bm.verts.layers.deform.active)
        mesh = bpy.data.meshes.new(name)
        bm.to_mesh(mesh)
        bm.free()
        return mesh, smooth_weights(rows, [tuple(p.vertices) for p in mesh.polygons], 2)

    def write(self, co):
        for v, c in zip(self.bm.verts, co):
            v.co = c


def limb_point(body, s, chain, t):
    """Point and direction at fraction t along a limb, e.g. shoulder to wrist."""
    a, b, c = (body.H[f'{n}.{s}'] for n in chain)
    first, second = (b - a).length, (c - b).length
    d = t * (first + second)
    if d <= first:
        return a + (b - a) * (d / first), (b - a).normalized()
    return b + (c - b) * ((d - first) / second), (c - b).normalized()


ARM, LEG = ('upper_arm', 'forearm', 'hand'), ('thigh', 'shin', 'foot')


def outline(points, centre, count):
    """Radius of the convex outline of 2D points, seen from centre, at `count` angles."""
    ang = np.linspace(0, 2 * np.pi, count, endpoint=False)
    u = np.stack([np.cos(ang), np.sin(ang)], 1)
    support = ((points - centre) @ u.T).max(0)
    near = np.cos(ang[:, None] - ang[None])
    with np.errstate(divide='ignore', invalid='ignore'):
        r = np.where(near > .05, support[None] / near, np.inf)
    return np.maximum(r.min(1), 1e-4), u


# -- Weights ------------------------------------------------------------------------
def sample_weights(body, points):
    """Skin weights of the closest skin point for each position: [{bone: weight}]."""
    vs, polys = body.data.vertices, body.data.polygons
    out = []
    for p in points:
        hit, _, face, _ = body.tree.find_nearest(Vector(p))
        idx = list(polys[body.face_ids[face]].vertices)
        mix = poly_3d_calc([vs[i].co for i in idx], hit)
        total = {}
        for i, m in zip(idx, mix):
            for g in vs[i].groups:
                n = body.names.get(g.group)
                if n in body.region_of and g.weight * m > 0:
                    total[n] = total.get(n, 0) + g.weight * m
        out.append(total)
    return out


def smooth_weights(rows, faces, rounds):
    names = sorted({n for r in rows for n in r})
    col = {n: i for i, n in enumerate(names)}
    W = np.zeros((len(rows), len(names)))
    for i, r in enumerate(rows):
        for n, w in r.items():
            W[i, col[n]] = w
    pairs = np.array(sorted({tuple(sorted((f[k], f[k - 1]))) for f in faces for k in range(len(f))}))
    for _ in range(rounds):
        total, count = W.copy(), np.ones(len(W))
        for a, b in ((0, 1), (1, 0)):
            np.add.at(total, pairs[:, a], W[pairs[:, b]])
            np.add.at(count, pairs[:, a], 1)
        W = total / count[:, None]
    return [{names[j]: r[j] for j in np.nonzero(r > .005)[0]} for r in W]


def skirt_weights(body, verts, waist_z, drop, share=.55):
    """Hips at the waist, progressively sharing the thighs' movement further down."""
    m = body.skel.map
    mid = body.H['hips'].x
    wide = abs(body.H['thigh.L'].x - body.H['thigh.R'].x) * 1.3
    rows = []
    for x, _, z in verts:
        t = float(smoothstep((waist_z - z) / drop))
        left = float(smoothstep((x - mid) / wide + .5))
        rows.append({m['hips']: 1 - share * t, m['thigh.L']: share * t * left,
                     m['thigh.R']: share * t * (1 - left)})
    return rows


def set_weights(obj, rows):
    groups = {}
    for i, r in enumerate(rows):
        total = sum(r.values()) or 1
        for n, w in r.items():
            if n not in groups:
                groups[n] = obj.vertex_groups.get(n) or obj.vertex_groups.new(name=n)
            groups[n].add([i], w / total, 'REPLACE')


# -- Turning geometry into a worn garment ---------------------------------------------
def garments(rig):
    return [o for o in bpy.data.objects if o.get(TAG) and find_armature(o) == rig]


def cloth_modifier(obj):
    return next((m for m in obj.modifiers if m.type == 'CLOTH'), None)


def last_frames(scene, obj):
    """Physics must cover the same frames as the animation. Also clears a stale cache."""
    m = cloth_modifier(obj)
    if m:
        m.point_cache.frame_start = scene.frame_start
        m.point_cache.frame_end = max(scene.frame_end, scene.frame_start + 1)


def proxy_of(rig):
    return next((o for o in bpy.data.objects if o.get(PROXY) and find_armature(o) == rig), None)


def make_proxy(context, body):
    """Invisible, simplified body for the cloth to collide with.

    Lighter than the real body, so physics runs faster. Hands and forearms are left out:
    arms swinging past the hips would otherwise snag clothes and drag them off.
    """
    if proxy_of(body.rig):
        return
    bm = bmesh.new()
    bm.from_mesh(body.data)
    bm.verts.ensure_lookup_table()
    for v, c in zip(bm.verts, body.soft):
        v.co = c
    skip = [bm.verts[i] for i, g in enumerate(body.region) if g.startswith(('forearm', 'hand'))]
    bmesh.ops.delete(bm, geom=skip, context='VERTS')
    bmesh.ops.holes_fill(bm, edges=[e for e in bm.edges if e.is_boundary], sides=0)
    bmesh.ops.triangulate(bm, faces=bm.faces)
    mesh = bpy.data.meshes.new('FIGDEN Body')
    bm.to_mesh(mesh)
    bm.free()
    mesh.transform(body.to_body.inverted())
    obj = bpy.data.objects.new(f'{body.rig.name} FIGDEN Body', mesh)
    context.scene.collection.objects.link(obj)
    obj.matrix_world = body.mesh.matrix_world.copy()
    obj[PROXY] = True
    if len(mesh.polygons) > 7000:       # thin out before weighting: it only happens once
        m = obj.modifiers.new('Thin', 'DECIMATE')
        m.ratio = 7000 / len(mesh.polygons)
        context.view_layer.update()
        dg = context.evaluated_depsgraph_get()
        thin = bpy.data.meshes.new_from_object(obj.evaluated_get(dg), depsgraph=dg)
        obj.modifiers.clear()
        obj.data = thin
        bpy.data.meshes.remove(mesh)
    obj.vertex_groups.clear()
    set_weights(obj, sample_weights(body, [body.to_body @ v.co for v in obj.data.vertices]))
    world = obj.matrix_world.copy()
    obj.parent = body.rig
    obj.matrix_world = world
    obj.modifiers.new('Armature', 'ARMATURE').object = body.rig
    obj.modifiers.new('FIGDEN Collision', 'COLLISION')
    k = body.world / 1.7
    context.view_layer.update()
    col = obj.collision
    col.thickness_outer, col.thickness_inner = max(.003 * k, .001), .05 * k
    col.cloth_friction, col.damping = 6, .6
    obj.hide_render = True
    obj.display_type = 'BOUNDS'
    obj.hide_select = True
    obj.hide_set(True)


def set_physics(context, obj, fabric, pin, size, gap):
    """Cloth simulation that starts from the animated position of the garment."""
    k = size / 1.7      # world scale: distances grow with the character
    group = obj.vertex_groups.get(PIN) or obj.vertex_groups.new(name=PIN)
    for i, w in enumerate(pin):
        group.add([i], float(w), 'REPLACE')
    m = obj.modifiers.new('FIGDEN Cloth', 'CLOTH')
    m.settings.quality = 5
    m.settings.tension_damping = m.settings.compression_damping = m.settings.shear_damping = 5
    m.settings.air_damping = 1.5
    m.settings.vertex_group_mass = PIN
    m.settings.pin_stiffness = 1
    c = m.collision_settings
    c.use_collision, c.collision_quality = True, 2
    c.distance_min = max(gap * k, .001)     # outer layers rest further from the skin
    c.use_self_collision = False
    set_fabric(obj, fabric)
    last_frames(context.scene, obj)
    show_physics(context.scene, [obj])


def set_fabric(obj, fabric):
    m = cloth_modifier(obj)
    if m:
        s = m.settings
        s.mass = FABRICS[fabric][2]
        s.tension_stiffness = s.compression_stiffness = FABRICS[fabric][3]
        s.shear_stiffness, s.bending_stiffness = FABRICS[fabric][4:6]


def tuck_hair(body):
    """Hide the hair that is under a hat."""
    hats = [o for o in garments(body.rig) if style_of(o) and style_of(o).kind == 'HAT']
    for hair in [o for o in body.rig.children if o.get('figden_part') == 'hair']:
        for m in [m for m in hair.modifiers if m.name.startswith(COVER)]:
            hair.modifiers.remove(m)
        for g in [g for g in hair.vertex_groups if g.name.startswith(COVER)]:
            hair.vertex_groups.remove(g)
        if not hats:
            continue
        count = {}
        for p in hats[0].data.polygons:
            for e in p.edge_keys:
                count[e] = count.get(e, 0) + 1
        rim = np.array([body.to_body @ hats[0].data.vertices[i].co
                        for e, n in count.items() if n == 1 for i in e])
        if len(rim) < 6:
            continue
        # The hat's opening as a tilted plane: z = a*x + b*y + c
        fit = np.linalg.lstsq(np.column_stack([rim[:, :2], np.ones(len(rim))]), rim[:, 2], rcond=None)[0]
        hidden = []
        for v in hair.data.vertices:
            p = body.to_body @ v.co
            if p.z > fit[0] * p.x + fit[1] * p.y + fit[2] + 6 * body.mm:
                hidden.append(v.index)
        if hidden:
            name = COVER + 'Hair'
            hair.vertex_groups.new(name=name).add(hidden, 1, 'REPLACE')
            m = hair.modifiers.new(name, 'MASK')
            m.vertex_group, m.invert_vertex_group = name, True


def hide_skin(body, obj, ids):
    """Mask skin that is safely underneath, so it can never poke through."""
    ids = [int(i) for i in ids]
    if not ids:
        return
    name = COVER + obj.name
    group = body.mesh.vertex_groups.new(name=name)
    group.add(ids, 1, 'REPLACE')
    m = body.mesh.modifiers.new(name, 'MASK')
    m.vertex_group, m.invert_vertex_group = group.name, True
    m.show_expanded = False
    obj['figden_cover'] = group.name


def covered(body, cl):
    """Original body vertices under the garment, staying clear of its edges."""
    rim = [v.co for v in cl.bm.verts if v.is_boundary]
    tree = KDTree(len(rim))
    for i, c in enumerate(rim):
        tree.insert(c, i)
    tree.balance()
    # New vertices along a cut get a blended id, so the position has to match as well.
    alive = {}
    for v in cl.bm.verts:
        alive.setdefault(v[cl.id], []).append(v.co.copy())
    return [i for i, c in zip(body.ids, body.fabric)
            if any((q - Vector(c)).length < body.mm for q in alive.get(int(i), ()))
            and tree.find(Vector(c))[2] > 45 * body.mm]


def finish(context, body, style, mesh, rows, color, fabric, pin, loose):
    """Create the object, attach it to the rig and add physics."""
    size = np.ptp(np.array([v.co for v in mesh.vertices]), axis=0) / body.height * 1.7
    mesh.transform(body.to_body.inverted())
    mesh.name = style.label
    obj = bpy.data.objects.new(f'{body.rig.name} {style.label}', mesh)
    (body.mesh.users_collection[0] if body.mesh.users_collection
     else context.scene.collection).objects.link(obj)
    obj.matrix_world = body.mesh.matrix_world.copy()
    obj[TAG] = style.key
    set_weights(obj, rows)
    for p in mesh.polygons:
        p.use_smooth = True
    slots = [p.material_index for p in mesh.polygons]
    mesh.materials.clear()
    second = style.color2 if style.color2 != style.color else tuple(c * .75 for c in color)
    mesh.materials.append(fabric_material(f'FIGDEN {style.label}', color, second, fabric,
                                          style.pattern, tuple(size), style.key if style.key in DETAILS else None))
    mesh.materials.append(fabric_material(f'FIGDEN {style.label} Trim',
                                          second if not style.pattern or style.trim else color,
                                          second, fabric, None, size))
    mesh.polygons.foreach_set('material_index', slots)
    if loose is not None:
        obj.vertex_groups.new(name=LOOSE).add([int(i) for i in np.nonzero(loose)[0]], 1, 'REPLACE')
    dress_up(context, body, obj, fabric, pin, style.thick, loose is not None, gap_of(style))
    return obj


def dress_up(context, body, obj, fabric, pin, thickness=2.0, skirt=False, gap=.003):
    world = obj.matrix_world.copy()
    obj.parent = body.rig
    obj.matrix_world = world
    arm = obj.modifiers.new('Armature', 'ARMATURE')
    arm.object = body.rig
    if pin is not None or skirt:
        make_proxy(context, body)
    if skirt:       # lift the fabric over a raised leg before physics takes over
        push = obj.modifiers.new('FIGDEN Past Knees', 'SHRINKWRAP')
        push.target = proxy_of(body.rig)
        push.wrap_method, push.wrap_mode = 'PROJECT', 'ON_SURFACE'
        push.use_positive_direction, push.use_negative_direction = True, False
        push.cull_face = 'FRONT'        # only stop where the leg ends, not where it begins
        push.project_limit = .12 * body.height
        push.offset = 12 * body.mm
        push.vertex_group = LOOSE
        wrap = obj.modifiers.new('FIGDEN Over Legs', 'SHRINKWRAP')
        wrap.target = proxy_of(body.rig)
        wrap.wrap_method, wrap.wrap_mode = 'NEAREST_SURFACEPOINT', 'OUTSIDE'
        wrap.offset = 13 * body.mm
        wrap.vertex_group = LOOSE
    if pin is not None:
        set_physics(context, obj, fabric, pin, body.world, gap)
    solid = obj.modifiers.new(SMOOTH, 'SOLIDIFY')
    scale = max(obj.matrix_world.to_scale().z, 1e-9)
    solid.thickness = thickness / 1000 * body.world / 1.7 / scale
    solid.offset = 1
    obj.update_tag()


def take_off(rig, obj):
    """Remove one garment and give the skin underneath back."""
    name = obj.get('figden_cover')
    for mesh in [o for o in bpy.data.objects if o.type == 'MESH' and find_armature(o) == rig]:
        for m in [m for m in mesh.modifiers if name and m.type == 'MASK' and m.vertex_group == name]:
            mesh.modifiers.remove(m)
        if name and name in mesh.vertex_groups:
            mesh.vertex_groups.remove(mesh.vertex_groups[name])
    if obj[TAG] == 'CUSTOM':        # the user's own work: let go of it, never delete it
        for m in [m for m in obj.modifiers if m.name.startswith(('FIGDEN', 'Armature'))]:
            obj.modifiers.remove(m)
        world = obj.matrix_world.copy()
        obj.parent = None
        obj.matrix_world = world
        del obj[TAG]
        data = None
    else:
        data = obj.data
        bpy.data.objects.remove(obj)
    if data and data.users == 0:
        mats = [m for m in data.materials if m]
        bpy.data.meshes.remove(data)
        for m in mats:
            if m.users == 0:
                bpy.data.materials.remove(m)
    for hair in [o for o in rig.children if o.get('figden_part') == 'hair']:
        if not any(style_of(o) and style_of(o).kind == 'HAT' for o in garments(rig)):
            for m in [m for m in hair.modifiers if m.name.startswith(COVER)]:
                hair.modifiers.remove(m)
    left = garments(rig)
    proxy = proxy_of(rig)
    if proxy and not any(cloth_modifier(o) or LOOSE in o.vertex_groups for o in left):
        data = proxy.data
        bpy.data.objects.remove(proxy)
        bpy.data.meshes.remove(data)


# -- Patterns -------------------------------------------------------------------------
class Cut:
    """Shared measurements for one garment."""
    def __init__(self, body, style, length):
        self.body, self.style, self.length, self.cut = body, style, length, style.cut
        torso = body.co[body.region == 'torso']
        chest = torso[np.abs(torso[:, 2] - body.level(.7)) < 40 * body.mm]
        chest = chest if len(chest) > 4 else torso
        self.mid_y = (chest[:, 1].min() + chest[:, 1].max()) / 2

    def front(self, z_min):
        return lambda r, c: (c.y < self.mid_y and c.z > z_min
                             and r in ('torso', 'neck', 'head', 'thigh.L', 'thigh.R'))


def cut_top(body, m, hem_z):
    cut, H = m.cut, body.H
    sleeve, neck = cut.get('sleeve', .36), cut.get('neck', .40)
    if 0 < sleeve < .9:
        sleeve = min(sleeve * m.length, .96)
    cl = Cloth(body)
    arms = {f'{p}.{s}' for s in SIDES for p in ARM}
    legs = {f'{p}.{s}' for s in SIDES for p in LEG}
    thighs = legs if 'leg' in cut else {f'thigh.{s}' for s in SIDES}
    cl.keep({'torso', 'neck', 'head'} | arms | thighs)
    shoulder = (H['upper_arm.L'] + H['upper_arm.R']) / 2
    half = abs(H['upper_arm.L'].x - shoulder.x)
    if 'off' in cut:        # off the shoulder or strapless: a level cut all the way round
        z = body.level(cut['off'])
        cl.cut((0, 0, z), (0, 0, 1), lambda r, c: True)
        cl.tag_edge(lambda r, c: abs(c.z - z) < body.mm)
    else:
        # Measured on the skin: rigs disagree about where the neck and head joints are.
        out = np.abs(body.co[:, 0] - shoulder.x)
        near = ((out > half * .72) & (out < half * .95) & (body.co[:, 2] < H['head'].z)
                & np.isin(body.region, ('torso', 'upper_arm.L', 'upper_arm.R')))
        top = body.co[near, 2].max() if near.any() else shoulder.z
        wide = .72 if neck >= .2 else .60
        base = Vector((shoulder.x, shoulder.y, top + (.008 + (neck - .30) * .10) * body.height))
        cl.cut(base, (0, -.42, 1), lambda r, c: r in ('neck', 'head') or (
            r == 'torso' and c.z > body.level(.78) and abs(c.x - shoulder.x) < half * wide))
        if 'vee' in cut:
            z = body.level(.98 - cut['vee'])
            cl.slit(0, z, .055 * body.height / (body.level(1.05) - z), m.front(z))
        cl.tag_edge(lambda r, c: r in ('torso', 'neck') and c.z > body.level(.35))
    for s in SIDES:
        side = {f'{p}.{s}' for p in ARM}
        if sleeve > 0:
            p, d = limb_point(body, s, ARM, sleeve)
            cl.cut(p, d, lambda r, c: r in side)
        else:       # armhole: a slanted cut around the shoulder joint
            sh, k = H[f'upper_arm.{s}'], SIGN[s]
            p = Vector((shoulder.x + (sh.x - shoulder.x) * cut.get('strap', .90), sh.y, sh.z))
            cl.cut(p, (k, 0, .22), lambda r, c: r in side or (
                r == 'torso' and (c.x - shoulder.x) * k > 0 and c.z > body.level(.62)))
            cl.keep({'torso', 'neck', 'head'} | arms - side | thighs | {f'upper_arm.{s}'})
    if 'open' in cut:
        a, b = (w * body.mm for w in cut['open'])
        z = body.level(-.1)
        cl.slit(b, z, (a - b) / (body.level(1) - z), m.front(body.level(-.5)))
    if 'leg' in cut:        # one piece: trouser legs instead of a hem
        for s in SIDES:
            p, d = limb_point(body, s, LEG, min(cut['leg'] * m.length, .97))
            side = {f'{q}.{s}' for q in LEG}
            cl.cut(p, d, lambda r, c: r in side)
    else:
        cl.cut((0, 0, hem_z), (0, 0, -1), lambda r, c: r not in arms)
    return cl


def cut_bottom(body, m):
    cl = Cloth(body)
    cl.keep({'torso'} | {f'{p}.{s}' for s in SIDES for p in LEG})
    for s in SIDES:
        p, d = limb_point(body, s, LEG, min(m.cut['leg'] * m.length, .97))
        side = {f'{p}.{s}' for p in LEG}
        cl.cut(p, d, lambda r, c: r in side)
    cl.cut((0, 0, body.level(m.cut['waist'])), (0, 0, 1), lambda r, c: r == 'torso')
    return cl


def cut_hat(body, m):
    cl = Cloth(body)
    cl.keep({'head', 'neck'})
    top = max(c[2] for c, r in zip(body.co, body.region) if r == 'head')
    # Cartoon characters have much bigger heads for their height.
    big = max(body.rig.get('figden_head', NORMAL_HEAD) / NORMAL_HEAD, .5)
    skull = body.co[(body.region == 'head') & (body.co[:, 2] > top - .06 * big * body.height)]
    middle = (skull[:, 1].min() + skull[:, 1].max()) / 2
    face = Vector((body.H['head'].x, middle, top - m.cut.get('level', .062) * big * body.height))
    n = Vector((0, -.30 if 'flat' not in m.cut else -.1, -1)).normalized()
    cl.cut(face, n, lambda r, c: True)
    cl.tag_edge(lambda r, c: abs((c - face).dot(n)) < body.mm)
    if m.cut.get('band'):
        cl.cut(face - n * 46 * big * body.mm, -n, lambda r, c: True)
    return cl


def collar(cl, m, kind):
    """Add a collar, hood or brim to the tagged edge."""
    edge = [v.co for v in cl.bm.verts if v[cl.edge] > .99 and v.is_boundary]
    if not edge:
        return
    lo, hi = Vector(map(min, zip(*edge))), Vector(map(max, zip(*edge)))
    back = lambda c: float(smoothstep((c.y - lo.y) / max(hi.y - lo.y, 1e-9)))
    high = lambda c: float(np.clip((c.z - lo.z) / max(hi.z - lo.z, 1e-9), 0, 1))
    if kind == HOOD:        # lying on the back, open at the front
        cl.grow(((8, 22), (26, 12), (30, -18), (10, -38), (-10, -40)),
                lambda c: (.25 + .75 * back(c), .30 + .70 * back(c)))
    elif kind == 'PEAK':
        cl.grow(((24, -3), (24, -5), (22, -7)),
                lambda c: (max(0, 1 - back(c) * 3) ** .6, 1) if back(c) < .33 else (.12, .2))
    elif kind == 'COWBOY':      # wide brim, rolled up at the sides
        mid, half = (lo.x + hi.x) / 2, max((hi.x - lo.x) / 2, 1e-9)
        side = lambda c: float(smoothstep((abs(c.x - mid) / half - .35) / .65))
        cl.grow(((22, 6), (22, 15), (17, 20)), lambda c: (1 - .25 * side(c), side(c) * 1.25 - .2))
    elif kind == 'SHIRT':       # stands up, folds over and ends in two points
        mid, mm = cl.body.H['hips'].x, cl.body.mm
        ends = lambda c: float(1 - smoothstep((c.y - lo.y) / (55 * mm))) * float(1 - smoothstep((abs(c.x - mid) - 25 * mm) / (45 * mm)))
        up = lambda c: .35 + .65 * high(c)
        cl.grow(((-1, 10), (0, 10)), lambda c: (1, up(c)))
        cl.grow(((5, 1),))
        cl.grow(((5, -13), (4, -13)), lambda c: (1 + .3 * ends(c), 1 + 1.0 * ends(c)))
    elif m.cut.get('vee', 0) > .1:
        cl.grow(kind, lambda c: (1, .25 + .75 * high(c)))
    else:
        cl.grow(kind)


# -- Lofted shapes ----------------------------------------------------------------------
def loft(rings, cap=False, skip=None):
    """Mesh from a stack of equally sized rings (top to bottom)."""
    n = len(rings[0])
    faces = [((i + 1) * n + j, (i + 1) * n + (j + 1) % n, i * n + (j + 1) % n, i * n + j)
             for i in range(len(rings) - 1) for j in range(n)
             if skip is None or not (skip[j] or skip[(j + 1) % n])]
    if cap:
        faces.append(tuple(range((len(rings) - 1) * n, len(rings) * n))[::-1])
    return np.vstack(rings), faces


def loft_skirt(body, m, waist_z, layer, start):
    cut = m.cut
    keep = np.isin(body.region, ['torso'] + [f'{p}.{s}' for s in SIDES for p in ('thigh', 'shin')])
    pts = body.co[keep]
    ankle = (body.H['foot.L'].z + body.H['foot.R'].z) / 2
    drop = (waist_z - ankle) * min(cut['length'] * m.length, .97)
    rows, count = int(np.clip(drop / (24 * body.mm), 6, 40)), 88
    band = pts[np.abs(pts[:, 2] - waist_z) < 15 * body.mm]
    if len(band) < 6:
        raise ValueError('The waist of this character could not be measured')
    centre = (band[:, :2].min(0) + band[:, :2].max(0)) / 2
    ang = np.linspace(0, 2 * np.pi, count, endpoint=False)
    flare, pleats, depth = cut['flare'] * body.mm, cut['pleats'], cut.get('depth', .4)
    widest, rings = np.zeros(count), []
    under = [np.array(c) for c in getattr(body, 'under_points', ())]
    for i in range(rows + 1):
        t = i / rows
        z = waist_z - drop * t
        r = np.zeros(count)
        for cloud, room in [(pts, layer)] + [(u, 7 * body.mm) for u in under]:
            near = cloud[np.abs(cloud[:, 2] - z) < 15 * body.mm] if len(cloud) else cloud
            if len(near) > 5:
                r0, u = outline(near[:, :2], centre, count)
                r = np.maximum(r, r0 + room)
        if flare > 20 * body.mm:
            widest = np.maximum(widest, r)
        else:       # close-fitting: follow the legs back in below the hips
            widest = np.maximum(widest * .985, r)
        fold = 1 + depth * np.cos(ang * pleats) * smoothstep((t - .1) / .9) if pleats else 1
        u = np.stack([np.cos(ang), np.sin(ang)], 1)
        grow = flare * t ** cut.get('curve', 1) * fold
        if 'tiers' in cut:          # each tier flares out over the top of the next
            grow = grow + 34 * body.mm * ((t * cut['tiers'] * .999) % 1) * fold
        rings.append(np.column_stack([centre + u * (widest + start + grow)[:, None],
                                      np.full(count, z)]))
    if 'slant' in cut or 'front' in cut:        # hem that rises to one side, or in front
        lean = np.cos(ang - (0 if 'slant' in cut else -np.pi / 2)) * .5 + .5
        reach = 1 - (cut.get('slant') or 1 - cut['front']) * lean ** 1.5
        stack, rows_at = np.array(rings), np.arange(rows + 1)
        rings = [np.column_stack([[np.interp(i * reach[j], rows_at, stack[:, j, axis])
                                   for j in range(count)] for axis in range(3)])
                 for i in range(rows + 1)]
    skip = None
    if 'open' in cut:
        width = cut['open'][1] * body.mm
        x, y = rings[0][:, 0] - centre[0], rings[0][:, 1] - centre[1]
        skip = (np.abs(x) < width) & (y < 0)
    verts, faces = loft(rings, skip=skip)
    ring = np.repeat(np.arange(rows + 1), count)
    if skip is not None:
        used = sorted({i for f in faces for i in f})
        new = {o: n for n, o in enumerate(used)}
        verts, ring = verts[used], ring[used]
        faces = [tuple(new[i] for i in f) for f in faces]
    return verts, faces, ring


def loft_shoe(body, s, layer, top_mm):
    mm, ankle = body.mm, body.H[f'foot.{s}']
    pts = body.co[np.isin(body.region, [f'foot.{s}', f'shin.{s}'])]
    foot = body.co[body.region == f'foot.{s}']
    if len(foot) < 12:
        raise ValueError('This character has no foot geometry to fit shoes on')
    sole = foot[:, 2].min()
    top = min(ankle.z + top_mm * mm, body.H[f'shin.{s}'].z - 25 * mm)
    step = ankle.z + 22 * mm
    count, rings, last = 44, [], None
    names = np.isin(body.region, [f'foot.{s}', f'shin.{s}'])
    pairs = np.array([e.vertices[:] for e in body.data.edges])
    pairs = pairs[names[pairs].all(1)]
    ends = body.co[pairs]

    def slice_at(z):
        """Where the leg crosses a level: exact, however few points the leg has."""
        a, b = ends[:, 0], ends[:, 1]
        hit = (a[:, 2] - z) * (b[:, 2] - z) < 0
        a, b = a[hit], b[hit]
        return a + (b - a) * ((z - a[:, 2]) / (b[:, 2] - a[:, 2]))[:, None]
    levels = list(np.linspace(top, step, max(2, int((top - step) / (22 * mm)) + 1))[:-1]) \
        if top > step + 20 * mm else []
    levels += list(np.linspace(min(top, step), sole, 14))
    foot_top = sole + (step - sole) * .4
    for z in levels:
        near = slice_at(z) if z > step else pts[np.abs(pts[:, 2] - z) < 7 * mm]
        if len(near) < 8:
            near = pts[np.argsort(np.abs(pts[:, 2] - z))[:16]]
        centre = (near[:, :2].min(0) + near[:, :2].max(0)) / 2
        r, u = outline(near[:, :2], centre, count)
        ring = centre + u * (r + layer)[:, None]
        # Never narrower than the row above, so the upper has no hollow under the instep.
        if last is not None and z < foot_top:
            grow, _ = outline(np.vstack([near[:, :2], last]), centre, count)
            ring = centre + u * np.maximum(r + layer * 1.4, grow * .985)[:, None]
        last = ring
        rings.append(np.column_stack([ring, np.full(count, z)]))
    rings.append(np.column_stack([last, np.full(count, sole - 3 * mm)]))
    verts, faces = loft(rings, cap=True)
    soles = [len(faces) - 1 - i for i in range(count * 3 + 1)]
    return verts, faces, soles, top


def make_sandal(body, s, straps=(.30, .50)):
    """A shaped sole and two straps over the foot."""
    mm = body.mm
    foot = body.co[body.region == f'foot.{s}']
    if len(foot) < 12:
        raise ValueError('This character has no foot geometry to fit shoes on')
    low, count = foot[:, 2].min(), 44
    flat = foot[foot[:, 2] < low + 22 * mm][:, :2]
    centre = (flat.min(0) + flat.max(0)) / 2
    r, u = outline(flat, centre, count)
    edge = centre + u * (r + 5 * mm)[:, None]
    ring = lambda z, k=1.0: np.column_stack([centre + (edge - centre) * k, np.full(count, z)])
    verts, faces = loft([ring(low - 2 * mm, .5), ring(low - 2 * mm), ring(low - 14 * mm)], cap=True)
    soles = list(range(len(faces)))
    verts, faces = list(verts), list(faces)
    y0, y1 = foot[:, 1].min(), foot[:, 1].max()
    for share in straps:
        rows = []
        for step in (-13, -4, 5, 14):
            y = y0 + (y1 - y0) * share + step * mm
            near = foot[np.abs(foot[:, 1] - y) < 9 * mm]
            if len(near) < 6:
                continue
            c = (near[:, [0, 2]].min(0) + near[:, [0, 2]].max(0)) / 2
            r, u = outline(near[:, [0, 2]], c, 28)
            p = c + u * (r + 5 * mm)[:, None]
            rows.append(np.column_stack([p[:, 0], np.full(28, y), np.maximum(p[:, 1], low - 4 * mm)]))
        if len(rows) > 1:
            v, f = loft(rows)
            faces += [tuple(i + len(verts) for i in reversed(q)) for q in f]
            verts += list(v)
    return np.array(verts), faces, soles, -1e9


def make_tie(body, m):
    """A strip resting on the front of the shirt."""
    mm, mid = body.mm, body.H['hips'].x
    neck = [v for v in body.co[(body.region == 'neck') | (body.region == 'torso')]
            if abs(v[0] - mid) < 25 * mm and v[1] < m.mid_y]
    # The neckline in front: the highest skin point there that still belongs to the chest.
    top = min(max((v[2] for v in neck if v[2] < body.level(1.08)), default=body.level(1)),
              body.level(1.06))
    bottom = body.level(.34)
    if not neck or bottom >= top:
        raise ValueError('The chest of this character could not be measured')
    trees = [body.soft_tree] + body.under
    widths = [15, 19, 13, 14, 16, 18, 20, 22, 24, 26, 28, 30, 31, 32, 24, 3]
    far = min(v[1] for v in body.co) - body.height
    verts, last = [], None
    for i, w in enumerate(widths):
        z = top + (bottom - top) * i / (len(widths) - 1)
        for x in (-w, 0, w):
            hits = [t.ray_cast(Vector((mid + x * mm, far, z)), Vector((0, 1, 0)))[0] for t in trees]
            ys = [h.y for h in hits if h is not None and h.y < m.mid_y + 30 * mm]
            y = min(ys) if ys else (last or m.mid_y)
            last = y
            verts.append((mid + x * mm, y - (13 if i < 2 and x == 0 else 9) * mm, z))
    faces = [(i * 3 + j, (i + 1) * 3 + j, (i + 1) * 3 + j + 1, i * 3 + j + 1)
             for i in range(len(widths) - 1) for j in range(2)]
    pin = np.repeat(np.clip(1.15 - np.arange(len(widths)) * .11, .25, 1), 3)
    return np.array(verts), faces, pin


# -- Materials -----------------------------------------------------------------------------
TAILORING = os.path.join(os.path.dirname(__file__), 'tailoring')
WEAVE = {'COTTON': (.10, 9), 'SILK': (.05, 5), 'DENIM': (.16, 11), 'LEATHER': (.12, 14), 'WOOL': (.20, 60)}      # wrinkles: strength, size


def fabric_material(name, color, color2, fabric, pattern, size, tailoring=None):
    """Fabric with an optional printed pattern that stays put while the cloth moves."""
    mat = plain_material(name, color, color2, fabric, pattern, size)
    bsdf = next((n for n in mat.node_tree.nodes if n.type == 'BSDF_PRINCIPLED'), None)
    if not bsdf:
        return mat
    N, link = mat.node_tree.nodes.new, mat.node_tree.links.new
    # Fine wrinkles, so that light does not slide over the cloth as if it were plastic
    strength, freq = WEAVE[fabric]
    coord, scale, noise, bump = (N(k) for k in ('ShaderNodeTexCoord', 'ShaderNodeVectorMath', 'ShaderNodeTexNoise', 'ShaderNodeBump'))
    scale.operation, scale.inputs[1].default_value = 'MULTIPLY', size
    noise.inputs['Scale'].default_value, noise.inputs['Distortion'].default_value = freq, 1.2 if freq < 50 else 0
    noise.inputs['Detail'].default_value = 2
    bump.inputs['Strength'].default_value, bump.inputs['Distance'].default_value = strength * 2.2, .012 if freq < 50 else .002
    link(coord.outputs['Generated'], scale.inputs[0])
    link(scale.outputs[0], noise.inputs['Vector'])
    link(noise.outputs[0], bump.inputs['Height'])
    link(bump.outputs[0], bsdf.inputs['Normal'])
    if tailoring and os.path.isfile(os.path.join(TAILORING, tailoring + '.webp')):      # seams, buttons, pockets...
        from .cast import picture
        base = bsdf.inputs['Base Color']
        uv, tex, mix = N('ShaderNodeUVMap'), N('ShaderNodeTexImage'), N('ShaderNodeMixRGB')
        uv.uv_map, tex.name = 'Tailoring', 'FIGDEN Tailoring'
        tex.image, tex.extension = picture(os.path.join('..', 'tailoring', tailoring + '.webp')), 'CLIP'
        mix.inputs[1].default_value = base.default_value
        if base.links:
            link(base.links[0].from_socket, mix.inputs[1])
        link(uv.outputs[0], tex.inputs[0])
        link(tex.outputs['Alpha'], mix.inputs[0])
        link(tex.outputs['Color'], mix.inputs[2])
        link(mix.outputs[0], base)
    return mat


def tailor_map(body, m, mesh, rows):
    """Lay the drawing from tools/make_tailoring.py over a garment that is still in body space.
    Left 4/10 is the front, the next 4/10 the back, the rest sleeves, from shoulder to cuff."""
    co = np.array([v.co for v in mesh.vertices])
    mm, mid = body.mm, body.H['hips'].x
    low, high = body.level(0), body.level(1)
    ankle = (body.H['foot.L'].z + body.H['foot.R'].z) / 2
    z = np.where(co[:, 2] > low, (co[:, 2] - low) / (high - low) * 520, (co[:, 2] - low) / (low - ankle) * 860)
    x = ((co[:, 0] - mid) / mm).clip(-317, 317)
    region = np.array([body.region_of.get(max(r, key=r.get), '') if r else '' for r in rows])
    middle = np.full(len(co), m.mid_y)          # what separates front from back
    end = min(max(m.cut.get('sleeve', 0) or .3, .1) * (m.length if m.cut.get('sleeve', 0) < .9 else 1), .97)
    arm, along, turn = np.zeros(len(co), bool), np.zeros(len(co)), np.zeros(len(co))
    for s in SIDES:
        joints = np.array([body.H[f'{n}.{s}'] for n in LEG])
        own = np.isin(region, [f'thigh.{s}', f'shin.{s}', f'foot.{s}']) & (m.style.kind in ('BOTTOM', 'SUIT'))
        middle[own] = np.interp(co[own, 2], joints[::-1, 2], joints[::-1, 1])
        own = np.isin(region, [f'{n}.{s}' for n in ARM])
        a, b, c = (np.array(body.H[f'{n}.{s}']) for n in ARM)
        arm |= own
        whole = np.linalg.norm(b - a) + np.linalg.norm(c - b)
        done = 0.0
        for p, q, name in ((a, b, ARM[0]), (b, c, ARM[1])):
            part = own & np.isin(region, [f'{name}.{s}'] + ([f'hand.{s}'] if name == ARM[1] else []))
            size = np.linalg.norm(q - p)
            axis = (q - p) / size
            off = co[part] - p
            along[part] = ((done + off @ axis) / (whole * end)).clip(0, 1)
            front = np.array((0, -1.0, 0)) - axis * -axis[1]
            front /= np.linalg.norm(front)
            side = np.cross(axis, front) * SIGN[s]
            turn[part] = np.arctan2(off @ side, off @ front) / (2 * np.pi)
            done += size
    layer = mesh.uv_layers.new(name='Tailoring')
    uv = np.zeros((len(mesh.loops), 2), np.float32)
    v_body = 1 - (660 - z) / 1580
    for p in mesh.polygons:
        i, loops = list(p.vertices), slice(p.loop_start, p.loop_start + p.loop_total)
        if arm[i].sum() * 2 > len(i):
            a = turn[i]
            a = a - np.round(a - a[0])          # all corners on the same side of the join
            a = a - np.floor(a.mean())
            uv[loops] = np.column_stack([.8 + .2 * a.clip(0, 1), 1 - along[i]])
        elif (co[i, 1] - middle[i]).mean() < 0:
            uv[loops] = np.column_stack([.2 + x[i] / 1600, v_body[i]])
        else:
            uv[loops] = np.column_stack([.6 - x[i] / 1600, v_body[i]])
    layer.data.foreach_set('uv', uv.ravel())


def shoe_map(body, mesh):
    """Shoes: left half seen from above, right half from the side."""
    co = np.array([v.co for v in mesh.vertices])
    layer = mesh.uv_layers.new(name='Tailoring')
    uv = np.zeros((len(mesh.loops), 2), np.float32)
    right = co[:, 0] < body.H['hips'].x
    px = np.zeros((len(co), 4))
    for own, k in ((~right, 1), (right, -1)):
        foot = co[own & (co[:, 2] < co[:, 2].min() + 70 * body.mm)]
        lo, hi = foot.min(0), foot.max(0)
        along = (co[own, 1] - lo[1]) / (hi[1] - lo[1])
        px[own] = np.column_stack([250 + k * (co[own, 0] - (lo[0] + hi[0]) / 2) / (hi[0] - lo[0]) * 400, 150 + 800 * along,
                                   510 + 480 * along, 950 - (co[own, 2] - lo[2]) / body.mm * 2.6])
    for p in mesh.polygons:
        i, loops = list(p.vertices), slice(p.loop_start, p.loop_start + p.loop_total)
        a = px[i][:, :2] if p.normal.z > .5 else px[i][:, 2:]
        uv[loops] = np.column_stack([a[:, 0] / 1000, 1 - a[:, 1] / 1000])
    layer.data.foreach_set('uv', uv.clip(0, 1).ravel())


def plain_material(name, color, color2, fabric, pattern, size):
    mat = bpy.data.materials.new(name)
    mat.diffuse_color = (*color, 1)
    if mat.node_tree is None:
        mat.use_nodes = True
    tree = mat.node_tree
    bsdf = next((n for n in tree.nodes if n.type == 'BSDF_PRINCIPLED'), None)
    if not bsdf:
        return mat
    bsdf.inputs['Base Color'].default_value = (*color, 1)
    bsdf.inputs['Roughness'].default_value = FABRICS[fabric][6]
    if not pattern:
        return mat
    N, link = tree.nodes.new, tree.links.new
    coord, scale = N('ShaderNodeTexCoord'), N('ShaderNodeVectorMath')
    scale.operation = 'MULTIPLY'
    scale.inputs[1].default_value = size        # Generated is 0..1: turn it into metres
    link(coord.outputs['Generated'], scale.inputs[0])
    ramp, mix = N('ShaderNodeValToRGB'), N('ShaderNodeMix')
    mix.data_type = 'RGBA'

    def bands(direction, freq):
        n = N('ShaderNodeTexWave')
        n.bands_direction = direction
        n.inputs['Scale'].default_value = freq
        link(scale.outputs[0], n.inputs['Vector'])
        return n.outputs['Fac'] if 'Fac' in n.outputs else n.outputs[1]

    def combine(a, b, op):
        n = N('ShaderNodeMath')
        n.operation = op
        link(a, n.inputs[0])
        link(b, n.inputs[1])
        return n.outputs[0]

    def texture(kind, freq, out=0):
        n = N(kind)
        n.inputs['Scale'].default_value = freq
        link(scale.outputs[0], n.inputs['Vector'])
        return n, n.outputs[out]

    sharp = (.48, .52)
    if pattern == 'PATCHWORK':      # every patch its own color, with darker seams
        n, _ = texture('ShaderNodeTexVoronoi', 7)
        n.distance = 'CHEBYCHEV'
        n.inputs['Randomness'].default_value = .35
        hue = N('ShaderNodeMix')
        hue.data_type, hue.inputs[0].default_value = 'RGBA', .55
        a, b = [s for s in hue.inputs if s.type == 'RGBA'][:2]
        a.default_value = (*color, 1)
        link(n.outputs['Color'], b)
        link(next(s for s in hue.outputs if s.type == 'RGBA'), bsdf.inputs['Base Color'])
        return mat
    if pattern == 'PINSTRIPE':
        fac, sharp = bands('Z', 13), (.86, .92)
    elif pattern == 'KNIT':
        fac, sharp = combine(bands('X', 34), bands('Z', 34), 'MULTIPLY'), (.05, .55)
    elif pattern == 'SPLIT':        # left and right half
        part = N('ShaderNodeSeparateXYZ')
        link(coord.outputs['Generated'], part.inputs[0])
        fac, sharp = part.outputs['X'], (.499, .501)
    elif pattern == 'TIEDYE':
        n = N('ShaderNodeTexWave')
        n.wave_type, n.rings_direction = 'RINGS', 'SPHERICAL'
        middle = N('ShaderNodeVectorMath')
        middle.operation = 'SUBTRACT'
        middle.inputs[1].default_value = [v / 2 for v in size]
        link(scale.outputs[0], middle.inputs[0])
        link(middle.outputs[0], n.inputs['Vector'])
        n.inputs['Scale'].default_value = 2.2
        n.inputs['Distortion'].default_value = 5
        fac, sharp = n.outputs[1], (.2, .8)
    elif pattern == 'MARBLE':
        n, _ = texture('ShaderNodeTexWave', 2.4)
        n.inputs['Distortion'].default_value = 16
        n.inputs['Detail'].default_value = 5
        fac, sharp = n.outputs[1], (.15, .85)
    elif pattern == 'SPLASH':
        n, fac = texture('ShaderNodeTexNoise', 11)
        n.inputs['Detail'].default_value = 6
        n.inputs['Distortion'].default_value = 1.6
        sharp = (.565, .58)
    elif pattern == 'BLOCKS':
        n, _ = texture('ShaderNodeTexChecker', 3.4)
        fac = n.outputs[1]
    elif pattern == 'STRIPES':
        fac = bands('Z', 7)
    elif pattern == 'HOOPS':
        fac = bands('Z', 3.6)
    elif pattern == 'PIN':
        fac, sharp = bands('X', 15), (.78, .86)
    elif pattern == 'OMBRE':
        part = N('ShaderNodeSeparateXYZ')
        link(coord.outputs['Generated'], part.inputs[0])
        fac, sharp = part.outputs['Z'], (.12, .85)
    elif pattern in ('GINGHAM', 'SHUKA', 'PLAID'):
        a, b = (bands(d, {'GINGHAM': 9, 'SHUKA': 4.4, 'PLAID': 5.5}[pattern]) for d in 'XZ')
        half = N('ShaderNodeMath')
        half.operation, half.inputs[1].default_value = 'MULTIPLY', .5
        square = []
        for band in (a, b):
            n = N('ShaderNodeMath')
            n.operation, n.inputs[1].default_value = 'GREATER_THAN', .5 if pattern == 'GINGHAM' else .74 if pattern == 'SHUKA' else .6
            link(band, n.inputs[0])
            square.append(n.outputs[0])
        link(combine(*square, 'ADD'), half.inputs[0])
        fac, sharp = half.outputs[0], (0, 1)
    elif pattern == 'DOTS':
        n, _ = texture('ShaderNodeTexVoronoi', 17)
        n.inputs['Randomness'].default_value = 0
        invert = N('ShaderNodeMath')
        invert.operation, invert.inputs[0].default_value = 'SUBTRACT', 1
        link(n.outputs['Distance'], invert.inputs[1])
        fac, sharp = invert.outputs[0], (.63, .65)
    elif pattern == 'LEOPARD':
        n, _ = texture('ShaderNodeTexNoise', 14)
        bent = N('ShaderNodeVectorMath')
        bent.operation, bent.inputs[2].default_value = 'MULTIPLY_ADD', (0, 0, 0)
        bent.inputs[1].default_value = (.05, .05, .05)
        link(n.outputs[1], bent.inputs[0])
        link(scale.outputs[0], bent.inputs[2])
        cell = N('ShaderNodeTexVoronoi')
        cell.inputs['Scale'].default_value = 26
        link(bent.outputs[0], cell.inputs['Vector'])
        ring = N('ShaderNodeMath')
        ring.operation = 'COMPARE'
        ring.inputs[1].default_value, ring.inputs[2].default_value = .33, .085
        link(cell.outputs['Distance'], ring.inputs[0])
        fac = ring.outputs[0]
    elif pattern == 'KENTE':        # woven blocks: stripes that change direction
        n, _ = texture('ShaderNodeTexChecker', 9)
        pick = N('ShaderNodeMix')
        link(n.outputs[1], pick.inputs[0])
        link(bands('X', 14), pick.inputs[2])
        link(bands('Z', 14), pick.inputs[3])
        fac = pick.outputs[0]
    elif pattern == 'QUILT':
        fac, sharp = bands('Z', 4.5), (.02, .10)
    elif pattern in ('FLOWERS', 'AFRICAN'):
        n = N('ShaderNodeTexVoronoi')
        n.inputs['Scale'].default_value = 16 if pattern == 'FLOWERS' else 11
        link(scale.outputs[0], n.inputs['Vector'])
        fac, sharp = n.outputs['Distance'], (.30, .34)
        if pattern == 'FLOWERS':        # petals: distance to the cell centre wobbles with angle
            def maths(op, a, b=0.0):
                m = N('ShaderNodeMath')
                m.operation = op
                for socket, value in zip(m.inputs, (a, b)):
                    if isinstance(value, (int, float)):
                        socket.default_value = value
                    else:
                        link(value, socket)
                return m.outputs[0]

            away = N('ShaderNodeVectorMath')
            away.operation = 'SUBTRACT'
            link(scale.outputs[0], away.inputs[0])
            link(n.outputs['Position'], away.inputs[1])
            part = N('ShaderNodeSeparateXYZ')
            link(away.outputs[0], part.inputs[0])
            angle = maths('ARCTAN2', part.outputs['Z'], part.outputs['X'])
            petal = maths('MULTIPLY', maths('COSINE', maths('MULTIPLY', angle, 5.0)), .13)
            fac, sharp = maths('SUBTRACT', fac, petal), (.29, .31)
        if pattern == 'AFRICAN':        # concentric rings inside each cell, like wax prints
            ring = N('ShaderNodeMath')
            ring.operation, ring.inputs[1].default_value = 'PINGPONG', .13
            link(fac, ring.inputs[0])
            fac, sharp = ring.outputs[0], (.055, .07)
    else:       # CAMO, DENIM
        n = N('ShaderNodeTexNoise')
        n.inputs['Scale'].default_value = 9 if pattern == 'CAMO' else 260
        link(scale.outputs[0], n.inputs['Vector'])
        fac, sharp = n.outputs[0], ((.49, .52) if pattern == 'CAMO' else (.25, .85))
        if pattern == 'DENIM':
            color2 = tuple(min(c * 1.6 + .012, 1) for c in color)
    ramp.color_ramp.elements[0].position, ramp.color_ramp.elements[1].position = sharp
    link(fac, ramp.inputs[0])
    link(ramp.outputs[0], mix.inputs[0])
    a, b = [s for s in mix.inputs if s.type == 'RGBA'][:2]
    first, second = (color2, color) if pattern in ('FLOWERS', 'AFRICAN', 'QUILT') else (color, color2)
    a.default_value, b.default_value = (*first, 1), (*second, 1)
    link(next(s for s in mix.outputs if s.type == 'RGBA'), bsdf.inputs['Base Color'])
    return mat


# -- Making and wearing ------------------------------------------------------------------------
def style_of(obj):
    return STYLES.get(obj.get(TAG))


def gap_of(style):
    """Distance (metres on an adult) physics keeps from the skin: outer layers further out."""
    return .0014 + .0014 * style.order


def surface(body, obj):
    points = [body.to_body @ v.co for v in obj.data.vertices]
    return points, BVHTree.FromPolygons(points, [tuple(p.vertices) for p in obj.data.polygons])


def settle_layers(body):
    """Hide the parts of inner garments that lie safely beneath outer ones."""
    worn = [o for o in garments(body.rig) if style_of(o)]
    for o in worn:
        for m in [m for m in o.modifiers if m.type == 'MASK' and m.name.startswith(COVER)]:
            o.modifiers.remove(m)
        for g in [g for g in o.vertex_groups if g.name.startswith(COVER)]:
            o.vertex_groups.remove(g)
    solid = [o for o in worn if style_of(o).kind not in ('SHOES', 'HAT', 'TIE')]
    outer = {}
    for b in solid:
        points, tree = surface(body, b)
        count = {}
        for p in b.data.polygons:
            for e in p.edge_keys:
                count[e] = count.get(e, 0) + 1
        rim = {i for e, n in count.items() if n == 1 for i in e}
        edge = KDTree(len(rim))
        for i in rim:
            edge.insert(points[i], i)
        edge.balance()
        outer[b.name] = tree, edge, rim
    for a in solid:
        hidden = set()
        for b in solid:
            sa, sb = style_of(a), style_of(b)
            if sb.order <= sa.order or (sb.kind == 'SKIRT' and sa.kind == 'BOTTOM'):
                continue
            tree, edge, rim = outer[b.name]
            if not rim:
                continue
            for v in a.data.vertices:
                hit = tree.find_nearest(body.to_body @ v.co, 80 * body.mm)[0]
                if hit is not None and edge.find(hit)[2] > 85 * body.mm:
                    hidden.add(v.index)
        if hidden and len(hidden) < len(a.data.vertices) - 4:
            name = COVER + 'Layer'
            a.vertex_groups.new(name=name).add(list(hidden), 1, 'REPLACE')
            m = a.modifiers.new(name, 'MASK')
            m.vertex_group, m.invert_vertex_group = name, True


def recipe(obj):
    """The choices a garment was made with, so it can be made again."""
    return dict(looseness=obj['figden_loose'], length=obj['figden_length'],
                color=tuple(obj['figden_color']), fabric=obj['figden_fabric'],
                physics=bool(obj['figden_physics']))


def wear(context, body, key, **options):
    """Put on one style. Replaces what is worn in the same place and refits what goes over."""
    style = STYLES[key]
    above = []
    for old in garments(body.rig):
        other = style_of(old)
        if not other:
            continue
        if other.slots & style.slots:
            take_off(body.rig, old)
        elif other.order > style.order and other.kind != 'HAT' and style.kind != 'HAT':
            above.append((other.order, other.key, recipe(old)))
    obj = make(context, body, key, **options)
    for _, k, how in sorted(above, key=lambda x: x[0]):
        for old in [o for o in garments(body.rig) if o.get(TAG) == k]:
            take_off(body.rig, old)
        make(context, body, k, **how)
    settle_layers(body)
    tuck_hair(body)
    return obj


def make(context, body, key, looseness=.5, length=1.0, color=None, fabric=None, physics=True):
    """Build one garment for the measured body, over anything already worn beneath it."""
    style = STYLES[key]
    m, kind, cut, mm = Cut(body, style, length), style.kind, style.cut, body.mm
    main = tuple(color or style.color)
    cloth = fabric or style.fabric
    layer = (gap_of(style) * 1000 + 3.5) * mm
    room = style.ease * mm * looseness * 1.6
    body.under, body.under_points = [], []
    for old in garments(body.rig):
        other = style_of(old)
        if other and other.order < style.order and other.kind != 'HAT':
            points, tree = surface(body, old)
            body.under.append(tree)
            if other.kind != 'SHOES':
                # Sleeves hang beside the hips but must not count as part of the waist.
                names = {g.index: g.name for g in old.vertex_groups}

                def on_arm(v):
                    known = [g for g in v.groups if names.get(g.group) in body.region_of]
                    best = max(known, key=lambda g: g.weight, default=None)
                    return best and body.region_of[names[best.group]].startswith(
                        ('upper_arm', 'forearm', 'hand'))

                body.under_points.append([p for p, v in zip(points, old.data.vertices)
                                          if not on_arm(v)])
    hide, pin, loose, trim = [], None, None, []

    if kind in ('TOP', 'OUTER', 'DRESS', 'SUIT', 'BOTTOM', 'HAT'):
        if kind == 'SUIT':
            cl = cut_top(body, m, 0)
        elif kind in ('TOP', 'OUTER'):
            hem = body.level(cut['hem'] - (.10 * (length - 1) if cut['hem'] > .2 else
                                           .04 * (length - 1)))
            cl = cut_top(body, m, hem)
        elif kind == 'DRESS':
            hem = body.level(cut['waist'] - .09)
            cl = cut_top(body, m, hem)
        else:
            cl = (cut_bottom if kind == 'BOTTOM' else cut_hat)(body, m)
        cl.tidy(19 * mm)
        profile = make_profile(body, cl, style, room)
        hide = covered(body, cl)
        cl.shape(layer, profile()[0], {'BOTTOM': 9, 'SUIT': 10, 'HAT': 6}.get(kind, 14),
                 1 if kind == 'HAT' else .35)
        if kind in ('BOTTOM', 'SUIT'):  # legs must not grow into each other
            mid, crotch = body.H['hips'].x, body.H['thigh.L'].z - 45 * mm
            for v in cl.bm.verts:
                r = cl.region(v)
                if r.startswith(LEG[:2]) and v.co.z < crotch:
                    k = SIGN[r[-1]]
                    v.co.x = mid + k * max((v.co.x - mid) * k, 2 * mm)
        if cut.get('flat'):             # pillbox crown
            top = max(v.co.z for v in cl.bm.verts)
            for v in cl.bm.verts:
                if not v.is_boundary:
                    v.co.z += (top - v.co.z) * (.8 if cut.get('tall') else .35)
            if cut.get('tall'):
                rim = [v.co.z for v in cl.bm.verts if v.is_boundary]
                base = sum(rim) / len(rim)
                for v in cl.bm.verts:
                    if v.co.z > base:
                        v.co.z = base + (v.co.z - base) * cut['tall']
        cl.weld(4 * mm)
        if iron(cl.bm):
            cl.weld(3 * mm)
        trim_edges(cl.bm, 13 * mm if style.trim else 0)
        if cut.get('collar') or cut.get('brim'):
            collar(cl, m, cut.get('collar') or cut['brim'])
        cl.face_out()
        cl.bm.verts.ensure_lookup_table()
        cl.bm.verts.index_update()
        pin = profile()[1]
        if pin is not None:
            pin = np.maximum(pin, [v[cl.stiff] for v in cl.bm.verts])
        mesh, rows = cl.finish(style.label)
        if kind == 'DRESS':
            mesh, rows, pin, loose = join_skirt(body, m, mesh, rows, pin, hem + 10 * mm, layer,
                                                room if cut.get('loose') else 0)
    elif kind == 'SKIRT':
        mesh, rows, pin, loose = join_skirt(body, m, None, [], [], body.level(cut['waist']), layer,
                                            room)
    elif kind == 'TIE':
        verts, faces, pin = make_tie(body, m)
        rows = smooth_weights(sample_weights(body, verts), faces, 3)
        mesh = bpy.data.meshes.new(style.label)
        mesh.from_pydata([tuple(v) for v in verts], [], faces)
    else:
        parts, faces, trim = [], [], []
        for s in SIDES:
            v, f, soles, top = (make_sandal(body, s, cut.get('straps', (.30, .50))) if cut.get('sandal') else
                                 loft_shoe(body, s, 7 * mm, cut['top']))
            base = sum(map(len, parts))
            trim += [len(faces) + i for i in soles]
            faces += [tuple(i + base for i in q) for q in f]
            parts.append(v)
            near = np.isin(body.region, [f'foot.{s}', f'shin.{s}'])
            # Hiding a point hides every face around it, so all its neighbours have to be inside too.
            pairs = np.array([e.vertices[:] for e in body.data.edges])
            reach = body.co[:, 2].copy()
            np.maximum.at(reach, pairs[:, 0], body.co[pairs[:, 1], 2])
            np.maximum.at(reach, pairs[:, 1], body.co[pairs[:, 0], 2])
            hide += list(body.ids[near & (reach < top - 8 * mm)])
        verts = np.vstack(parts)
        rows = smooth_weights(sample_weights(body, verts), faces, 6)
        mesh = bpy.data.meshes.new(style.label)
        mesh.from_pydata([tuple(v) for v in verts], [], faces)
        for i in trim:
            mesh.polygons[i].material_index = 1
    if kind in ('SHOES', 'HAT') or not physics:
        pin = None
    if style.key in DETAILS:
        shoe_map(body, mesh) if kind == 'SHOES' else tailor_map(body, m, mesh, rows)
    obj = finish(context, body, style, mesh, rows, main, cloth, pin, loose)
    obj['figden_loose'], obj['figden_length'] = looseness, length
    obj['figden_color'], obj['figden_fabric'], obj['figden_physics'] = main, cloth, physics
    hide_skin(body, obj, hide)
    return obj


def iron(bm, rounds=30):
    """Smooth out little folds, which appear where the skin beneath is modelled very densely."""
    first = None
    for turn in range(rounds):
        bm.normal_update()
        folded = set()
        for v in bm.verts:
            if v.is_boundary or not v.link_faces:
                continue
            if min(f.normal.dot(v.normal) for f in v.link_faces) > .80:
                continue            # flat enough: no need to look further
            mean = Vector()
            for f in {f for w in v.link_faces for u in w.verts for f in u.link_faces}:
                mean += f.normal * f.calc_area()
            if mean.length and min(f.normal.dot(mean) for f in v.link_faces) < .60 * mean.length:
                folded.add(v)
        if first is None:
            first = len(folded)
        if not folded:
            break
        for _ in range(2 if turn > 6 else 1):       # stubborn folds need more room
            folded |= {e.other_vert(v) for v in folded for e in v.link_edges}
        folded = [v for v in folded if not v.is_boundary]
        new = [sum((e.other_vert(v).co for e in v.link_edges), Vector()) / len(v.link_edges) for v in folded]
        for v, q in zip(folded, new):
            v.co = v.co.lerp(q, .6)
    return first or 0


def trim_edges(bm, width):
    """Colour an even band along every cut edge. Faces are divided exactly at the band's rim."""
    for f in bm.faces:
        f.material_index = 0
    edge = [e for e in bm.edges if e.is_boundary]
    if not width or not edge:
        return
    points = []
    for e in edge:
        a, b = (v.co.copy() for v in e.verts)
        n = max(2, math.ceil((b - a).length / (width * .12)))
        points += [a.lerp(b, i / n) for i in range(n)]
    tree = KDTree(len(points))
    for i, q in enumerate(points):
        tree.insert(q, i)
    tree.balance()
    far = {v: 0.0 if v.is_boundary else tree.find(v.co)[2] for v in bm.verts}
    for e in list(bm.edges):
        a, b = e.verts
        if (far[a] - width) * (far[b] - width) < 0:
            k = (width - far[a]) / (far[b] - far[a])
            if min(k, 1 - k) * e.calc_length() > width * .14:      # no slivers: they upset the cloth
                v = bmesh.utils.edge_split(e, a, k)[1]
                far[v] = width
            else:
                far[a if k < .5 else b] = width
    for f in list(bm.faces):
        rim = [v for v in f.verts if far[v] == width]
        if len(rim) == 2 and not any(rim[0] in e.verts and rim[1] in e.verts for e in f.edges):
            bmesh.utils.face_split(f, rim[0], rim[1])
    for f in bm.faces:
        f.material_index = int(sum(min(far[v], width * 2) for v in f.verts) / len(f.verts) < width * .999)
    bmesh.ops.remove_doubles(bm, verts=[v for v in bm.verts if far[v] == width], dist=width * .11)


def make_profile(body, cl, style, room):
    """Returns a function giving (ease, pin) of every vertex of the garment as it is now.
    Pinned fabric follows the body, free fabric moves."""
    mm, kind, cut = body.mm, style.kind, style.cut
    co = cl.arrays()[0]
    top, low = co[:, 2].max(), co[:, 2].min()
    if kind == 'SUIT':
        top, low = body.level(.45), body.level(0)
    chest, crotch = body.level(.78), body.H['thigh.L'].z - 45 * mm
    mid = body.H['hips'].x

    def along(co, chain, end, side):
        a = body.H[f'{chain[0]}.{side}']
        d = np.array(limb_point(body, side, chain, end)[0] - a)
        return (co - np.array(a)) @ d / (d @ d)

    def upper():
        co = cl.arrays()[0]
        arm = np.array([cl.region(v).startswith(ARM[:2]) for v in cl.bm.verts])
        down = smoothstep((chest - co[:, 2]) / (chest - low + 1e-9))
        sleeve = cut.get('sleeve') or .3
        t = np.where(co[:, 0] > mid, along(co, ARM, sleeve, 'L'), along(co, ARM, sleeve, 'R'))
        pin = np.where(arm, 1 - .85 * smoothstep(t), 1 - .94 * down)
        if sleeve > .9:         # cuffs hold long sleeves at the wrist
            pin = np.where(arm, np.where(t > .93, 1, np.maximum(pin, .45)), pin)
        elif sleeve > .5:
            pin = np.where(arm, np.maximum(pin, .35), pin)
        if kind == 'OUTER' or cut.get('open'):  # heavier, and must not blow open
            pin = np.maximum(pin, .45)
        if 'off' in cut or cut.get('hem', 0) > .3:   # short tops cling, nothing holds them up
            pin = np.where(arm, pin, np.maximum(pin, .8))
        if kind == 'DRESS' and not cut.get('loose'):
            pin = np.where(arm, pin, 1)
        elif kind == 'DRESS':       # held where the bodice meets the skirt
            pin = np.where(arm, pin, np.maximum(pin, smoothstep((low + 90 * mm - co[:, 2])
                                                                / (60 * mm))))
        shape = cut.get('sleeve_shape')
        c = np.clip(t, 0, 1)
        sleeve_ease = {'BELL': 6 * mm + 75 * mm * c ** 2.5,
                       'PUFF': 6 * mm + 46 * mm * np.sin(np.pi * np.clip(c * .95, 0, 1))}.get(
                           shape, room * .55)
        body_ease = room * (.25 + .75 * down)
        return np.where(arm, sleeve_ease, body_ease), pin

    def lower():
        co = cl.arrays()[0]
        z = co[:, 2]
        pin = 1 - .75 * smoothstep((top - 25 * mm - z) / (top - crotch))
        # Below the knee legs move fast: hold on tighter so trousers never ride up.
        knee = (body.H['shin.L'].z + body.H['shin.R'].z) / 2
        shape = cut.get('shape')
        firm = .7
        pin = np.maximum(pin, firm * smoothstep((knee + 60 * mm - z) / (120 * mm)))
        # Thighs touch while walking. Fabric between them follows the leg exactly,
        # otherwise it is squeezed from both sides and gets thrown out.
        gap = np.abs(co[:, 0] - mid)
        wide = abs(body.H['thigh.L'].x - mid)
        pin = np.maximum(pin, 1 - smoothstep((gap - wide * .55) / (wide * .7)))
        ease = room * smoothstep((top - z) / (top - crotch))
        t = np.where(co[:, 0] > mid, along(co, LEG, 1, 'L'), along(co, LEG, 1, 'R'))
        if shape == 'FLARE':
            ease = ease + 62 * mm * smoothstep((t - .52) / .45)
        elif shape == 'BOOT':
            ease = ease + 26 * mm * smoothstep((t - .55) / .4)
        elif shape == 'WIDE':
            ease = ease + 34 * mm * smoothstep(t / (cut['leg'] + .01))
            pin = np.maximum(pin, .4)       # wide legs keep their shape
        elif shape == 'CUFF':
            cuff = smoothstep((cut['leg'] - t) / .12)
            ease, pin = ease * cuff, np.maximum(pin, 1 - cuff)
        if cut.get('pockets'):
            patch = smoothstep((gap - wide * 1.25) / (12 * mm)) * (t > .28) * (t < .46)
            ease = ease + 20 * mm * patch
        return ease, pin

    def whole():
        (ea, pa), (eb, pb) = upper(), lower()
        leg = np.array([cl.region(v).startswith(LEG[:2]) for v in cl.bm.verts])
        torso = np.array([cl.region(v) == 'torso' for v in cl.bm.verts])
        # The seat of a one-piece hangs from the shoulders; keep it close to the body.
        return np.where(leg, eb, ea), np.where(leg, pb, np.where(torso, np.maximum(pa, .4), pa))

    if kind == 'SUIT':
        return whole
    if kind == 'BOTTOM':
        return lower
    if kind == 'HAT':
        return lambda: (np.full(len(cl.bm.verts), room), None)
    return upper


def join_skirt(body, m, mesh, rows, pin, top, layer, start):
    """Loft a skirt; for dresses and robes, join it to the bodice."""
    verts, faces, ring = loft_skirt(body, m, top, layer, start)
    drop = verts[:, 2].max() - verts[:, 2].min()
    long = m.cut['length'] > .8 or 'open' in m.cut
    narrow = m.cut['flare'] < 40        # no slack: has to stretch with the legs
    weights = skirt_weights(body, verts, top, drop, .96 if narrow else .9 if long else .6)
    new_pin = np.where(ring <= 1, 1.0, np.where(ring == 2, .6, .6 if narrow else .32 if long else .06))
    old, old_faces, slots = [], [], []
    if mesh is not None:
        old = [tuple(v.co) for v in mesh.vertices]
        old_faces = [tuple(p.vertices) for p in mesh.polygons]
        slots = [p.material_index for p in mesh.polygons]
        bpy.data.meshes.remove(mesh)
        used = {}
        for f in old_faces:
            for i, j in zip(f, f[1:] + f[:1]):
                used[frozenset((i, j))] = used.get(frozenset((i, j)), 0) + 1
        rim = {i for e, n in used.items() if n == 1 for i in e}
        for i in rim:               # a straight seam
            if abs(old[i][2] - (top - 10 * body.mm)) < 22 * body.mm and not body.region_of.get(
                    max(rows[i], key=rows[i].get, default='') if rows[i] else '', '').startswith(ARM):
                old[i] = (old[i][0], old[i][1], top - 10 * body.mm)
        if m.cut.get('loose'):      # ease the bodice out to meet the skirt without a step
            hoop = verts[ring == 0]
            centre = hoop[:, :2].mean(0)
            angle = np.arctan2(*(hoop[:, :2] - centre).T[::-1])
            radius = np.linalg.norm(hoop[:, :2] - centre, axis=1)
            order = np.argsort(angle)
            for i, c in enumerate(old):
                w = float(1 - smoothstep((c[2] - top) / (130 * body.mm)))
                arm = max(rows[i], key=rows[i].get, default='') if rows[i] else ''
                if w <= 0 or body.region_of.get(arm, '').startswith(ARM):
                    continue
                d = np.array(c[:2]) - centre
                want = np.interp(np.arctan2(d[1], d[0]), angle[order], radius[order],
                                 period=2 * np.pi) + .2 * body.mm
                have = max(np.linalg.norm(d), 1e-9)
                d = centre + d * ((have + (want - have) * w) / have)
                old[i] = (d[0], d[1], c[2])
    base = len(old)
    mesh = bpy.data.meshes.new('FIGDEN')
    mesh.from_pydata(old + [tuple(v) for v in verts], [],
                     old_faces + [tuple(i + base for i in f) for f in faces])
    for i, s in enumerate(slots):
        mesh.polygons[i].material_index = s
    loose = np.concatenate([np.zeros(base), new_pin < .9])
    return mesh, list(rows) + weights, np.concatenate([pin, new_pin]), loose


# -- Clothing the user already has -------------------------------------------------------
TYPES = OrderedDict((
    ('AUTO', ('Detect Type', 'Work out from its name and shape where it belongs', None)),
    ('TOP', ('Top', 'Upper body', 'LONGSLEEVE')), ('BOTTOM', ('Trousers', 'Lower body', 'TROUSERS')),
    ('SKIRT', ('Skirt', 'Lower body', 'SKIRT')), ('DRESS', ('Dress', 'Whole body', 'DRESS')),
    ('SHOES', ('Shoes', 'Feet', 'SHOES')), ('HAT', ('Hat', 'Head', 'BEANIE')),
))
TYPE_ITEMS = [(k, v[0], v[1]) for k, v in TYPES.items()]
HINTS = (('SHOES', 'shoe boot sneaker sandal heel slipper'), ('HAT', 'hat cap beanie helmet kufi'),
         ('DRESS', 'dress gown kanzu robe kaftan abaya'), ('SKIRT', 'skirt kilt'),
         ('BOTTOM', 'trouser pant jean short legging jogger chino'),
         ('TOP', 'shirt top jacket coat hoodie sweater blouse blazer vest tee polo jersey bra'))


def guess_type(obj):
    """Where unknown clothing belongs: first its name, then how many openings it has."""
    name = obj.name.lower()
    for kind, words in HINTS:
        if any(w in name for w in words.split()):
            return kind
    bm = bmesh.new()
    bm.from_mesh(obj.data)
    bmesh.ops.remove_doubles(bm, verts=bm.verts, dist=1e-5)
    left, holes = {e for e in bm.edges if e.is_boundary}, 0
    while left:
        stack = [left.pop()]
        holes += 1
        while stack:
            for v in stack.pop().verts:
                for e in v.link_edges:
                    if e in left:
                        left.discard(e)
                        stack.append(e)
    bm.free()
    kind = {1: 'HAT', 2: 'SKIRT', 3: 'BOTTOM', 4: 'TOP'}.get(holes)
    if not kind:
        raise ValueError(f'I cannot tell what {obj.name} is. Choose its type and try again')
    return kind


def import_meshes(context, path):
    """Load a clothing file and return its meshes, freed from any skeleton it came with."""
    ext = os.path.splitext(path)[1].lower()
    before = set(bpy.data.objects)
    try:
        if ext == '.blend':
            with bpy.data.libraries.load(path) as (source, target):
                target.objects = list(source.objects)
            for o in target.objects:
                if o is not None:
                    context.scene.collection.objects.link(o)
        elif ext == '.obj':
            bpy.ops.wm.obj_import(filepath=path)
        elif ext in ('.glb', '.gltf'):
            bpy.ops.import_scene.gltf(filepath=path)
        elif ext == '.fbx':
            bpy.ops.import_scene.fbx(filepath=path)
        else:
            raise ValueError('Choose an FBX, OBJ, GLB or BLEND file')
    except AttributeError as exc:
        raise ValueError(f'Enable the {ext[1:].upper()} importer in Preferences > Add-ons') from exc
    context.view_layer.update()
    new = [o for o in bpy.data.objects if o not in before]
    meshes = [o for o in new if o.type == 'MESH' and len(o.data.vertices) > 3]
    if not meshes:
        raise ValueError('There are no meshes in that file')
    for o in meshes:
        world = o.matrix_world.copy()
        o.parent = None
        o.matrix_world = world
    for o in new:
        if o not in meshes:
            bpy.data.objects.remove(o)
    return meshes


def fit_own(context, body, obj, kind='AUTO', resize=True, fabric='COTTON', physics=True):
    """Fit any clothing mesh: place, clear the skin, copy weights, add physics."""
    if obj == body.mesh or obj.type != 'MESH' or len(obj.data.vertices) < 4:
        raise ValueError('Select a clothing mesh, not the body')
    if obj.data.shape_keys:
        raise ValueError(f'{obj.name} has shape keys. Apply them first')
    if kind == 'AUTO':
        kind = guess_type(obj)
    if obj.data.users > 1:
        obj.data = obj.data.copy()
    for m in [m for m in obj.modifiers if m.type in ('ARMATURE', 'CLOTH')
              or m.name.startswith('FIGDEN')]:
        obj.modifiers.remove(m)
    mm = body.mm
    world = obj.matrix_world.copy()
    obj.parent = None
    # Bake the placement so the garment shares the body's coordinate system.
    obj.data.transform(body.to_body @ body.mesh.matrix_world.inverted() @ world)
    obj.matrix_world = body.mesh.matrix_world.copy()
    co = np.array([v.co for v in obj.data.vertices])
    lo, hi = target_box(body, kind)
    a, b = co.min(0), co.max(0)
    away = np.abs((a + b) / 2 - (lo + hi) / 2) > (hi - lo) * .35 + 40 * mm
    ratio = (b[2] - a[2]) / max(hi[2] - lo[2], 1e-9)
    if resize and (away.any() or not .6 < ratio < 1.6):
        scale = (hi[2] - lo[2]) / max(b[2] - a[2], 1e-9)
        if kind != 'TOP':
            scale = max(scale, (hi[0] - lo[0]) / max(b[0] - a[0], 1e-9))
        co = (co - (a + b) / 2) * scale + (lo + hi) / 2
        co[:, 2] += hi[2] - co[:, 2].max()
    body.focus(('hand', 'forearm', 'upper_arm') if kind in ('SKIRT', 'BOTTOM', 'SHOES')
               else ('hand',))
    body.under = [surface(body, o)[1] for o in garments(body.rig) if o != obj]
    # Sit on top of whatever is already worn.
    layer = (17 if body.under and kind not in ('SHOES', 'HAT') else 8) * mm
    gather = {'SKIRT': .45, 'BOTTOM': .10}.get(kind)
    if gather:      # draw a loose waistband in to the waist, easing out further down
        for i, c in enumerate(co):
            t = (co[:, 2].max() - c[2]) / max(np.ptp(co[:, 2]), 1e-9)
            w = float(1 - smoothstep((t - .06) / gather))
            hit, n, _, _ = body.soft_tree.find_nearest(Vector(c))
            if w > 0 and hit is not None:
                goal = np.array(hit + n * layer)
                goal[2] = c[2]
                co[i] = c + (goal - c) * w
    cl = Cloth.__new__(Cloth)
    cl.body = body
    for _ in range(2):
        co = cl.clear(co, layer)
    for v, c in zip(obj.data.vertices, co):
        v.co = c
    if kind not in ('SHOES', 'HAT') and physics:
        # Physics needs evenly sized faces: merge what the fitting squeezed together.
        bm = bmesh.new()
        bm.from_mesh(obj.data)
        bmesh.ops.remove_doubles(bm, verts=bm.verts, dist=7 * mm)
        bmesh.ops.dissolve_degenerate(bm, dist=2 * mm, edges=bm.edges)
        bm.to_mesh(obj.data)
        bm.free()
    co = np.array([v.co for v in obj.data.vertices])
    faces = [tuple(p.vertices) for p in obj.data.polygons]
    obj.vertex_groups.clear()
    if kind in ('SKIRT', 'DRESS'):
        waist = co[:, 2].max() if kind == 'SKIRT' else body.level(.35)
        rows = skirt_weights(body, co, waist, max(waist - co[:, 2].min(), 1e-6))
        if kind == 'DRESS':
            upper = smooth_weights(sample_weights(body, co), faces, 3)
            rows = [u if c[2] > waist else r for c, u, r in zip(co, upper, rows)]
    else:
        rows = smooth_weights(sample_weights(body, co), faces, 3)
    set_weights(obj, rows)
    t = (co[:, 2].max() - co[:, 2]) / max(np.ptp(co[:, 2]), 1e-9)
    if kind == 'SKIRT':
        pin, loose = np.maximum(1 - smoothstep((t - .06) / .12), .06), t > .18
    elif kind == 'DRESS':
        s = (body.level(.35) - co[:, 2]) / max(body.level(.35) - co[:, 2].min(), 1e-6)
        pin, loose = np.maximum(1 - smoothstep(s / .12), .08), s > .12
    else:
        pin, loose = 1 - .65 * smoothstep((t - .1) / .7), None
    if kind in ('SHOES', 'HAT') or not physics:
        pin = None
    obj.data.transform(body.to_body.inverted())
    obj.data.update()
    obj[TAG] = 'CUSTOM'
    if loose is not None:
        obj.vertex_groups.new(name=LOOSE).add([int(i) for i in np.nonzero(loose)[0]], 1, 'REPLACE')
    dress_up(context, body, obj, fabric, pin, skirt=loose is not None, gap=.010)
    body.focus()
    return kind


def target_box(body, kind):
    """Where a garment of this type sits on the body: (low corner, high corner)."""
    H = body.H
    legs = ('torso', 'thigh.L', 'thigh.R', 'shin.L', 'shin.R')
    part = {'TOP': ('torso', 'upper_arm.L', 'upper_arm.R', 'forearm.L', 'forearm.R'),
            'DRESS': ('torso',), 'SKIRT': ('torso',), 'BOTTOM': legs,
            'SHOES': ('foot.L', 'foot.R'), 'HAT': ('head',)}[kind]
    pts = body.co[np.isin(body.region, part)]
    pts = pts if len(pts) else body.co
    lo, hi = pts.min(0), pts.max(0)
    ankle = (H['foot.L'].z + H['foot.R'].z) / 2
    if kind == 'TOP':
        lo[2], hi[2] = body.level(-.04), body.level(1.12)
    elif kind in ('SKIRT', 'BOTTOM'):
        hi[2] = body.level(.42)
        lo[2] = hi[2] - (hi[2] - ankle) * (.42 if kind == 'SKIRT' else .95)
    elif kind == 'DRESS':
        hi[2] = body.level(1.1)
        lo[2] = ankle + (body.level(.4) - ankle) * .4
    elif kind == 'HAT':
        lo[2] = H['head'].z + (hi[2] - H['head'].z) * .5
    return lo, hi


# -- Physics cache -----------------------------------------------------------------------
def show_physics(scene, worn):
    """Use cloth physics only when it is baked or when the user asks for it.

    Calculating it while playing is far slower than real time, and a render that starts in the
    middle of an animation would leave clothes that are not baked behind.
    """
    live = scene.figden_pro_settings.playback == 'LIVE'
    for o in worn:
        m = cloth_modifier(o)
        if m:
            m.show_viewport = m.show_render = live or m.point_cache.is_baked


PREVIEW = 'FIGDEN Preview'


def rest_collision(rig):
    """Baked cloth no longer needs a body to collide with."""
    proxy = proxy_of(rig)
    for m in proxy.modifiers if proxy else ():
        if m.type == 'COLLISION':
            m.show_viewport = False


def lighten(scene, rig):
    """Leave out of playback what nobody sees. Renders are not affected.

    One mask replaces a mask per garment, fabric is shown without its thickness, and the
    collision body rests until physics is wanted.
    """
    fast = scene.figden_pro_settings.playback == 'FAST'
    worn = garments(rig)
    for o in worn:
        for m in o.modifiers:
            if m.type == 'SOLIDIFY' and m.name == SMOOTH:
                m.show_viewport = not fast
    proxy = proxy_of(rig)
    live = any(m and m.show_viewport for m in map(cloth_modifier, worn))
    for m in proxy.modifiers if proxy else ():
        if m.type == 'COLLISION':
            m.show_viewport = live
    if proxy:
        lifted = any(m.type == 'SHRINKWRAP' for o in worn for m in o.modifiers)
        proxy.hide_viewport = not (live or lifted)
    for mesh in [o for o in rig.children if o.type == 'MESH' and not o.get(TAG)]:
        covers = [m for m in mesh.modifiers if m.type == 'MASK' and m.name.startswith(COVER)]
        old = mesh.modifiers.get(PREVIEW)
        if old:
            mesh.modifiers.remove(old)
        if PREVIEW in mesh.vertex_groups:
            mesh.vertex_groups.remove(mesh.vertex_groups[PREVIEW])
        for m in covers:
            m.show_viewport = not fast
        if fast and covers:
            wanted = {mesh.vertex_groups[m.vertex_group].index for m in covers
                      if m.vertex_group in mesh.vertex_groups}
            ids = [v.index for v in mesh.data.vertices if any(g.group in wanted for g in v.groups)]
            mesh.vertex_groups.new(name=PREVIEW).add(ids, 1, 'REPLACE')
            m = mesh.modifiers.new(PREVIEW, 'MASK')
            m.vertex_group, m.invert_vertex_group = PREVIEW, True
            m.show_render = m.show_expanded = False
            mesh.modifiers.move(len(mesh.modifiers) - 1, 0)     # hidden skin is not deformed


def refresh(scene, rig):
    """Match physics to a new animation; an old bake would no longer fit."""
    worn = [o for o in garments(rig) if cloth_modifier(o)]
    if any(cloth_modifier(o).point_cache.is_baked for o in worn):
        bpy.ops.ptcache.free_bake_all()
    for o in worn:
        last_frames(scene, o)
    show_physics(scene, worn)
    lighten(scene, rig)
    return len(worn)


def bake(context, rig):
    n = refresh(context.scene, rig)
    if not n:
        raise ValueError('No clothes with physics to calculate')
    object_mode(context)
    for o in garments(rig):     # only what is shown can be baked
        if cloth_modifier(o):
            cloth_modifier(o).show_viewport = True
    lighten(context.scene, rig)     # wakes the collision body
    context.view_layer.update()
    bpy.ops.ptcache.bake_all(bake=True)
    show_physics(context.scene, garments(rig))
    if all(m.point_cache.is_baked for m in map(cloth_modifier, garments(rig)) if m):
        rest_collision(rig)
    return n
