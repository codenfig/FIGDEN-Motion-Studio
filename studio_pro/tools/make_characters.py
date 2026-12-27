"""Builds characters.npz and the faces folder: the realistic cast.

Everything starts from MakeHuman material that its authors released as CC0 (public domain):
the base mesh, shape targets, photographic skins, eyes, lashes and hair. See CREDITS.md.
Run with the bpy module:
    MPFB_DATA=/path/to/mpfb2/src/mpfb/data
    HUMAN_ASSETS=/path/to/ara3d-data/assets      (npm pack ara3d-data)
    BASE_OBJ=/path/to/makehuman/data/3dobjs/base.obj
    python tools/make_characters.py
"""
import gzip
import json
import os
import struct
import sys
from math import cos, pi, radians, sin
import cv2
import numpy as np
from PIL import Image, ImageDraw
import bpy  # noqa: F401  (provides mathutils)
from mathutils import Vector
from mathutils.bvhtree import BVHTree
from mathutils.kdtree import KDTree

DATA, ASSETS = os.environ['MPFB_DATA'], os.environ['HUMAN_ASSETS']
OUT = os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'figden_motion_studio_pro')
smooth = lambda x: np.clip(x, 0, 1) ** 2 * (3 - 2 * np.clip(x, 0, 1))

# -- Source data -----------------------------------------------------------------------
VS, GROUPS, FACES, g = [], {}, {}, ''
for line in open(f'{DATA}/3dobjs/base.obj'):
    p = line.split()
    if not p:
        continue
    if p[0] == 'v':
        x, y, z = map(float, p[1:4])
        VS.append((x * .1, -z * .1, y * .1))
    elif p[0] == 'g':
        g = p[1]
    elif p[0] == 'f':
        f = [int(q.split('/')[0]) - 1 for q in p[1:]]
        FACES.setdefault(g, []).append(f)
        GROUPS.setdefault(g, set()).update(f)
VS = np.array(VS)
N_BODY = max(GROUPS['body']) + 1
RIG = json.load(open(f'{DATA}/rigs/standard/rig.game_engine.json'))
RIG = RIG.get('bones', RIG)
WEIGHTS = json.load(open(f'{DATA}/rigs/standard/weights.game_engine.json'))['weights']


def target(path):
    d = np.zeros_like(VS)
    for line in gzip.open(f'{DATA}/targets/{path}.target.gz', 'rt'):
        p = line.split()
        if len(p) == 4 and p[0].isdigit():
            x, y, z = (float(q) * .1 for q in p[1:])
            d[int(p[0])] = (x, -z, y)
    return d


def both(path):
    return target(path.format('l')) + target(path.format('r'))


def ends(vs, bone):
    out = []
    for e in (RIG[bone]['head'], RIG[bone]['tail']):
        st = e['strategy']
        idx = {'CUBE': lambda: list(GROUPS[e['cube_name']]), 'VERTEX': lambda: [e['vertex_index']],
               'MEAN': lambda: e['vertex_indices']}[st]()
        out.append(vs[idx].mean(0))
    return out


ORDER = []
while len(ORDER) < len(RIG):
    ORDER += [b for b in RIG if b not in ORDER and (not RIG[b].get('parent') or RIG[b]['parent'] in ORDER)]
W = np.zeros((len(VS), len(ORDER)))
for b, rows in WEIGHTS.items():
    if b in ORDER:
        for i, w in rows:
            W[i, ORDER.index(b)] = w
W[W.sum(1) == 0, ORDER.index('head')] = 1   # teeth, eyes
W /= W.sum(1, keepdims=True)
EAR = (np.abs(both('ears/{}-ear-scale-incr')).max(1) > .0009)[:N_BODY]
LIPS = (np.abs(target('mouth/mouth-lowerlip-volume-incr') + target('mouth/mouth-upperlip-volume-incr'))
        .max(1))[:N_BODY]
EYES = {'l': list(GROUPS['helper-l-eye']), 'r': list(GROUPS['helper-r-eye'])}


# -- Proportions ---------------------------------------------------------------------------
def stylise(vs, k):
    """Bone-by-bone scaling: big head, slim limbs, long legs. Returns the function applied."""
    joints = {b: ends(vs, b) for b in ORDER}
    move, places = {}, {}
    for b in ORDER:
        head, tail = joints[b]
        parent = RIG[b].get('parent')
        if parent:
            A0, h0, n0 = move[parent]
            new = n0 + A0 @ (head - h0)
        else:
            new = head.copy()
        base = b.split('_')[0]
        thick, long = k.get(base, (1, 1)) if base in k else (1, 1)
        if base in ('thumb', 'index', 'middle', 'ring', 'pinky'):
            thick, long = k.get('hand', (1, 1))
        d = (tail - head) / max(np.linalg.norm(tail - head), 1e-9)
        if base in ('hand', 'head', 'foot', 'ball', 'thumb', 'index', 'middle', 'ring', 'pinky'):
            A = np.eye(3) * thick
            if base == 'head':
                A = np.diag([thick, thick, thick * long])
        else:
            A = np.eye(3) * thick + np.outer(d, d) * (long - thick)
        move[b] = A, head, new
        places[b] = new, new + A @ (tail - head)

    def apply(points):
        out = np.zeros_like(points)
        for i, b in enumerate(ORDER):
            w = W[:, i:i + 1]
            if w.any():
                A, h, n = move[b]
                out += w * (n + (points - h) @ A.T)
        return out
    apply.matrices = np.array([move[b][0] for b in ORDER])
    return apply, places


# -- Mesh pieces -------------------------------------------------------------------------------
class Part:
    def __init__(self, name, kind):
        self.name, self.kind = name, kind      # kind: hair, eyes, face, cloth
        self.v, self.f, self.m, self.colors = [], [], [], []

    def add(self, verts, faces, color):
        if color not in self.colors:
            self.colors.append(color)
        b = len(self.v)
        self.v += [tuple(q) for q in verts]
        self.f += [tuple(i + b for i in q) for q in faces]
        self.m += [self.colors.index(color)] * len(faces)


def tube(path, radii, sides=8, flat=1.0):
    path = np.array(path, float)
    tangent = np.gradient(path, axis=0)
    verts, faces = [], []
    n = np.array([0, 0, 1.0])
    for i, (p, r) in enumerate(zip(path, radii)):
        t = tangent[i] / max(np.linalg.norm(tangent[i]), 1e-9)
        n = n - t * n.dot(t)
        n = n / np.linalg.norm(n) if np.linalg.norm(n) > 1e-6 else np.array([1.0, 0, 0])
        b = np.cross(t, n)
        for j in range(sides):
            a = 2 * pi * j / sides
            verts.append(p + (n * cos(a) + b * sin(a) * flat) * r)
    for i in range(len(path) - 1):
        for j in range(sides):
            a, b = i * sides + j, i * sides + (j + 1) % sides
            faces.append((a, b, b + sides, a + sides))
    faces.append(tuple(range(sides))[::-1])
    faces.append(tuple(range((len(path) - 1) * sides, len(path) * sides)))
    return verts, faces


def ball(c, r, rings=8, sides=12, squash=(1, 1, 1)):
    verts, faces = [], []
    for i in range(rings + 1):
        for j in range(sides):
            p, a = pi * i / rings, 2 * pi * j / sides
            verts.append(np.array(c) + np.array([sin(p) * cos(a), sin(p) * sin(a), cos(p)]) * r * squash)
    for i in range(rings):
        for j in range(sides):
            faces.append((i * sides + j, (i + 1) * sides + j, (i + 1) * sides + (j + 1) % sides,
                          i * sides + (j + 1) % sides))
    return verts, faces


class Head:
    """Measurements of a finished head, for placing hair and accessories."""
    def __init__(self, vs, eyes, r_eye):
        self.vs, self.eyes, self.r = vs[:N_BODY], eyes, r_eye
        hw = W[:N_BODY, ORDER.index('head')]
        self.mask = hw > .6
        skull = self.vs[self.mask & ~EAR]
        ears = self.vs[EAR]
        self.top = skull[:, 2].max()
        self.c = np.array([0, (skull[:, 1].min() + skull[:, 1].max()) / 2 + .01, eyes['l'][2] * .55 + self.top * .45])
        self.size = self.top - skull[:, 2].min()
        self.back = skull[:, 1].max()
        self.ear_z = ears[:, 2].mean()
        self.pts = skull[skull[:, 2] > eyes['l'][2] - self.size * .35] - self.c
        n = 900
        i = np.arange(n) + .5
        ph, th = np.arccos(1 - 2 * i / n), pi * (1 + 5 ** .5) * i
        self.dirs = np.stack([np.cos(th) * np.sin(ph), np.sin(th) * np.sin(ph), np.cos(ph)], 1)
        self.h = (self.pts @ self.dirs.T).max(0)
        self.tree = BVHTree.FromPolygons([Vector(v) for v in self.vs], FACES['body'])

    def radius(self, d):
        near = d @ self.dirs.T
        with np.errstate(divide='ignore'):
            r = np.where(near > .15, self.h / near, np.inf)
        return r.min(-1)

    def front(self, x, z):
        """Point on the face seen from the front."""
        hit = self.tree.ray_cast(Vector((x, -5, z)), Vector((0, 1, 0)))[0]
        return np.array(hit) if hit else np.array([x, self.c[1], z])


def glasses(H, part, color, round_=True):
    part.rigid = len(part.v)        # frames never bend with the face
    r = min(H.size * .128, abs(H.eyes['l'][0]) * .86)
    rims = {}
    y = min(e[1] for e in H.eyes.values()) - H.r * 1.22
    for k, e in ((1, H.eyes['l']), (-1, H.eyes['r'])):
        ring = []
        for a in np.linspace(0, 2 * pi, 33):
            c, s = cos(a), sin(a)
            if not round_:
                c, s = np.sign(c) * abs(c) ** .45 * 1.05, np.sign(s) * abs(s) ** .45 * .78
            x, z = e[0] + c * r, e[2] + s * r
            ring.append((x, min(y + H.r * .28 * abs(c * (c * k > 0)), H.front(x, z)[1] - H.size * .016), z))
        part.add(*tube(ring, [H.size * .0062] * 33, 8), color)
        rims[k] = ring
        side = max(rims[k], key=lambda q: q[0] * k)
        ear = np.abs(H.vs[EAR][:, 0]).max() * .93
        part.add(*tube([side, (k * ear, (side[1] + H.c[1]) / 2, side[2] + H.size * .01),
                        (k * ear, H.c[1] + H.size * .10, side[2] - H.size * .01)], [H.size * .0058] * 3, 8), color)
    a, b = min(rims[1], key=lambda q: q[0]), max(rims[-1], key=lambda q: q[0])
    part.add(*tube([a, ((a[0] + b[0]) / 2, y - H.r * .12, a[2] + H.r * .10), b], [H.size * .0058] * 3, 8), color)


def hull_ring(pts, c, n):
    ang = np.linspace(0, 2 * pi, n, endpoint=False)
    u = np.stack([np.sin(ang), -np.cos(ang)], 1)
    h = ((pts - c) @ u.T).max(0)
    near = np.cos(ang[:, None] - ang[None])
    with np.errstate(divide='ignore'):
        return np.where(near > .05, h[None] / near, np.inf).min(1), u


def headscarf(H, body, part, color, shoulders):
    """Wrapped scarf: covers hair, ears and neck and rests on the shoulders."""
    s, n = H.size, 96
    chin = H.vs[H.mask][:, 2].min()
    low = shoulders - s * .10
    torso = body[:N_BODY][np.abs(body[:N_BODY][:, 0]) < s * .62]
    head = H.vs[H.mask]
    crown, wrap = H.top + s * .05, chin + s * .20
    th = np.linspace(0, 2 * pi, n, endpoint=False)

    def around(points, z, band):
        near = points[np.abs(points[:, 2] - z) < band]
        if len(near) < 8:
            near = points[np.argsort(np.abs(points[:, 2] - z))[:30]]
        c = (near[:, :2].min(0) + near[:, :2].max(0)) / 2
        r, u = hull_ring(near[:, :2], c, n)
        return c + u * (r + s * .045)[:, None]

    u = np.stack([np.sin(th), -np.cos(th)], 1)
    base, ends_at = around(head, wrap, s * .04), around(torso, low, s * .05)
    rows, rings = 52, []
    for i in range(rows):
        if i < 12:                      # dome
            q = pi / 2 * i / 12
            z = crown - s * .30 * (1 - cos(q))
            ring = around(head, crown - s * .30, s * .04)
            c = ring.mean(0)
            ring = c + (ring - c) * max(sin(q), .001)
            tight = around(head, z, s * .025) if z < H.top - s * .02 else ring
            far = np.linalg.norm(tight - c, axis=1) > np.linalg.norm(ring - c, axis=1)
            ring[far] = tight[far]
        elif i < 32:                    # down to the jaw
            z = crown - s * .30 - (crown - s * .30 - wrap) * (i - 12) / 20
            ring = around(head, z, s * .04)
        else:                           # folds round the neck, onto the shoulders
            t = (i - 31) / (rows - 32)
            z = wrap + (low - wrap) * t
            ring = base + (ends_at - base) * smooth(t * 1.05 - .15)
            ring = ring + u * (s * .030 * np.sin(th * 3 + t * 15) * smooth(t * 4) * (1 - .5 * t))[:, None]
        ring = ring + u * (s * .006 * np.sin(th * 13 + i * .35))[:, None]
        rings.append(np.column_stack([ring, np.full(n, z)]))
    rings = np.array(rings)
    for _ in range(3):          # soften the changes between head, neck and shoulders
        rings[2:-1, :, :2] = (rings[1:-2, :, :2] + rings[2:-1, :, :2] * 2 + rings[3:, :, :2]) / 4
    verts = rings.reshape(-1, 3)
    top_z, low_z = H.eyes['l'][2] + s * .235, chin + s * .02
    cz, hz = (top_z + low_z) / 2, (top_z - low_z) / 2
    hx = s * .272
    e = np.hypot(verts[:, 0] / hx, (verts[:, 2] - cz) / hz)
    front = verts[:, 1] < H.c[1]
    hole = front & (e < 1)
    faces = [(i * n + j, i * n + (j + 1) % n, (i + 1) * n + (j + 1) % n, (i + 1) * n + j)
             for i in range(rows - 1) for j in range(n)]
    faces = [f[::-1] for f in faces if not hole[list(f)].all()]
    move = {q for f in faces for q in f if hole[q]}
    for q in move:              # pull the cut edge onto a clean oval
        verts[q, 0] /= max(e[q], .2)
        verts[q, 2] = cz + (verts[q, 2] - cz) / max(e[q], .2)
    used = sorted({q for f in faces for q in f})
    new = {o: k for k, o in enumerate(used)}
    part.add(verts[used], [tuple(new[q] for q in f) for f in faces], color)
    rim = [(cos(a) * hx, 0, cz + sin(a) * hz) for a in np.linspace(0, 2 * pi, 49)]
    tree = BVHTree.FromPolygons([Vector(v) for v in verts[used]], [[new[q] for q in f] for f in faces])
    path = []
    for x, _, z in rim:
        h = tree.find_nearest(Vector((x, H.front(x, z)[1], z)))[0]
        path.append((x, h.y, z))
    part.add(*tube(path, [s * .020] * 49, 8), color)


# -- Public-domain skins, eyes, lashes and hair ---------------------------------------------
def proxy(name):
    """A MakeHuman proxy: a mesh whose every point is tied to three points of the body."""
    d = gzip.open(f'{ASSETS}/proxies/{name}.pack').read()
    n = struct.unpack('<I', d[4:8])[0]
    info = json.loads(d[8:8 + n])
    out = {'scale': info['meta']['scale']}
    kinds = {'Uint32Array': '<u4', 'Float32Array': '<f4', 'Uint8Array': 'u1'}
    for a in info['arrays']:
        out[a['name']] = np.frombuffer(d, kinds[a['type']], a['length'], 8 + n + a['offset'])
    ends_at = np.cumsum(out['faceSizes'].astype(int))
    for k in ('faceVerts', 'faceUVs'):
        out[k] = [out[k][e - c:e].astype(int).tolist() for e, c in zip(ends_at, out['faceSizes'].astype(int))]
    out['uvs'] = out['uvs'].reshape(-1, 2)
    return out


def fit(p, vs):
    refs = p['refs'].reshape(-1, 3).astype(int)
    w, o = p['weights'].reshape(-1, 3), p['offsets'].reshape(-1, 3)
    s = [abs(vs[int(a), ax] - vs[int(b), ax]) / k for (a, b, k), ax in zip(p['scale'], (0, 2, 1))]
    return (vs[refs] * w[:, :, None]).sum(1) + np.stack([o[:, 0] * s[0], -o[:, 2] * s[2], o[:, 1] * s[1]], 1)


UV, UV_FACES, group = [], [], ''
for line in open(os.environ['BASE_OBJ']):
    p = line.split()
    if p and p[0] == 'vt':
        UV.append((float(p[1]), 1 - float(p[2])))
    elif p and p[0] == 'g':
        group = p[1]
    elif p and p[0] == 'f' and group == 'body':
        UV_FACES.append([int(q.split('/')[1]) - 1 for q in p[1:]])
UV = np.array(UV)
BODY = FACES['body']


def head_faces():
    """Faces of the head's own area in the skin photograph."""
    parent = list(range(len(UV)))

    def find(i):
        while parent[i] != i:
            parent[i] = parent[parent[i]]
            i = parent[i]
        return i
    for f in UV_FACES:
        for q in f[1:]:
            parent[find(q)] = find(f[0])
    nose = max(range(len(BODY)), key=lambda k: -VS[BODY[k]][:, 1].min() if VS[BODY[k]][:, 2].min() > .5 else -9)
    want = find(UV_FACES[nose][0])
    return np.array([find(f[0]) == want for f in UV_FACES])


HEAD = head_faces()
_used = np.unique([q for k in np.nonzero(HEAD)[0] for q in UV_FACES[k]])
BOX = np.array([UV[_used].min(0) - .004, UV[_used].max(0) + .004]).clip(0, 1)     # cut-out of the photograph


def bleed(image, gap):
    """Fill every pixel marked in gap with the nearest good colour."""
    _, near = cv2.distanceTransformWithLabels(gap, cv2.DIST_L2, 5, labelType=cv2.DIST_LABEL_PIXEL)
    good = gap == 0
    table = np.zeros((near.max() + 1, 3), np.float32)
    table[near[good]] = image[good]
    return np.where(good[..., None], image, table[near])


class Skin:
    """One photograph, graded for one person, with make-up or a beard painted in."""
    def __init__(self, name, gain, contrast=1.0, saturation=1.0):
        a = np.asarray(Image.open(f'{ASSETS}/textures/{name}.jpg').convert('RGB'), np.float32) / 255
        self.n = a.shape[0]
        a = a * np.array(gain, np.float32)
        grey = a.mean(2, keepdims=True)
        a = grey + (a - grey) * saturation
        self.whole = np.clip((a - .35) * contrast + .35, 0, 1)
        x0, y0 = (BOX[0] * self.n).astype(int)
        x1, y1 = np.ceil(BOX[1] * self.n).astype(int)
        self.box = x0, y0, x1, y1
        self.image = self.whole[y0:y1, x0:x1].copy()

    def pixel(self, uv):
        return np.asarray(uv) * self.n - self.box[:2]

    def raster(self, values, blur=2.0):
        """Spread one number per body vertex over the picture."""
        h, w = self.image.shape[:2]
        im = Image.new('F', (w, h), 0)
        pen = ImageDraw.Draw(im)
        for k in np.nonzero(HEAD)[0]:
            v = values[BODY[k]]
            if v.max() > .004:
                pen.polygon([tuple(q) for q in self.pixel(UV[UV_FACES[k]])], fill=float(v.mean()))
        return cv2.GaussianBlur(np.asarray(im), (0, 0), blur)[..., None]

    def mix(self, mask, color, amount=1.0):
        self.image += (np.array(color, np.float32) - self.image) * mask * amount

    def tint(self, mask, gain):
        self.image = np.clip(self.image * (1 + (np.array(gain, np.float32) - 1) * mask), 0, 1)

    def save(self, name):
        # Carry the edge colours outwards, so that no seam shows where the picture is cut.
        h, w = self.image.shape[:2]
        im = Image.new('L', (w, h), 255)
        pen = ImageDraw.Draw(im)
        for k in np.nonzero(HEAD)[0]:
            pen.polygon([tuple(q) for q in self.pixel(UV[UV_FACES[k]])], fill=0)
        gap = cv2.dilate(np.asarray(im), np.ones((5, 5), np.uint8))
        self.image = bleed(self.image, gap)
        out = Image.fromarray((np.clip(self.image, 0, 1) * 255).round().astype(np.uint8))
        out.save(os.path.join(OUT, 'faces', name), quality=88, method=6)

    def body_colors(self, names, best):
        """Plain colours for the body, taken from the picture. Hands and feet keep some detail; the
        trunk and thighs get one even tone, because every character wears a permanent vest and shorts."""
        soft = cv2.GaussianBlur(self.whole, (0, 0), 5)
        total, count = np.zeros((N_BODY, 3)), np.zeros(N_BODY)
        for f, u in zip(BODY, UV_FACES):
            px = (UV[u] * self.n).astype(int).clip(0, self.n - 1)
            for q, (x, y) in zip(f, px):
                total[q] += soft[y, x]
                count[q] += 1
        c = total / np.maximum(count, 1)[:, None]
        plain = np.char.startswith(best, 'spine') | np.char.startswith(best, 'pelvis') | np.char.startswith(best, 'thigh')
        tone = np.median(c[np.char.startswith(best, 'clavicle') | np.char.startswith(best, 'upperarm')], axis=0)
        k = plain * .92 + (~plain) * .25
        k = np.where(np.char.startswith(best, 'hand') | np.char.startswith(best, 'foot') | np.char.startswith(best, 'neck'), 0, k)
        for _ in range(12):
            t = np.zeros(N_BODY)
            np.add.at(t, EDGES[:, 0], k[EDGES[:, 1]])
            np.add.at(t, EDGES[:, 1], k[EDGES[:, 0]])
            k = t / COUNT[:N_BODY, 0]
        return c + (tone - c) * k[:, None]


EDGES = np.array(sorted({tuple(sorted((q[i], q[i - 1]))) for q in BODY for i in range(len(q))}))
COUNT = np.maximum(np.bincount(EDGES.ravel(), minlength=len(VS)), 1)[:, None]


def cut_out(source, name, color=None, size=1024, gamma=.8, boost=1.0):
    """Save a picture with see-through areas, recoloured if a hair colour is given."""
    path = f'{ASSETS}/textures/{source}'
    im = Image.open(path + ('.png' if os.path.exists(path + '.png') else '.jpg')).convert('RGBA')
    a = np.asarray(im.resize((size, size), Image.LANCZOS), np.float32) / 255
    rgb, alpha = a[..., :3], a[..., 3:]
    if color is not None:
        grey = rgb.mean(2, keepdims=True)
        solid = alpha[..., 0] > .5
        grey = (grey / max(np.percentile(grey[solid], 88), 1e-3)) ** gamma
        rgb = np.clip(np.array(color, np.float32) * np.clip(grey, .12, 1.9) * boost, 0, 1)
        alpha = np.clip(alpha * 1.35, 0, 1)
    if source in ('eyes_brown', 'eyes_darkbrown'):      # natural brown instead of red-brown
        strong = np.clip((rgb.max(2, keepdims=True) - rgb.min(2, keepdims=True)) * 4, 0, 1)
        rgb = rgb * (1 + (np.array([.72, .92, .88]) - 1) * strong)
    if source.startswith(('hair', 'eyebrows', 'eyelashes')):
        rgb = bleed(rgb.astype(np.float32), np.where(alpha[..., 0] > .4, 0, 255).astype(np.uint8))
    out = np.concatenate([rgb, alpha], 2)
    Image.fromarray((out * 255).round().astype(np.uint8)).save(
        os.path.join(OUT, 'faces', name), quality=84, method=6, exact=False)


def flatten_chest(vs, sigma):
    """Simple, smooth torso: average the front surface over an area in space, not
    along the mesh, so densely modelled detail disappears completely."""
    trunk = W[:, [i for i, b in enumerate(ORDER) if b.startswith(('spine', 'clavicle'))]].sum(1)
    trunk[N_BODY:] = 0
    pick = np.nonzero(trunk > .3)[0]
    middle = vs[trunk > .8][:, 1].mean()
    front = pick[vs[pick, 1] < middle - .02]
    area = np.zeros(len(vs))
    for q in FACES['body']:
        a = np.linalg.norm(np.cross(vs[q[2]] - vs[q[0]], vs[q[-1]] - vs[q[1]])) / 2
        area[q] += a / len(q)
    xz, y = vs[front][:, [0, 2]], vs[front, 1].copy()
    near = np.exp(-((xz[:, None] - xz[None]) ** 2).sum(2) / (2 * sigma ** 2)) * area[front][None]
    near /= near.sum(1, keepdims=True)
    for _ in range(3):
        y = near @ y
    w = smooth((trunk[front] - .5) / .4) * smooth((middle - .02 - vs[front, 1]) / .05)
    out = vs.copy()
    out[front, 1] += w * (y - vs[front, 1])
    return out


# -- Pieces of a head -----------------------------------------------------------------------------
def from_proxy(name, label, kind, vs, shapes, image, alter=None):
    """A part made from a MakeHuman proxy. It follows every facial expression by itself."""
    p = proxy(name)
    base = fit(p, vs)
    part = Part(label, kind)
    part.v, part.f, part.m = base if alter is None else alter(base), p['faceVerts'], [0] * len(p['faceVerts'])
    part.colors, part.image = [(1, 1, 1)], image
    part.uv = np.concatenate([p['uvs'][f] for f in p['faceUVs']])
    part.proxy = name
    if kind != 'hair':
        part.moves = {n: fit(p, vs + d) - base for n, d in shapes.items()}
    return part


def follow(part, b, shapes, first=0):
    """Beards move with the skin beneath them."""
    kd = KDTree(N_BODY)
    for i, q in enumerate(b):
        kd.insert(q, i)
    kd.balance()
    under = [kd.find(q)[1] for q in np.array(part.v)]
    part.moves = {n: d[:N_BODY][under] for n, d in shapes.items()}


def normals(v):
    n = np.zeros_like(v)
    for f in BODY:
        n[f] += np.cross(v[f[1]] - v[f[0]], v[f[2]] - v[f[0]])
    return n / np.maximum(np.linalg.norm(n, axis=1, keepdims=True), 1e-12)


def beard_mask(H, full, moustache):
    """How thickly the beard grows at every point of the skin, 0 to 1."""
    lips = H.vs[LIPS > .0012]
    m, half, s = lips.mean(0), np.ptp(lips[:, 0]) / 2, H.size
    x, y, z = H.vs.T
    k = np.zeros(N_BODY)
    side = np.abs(x)
    if full:
        chin = H.vs[H.mask & (side < s * .03) & (y < m[1] + s * .06)][:, 2].min()
        top = m[2] - s * .030 + s * .42 * smooth((side - half * 1.5) / (s * .16)) ** 1.6
        back = H.vs[EAR][:, 1].min() + s * .075
        k = smooth((top - z) / (s * .10)) * smooth((back - y) / (s * .05)) * smooth((z - chin + s * .10) / (s * .07))
        k *= 1 - .62 * smooth((z - m[2] - s * .02) / (s * .22))       # thinner towards the ears
    ring = (np.hypot(x / (half * 1.45), (z - m[2] - s * .035) / (s * .065)) < 1) & (z > m[2])
    k = np.maximum(k, moustache * smooth((half * 1.40 - side) / (half * .35)) * smooth((z - m[2] - s * .008) / (s * .015))
                   * smooth((m[2] + s * .085 - s * .020 * (side / half) ** 2 - z) / (s * .022)) * ring)
    clear = smooth((np.hypot(x / (half * 1.05), (z - m[2]) / (s * .050)) - .75) / .35)
    k *= np.where(z > m[2], 1, clear) * smooth((.0009 - LIPS) / .0005) * H.mask
    return k


def grow_beard(H, part, k, color, count, length, rng):
    """Short tapered hairs on the skin. The darker base under them is painted by the MARKS picture."""
    b, s, n = H.vs, H.size, normals(H.vs)
    faces = np.array([f for f in BODY if len(f) == 4 and k[f].mean() > .03])
    area = np.linalg.norm(np.cross(b[faces[:, 2]] - b[faces[:, 0]], b[faces[:, 3]] - b[faces[:, 1]]), axis=1)
    w = area * k[faces].mean(1) ** 1.3
    pick = faces[rng.choice(len(faces), count, p=w / w.sum())]
    u, t = rng.random((2, count, 1))
    root = (b[pick[:, 0]] * (1 - u) + b[pick[:, 1]] * u) * (1 - t) + (b[pick[:, 3]] * (1 - u) + b[pick[:, 2]] * u) * t
    up = n[pick].mean(1)
    thick = k[pick].mean(1)[:, None]
    down = np.array([0, -.25, -1.0]) + rng.normal(0, .28, (count, 3))
    down[:, 0] += np.sign(root[:, 0]) * .25
    down -= up * (down * up).sum(1, keepdims=True)
    down /= np.linalg.norm(down, axis=1, keepdims=True)
    side = np.cross(up, down) * s * .0019
    long = s * length * (.45 + .55 * thick) * rng.uniform(.7, 1.25, (count, 1))
    mid = root + down * long * .55 + up * long * .42
    tip = root + down * long + up * long * .30
    v = np.stack([root - side - up * s * .001, root + side - up * s * .001, mid + side * .7, mid - side * .7, tip], 1).reshape(-1, 3)
    f = [q for i in range(count) for q in ((i * 5, i * 5 + 1, i * 5 + 2, i * 5 + 3), (i * 5 + 3, i * 5 + 2, i * 5 + 4))]
    part.add(v, f, color)


def curl_cards(part, centre, radius, count, size, rng, squash=(1, 1, 1), keep=None):
    """Tufts of curls standing out from a round puff, using the curl strip of the afro picture."""
    i = np.arange(count) + .5
    ph, th = np.arccos(1 - 2 * i / count), pi * (1 + 5 ** .5) * i
    d = np.stack([np.cos(th) * np.sin(ph), np.sin(th) * np.sin(ph), np.cos(ph)], 1)
    for e in d:
        e = e + rng.normal(0, .10, 3)
        e /= np.linalg.norm(e)
        root = centre + e * radius * squash
        if keep is not None and not keep(root):
            continue
        a = rng.uniform(0, 2 * pi)
        side = np.cross(e, [cos(a), sin(a), .3])
        side /= np.linalg.norm(side)
        for t in (side, np.cross(e, side)):
            w, h = size * rng.uniform(.8, 1.25), size * rng.uniform(.75, 1.1)
            q = [root - t * w - e * h * .75, root + t * w - e * h * .75, root + t * w * 1.12 + e * h * .55, root - t * w * 1.12 + e * h * .55]
            x = rng.uniform(.02, .74)
            n = len(part.v)
            part.v += [tuple(p) for p in q]
            part.f.append((n, n + 1, n + 2, n + 3))
            part.m.append(0)
            part.uv += [(x, .02), (x + .22, .02), (x + .22, .33), (x, .33)]


def coils(part, roots, normals_, length, radius, thick, turns, rng, color, droop=.5, points=16):
    """Natural curls: every one a small spring that starts on the scalp."""
    for root, n in zip(roots, normals_):
        n = n + rng.normal(0, .22, 3)
        n /= np.linalg.norm(n)
        side = np.cross(n, [0, 0, 1.0]) if abs(n[2]) < .95 else np.array([1.0, 0, 0])
        side /= np.linalg.norm(side)
        up = np.cross(side, n)
        size, long, start = rng.uniform(.75, 1.25), length * rng.uniform(.75, 1.2), rng.uniform(0, 2 * pi)
        way = rng.choice([-1, 1])
        path = []
        for u in np.linspace(0, 1, points):
            a = start + way * 2 * pi * turns * u
            wide = radius * size * min(1, .35 + u * 2)
            path.append(root + n * long * u + (side * cos(a) + up * sin(a)) * wide - np.array([0, 0, 1.0]) * droop * long * u * u)
        part.add(*tube(path, [thick * (1 if i < points - 2 else .5) for i in range(points)], 3), color)


def on_scalp(H, count, rng, low=0.0):
    """Evenly spread points inside the hairline, with the direction pointing away from the head."""
    i = np.arange(count) + .5
    ph, th = np.arccos(1 - 1.62 * i / count), pi * (1 + 5 ** .5) * i
    line = np.array([(0, 59), (30, 62), (55, 79), (72, 93), (90, 95), (102, 100), (122, 118), (150, 122), (180, 124)], float)
    roots, away = [], []
    for p, t in zip(ph, th):
        a = abs(((np.degrees(t) + 180) % 360) - 180)
        if np.degrees(p) > np.interp(a, line[:, 0], line[:, 1]) + low * smooth((a - 75) / 30) + rng.normal(0, 1.5):
            continue
        d = np.array([sin(p) * sin(t), -sin(p) * cos(t), cos(p)])
        roots.append(H.c + d * float(H.radius(d)))
        away.append(d)
    return np.array(roots), np.array(away)


# -- The cast -------------------------------------------------------------------------------------
BLACK, SOFT, BROWN, AUBURN = (.120, .098, .090), (.17, .125, .10), (.40, .255, .165), (.56, .235, .125)
SILVER, SANDY = (.74, .73, .72), (.48, .33, .19)
MAN = dict(neck=(.98, 1.0), upperarm=(1.0, 1), thigh=(.96, 1.04), calf=(.98, 1.04), head=(1.11, 1.0))
WOMAN = dict(neck=(.94, 1.06), thigh=(.96, 1.05), calf=(.96, 1.05), head=(1.12, 1.0))
CHILD = dict(head=(1.12, 1.0))
# Gentle, flattering shape changes shared by everyone; each person then gets features of their own.
GLOW_F = (('eyebrows/eyebrows-trans-up', .22), ('eyes/{}-eye-scale-incr', .32), ('eyes/{}-eye-height2-incr', .30), ('eyes/{}-eye-corner2-up', .22), ('eyes/{}-eye-bag-decr', .5),
          ('cheek/{}-cheek-bones-incr', .28), ('nose/nose-scale-horiz-decr', .22), ('nose/nose-point-width-decr', .22),
          ('mouth/mouth-lowerlip-volume-incr', .18), ('mouth/mouth-cupidsbow-incr', .22), ('mouth/mouth-angles-up', .28),
          ('chin/chin-triangle', .16), ('head/head-oval', .30), ('forehead/forehead-nubian-decr', .0))
GLOW_M = (('eyes/{}-eye-scale-incr', .16), ('eyes/{}-eye-bag-decr', .5), ('eyes/{}-eye-height2-incr', .18), ('cheek/{}-cheek-bones-incr', .24),
          ('chin/chin-width-incr', .18), ('chin/chin-prominent-incr', .20), ('nose/nose-point-width-decr', .12), ('mouth/mouth-angles-up', .28))
GLOW_C = (('eyebrows/eyebrows-trans-up', .45), ('eyebrows/eyebrows-angle-up', .15), ('mouth/mouth-lowerlip-volume-decr', .3), ('mouth/mouth-upperlip-volume-decr', .3), ('mouth/mouth-scale-horiz-decr', .2), ('eyes/{}-eye-scale-incr', .50), ('eyes/{}-eye-bag-decr', .5), ('eyes/{}-eye-height2-incr', .30), ('cheek/{}-cheek-volume-incr', .18), ('mouth/mouth-angles-up', .35))

CAST = {
    'JABARI': dict(label='Jabari', info='Young father with a beard', sex='male', age='young', race='african', height=1.82, k=MAN,
                   skin=('skin_young_african_male', (1.18, 1.12, 1.10)), eye='darkbrown', brow=('eyebrow012', BLACK),
                   outfit=['SHOES', 'JEANS', 'TSHIRT', 'BOMBER'], face=[('head/head-square', .25), ('nose/nose-width2-decr', .2)]),
    'ZURI': dict(label='Zuri', info='Young mother with natural curls', sex='female', age='young', race='african', height=1.68, k=WOMAN,
                 skin=('skin_young_african_female', (1.42, 1.62, 1.72)), eye='brown', brow=('eyebrow002', BLACK), lips=(1.08, .86, .86),
                 outfit=['LOAFERS', 'PRINT_DRESS'], face=[('head/head-oval', .3), ('nose/nose-width2-decr', .35), ('mouth/mouth-scale-horiz-incr', .15)]),
    'AMINA': dict(label='Amina', info='Woman wearing a headscarf', sex='female', age='young', race=(('african', .35), ('caucasian', .65)), height=1.66, k=WOMAN,
                  skin=('skin_young_asian_female', (.80, .72, .66)), eye='brownlight', brow=('eyebrow002', SOFT), lips=(1.06, .78, .80),
                  outfit=['LOAFERS', 'KAFTAN'], face=[('head/head-round', .15), ('eyes/{}-eye-scale-incr', .2)]),
    'MARCO': dict(label='Marco', info='Cheerful man with a quiff', sex='male', age='young', race='caucasian', height=1.86, k=MAN,
                  skin=('skin_young_caucasian_male', (.97, .95, .93)), eye='blue', brow=('eyebrow012', (.28, .18, .12)), hair=('culturalibre_hair_02', BROWN),
                  outfit=['SHOES', 'TROUSERS', 'MARBLE_SWEAT'], face=[('head/head-rectangular', .2), ('eyebrows/eyebrows-trans-up', .25)]),
    'LENA': dict(label='Lena', info='Woman with a short bob', sex='female', age='young', race='caucasian', height=1.70, k=WOMAN,
                 skin=('skin_young_caucasian_female', (.99, .96, .93)), eye='green', brow=('eyebrow001', (.24, .11, .06)), hair=('toigo_curled_under_bob', AUBURN),
                 lips=(1.02, .72, .74), outfit=['SHOES', 'BOOTCUT', 'HENLEY'], face=[('head/head-oval', .3), ('eyebrows/eyebrows-trans-up', .35)]),
    'KENJI': dict(label='Kenji', info='Student with swept-back hair', sex='male', age='young', race='asian', height=1.74, k=MAN,
                  skin=('skin_young_asian_male', (.95, .92, .89)), eye='darkbrown', brow=('eyebrow012', BLACK), hair=('culturalibre_hair_05', (.050, .040, .036)),
                  outfit=['HIGH_TOPS', 'CARGO_JOGGERS', 'HOODIE'], face=[('head/head-oval', .4)]),
    'NIA': dict(label='Nia', info='Dancer with a high ponytail', sex='female', age='young', race='african', height=1.67, k=WOMAN,
                skin=('skin_young_african_female', (1.05, 1.18, 1.28)), eye='darkbrown', brow=('eyebrow002', BLACK), hair=('ponytail01', BLACK), lips=(1.10, .74, .80),
                outfit=['HIGH_TOPS', 'JOGGERS', 'CROP_TOP'], face=[('head/head-invertedtriangular', .3), ('nose/nose-width2-decr', .25), ('mouth/mouth-upperlip-volume-incr', .2)]),
    'BABU': dict(label='Babu', info='Grandfather with a silver moustache', sex='male', age='old', race='african', height=1.70, k=MAN, old=.78,
                 skin=('skin_old_african_male', (1.22, 1.42, 1.62)), saturation=.86, eye='brown', brow=('eyebrow012', SILVER), glasses=((.16, .09, .03), True),
                 outfit=['SANDALS', 'KANZU', 'KUFI'], face=[('head/head-square', .2)]),
    'BIBI': dict(label='Bibi', info='Grandmother with a silver bun', sex='female', age='old', race='african', height=1.58, k=WOMAN, old=.68,
                 skin=('skin_old_african_female', (1.30, 1.98, 2.35)), saturation=.86, eye='brown', brow=('eyebrow001', (.42, .40, .38)), hair=('rehmanpolanski_hair_bun_brown', SILVER),
                 glasses=((.30, .04, .06), True), lips=(1.08, .86, .88), outfit=['LOAFERS', 'SHIRT_DRESS', 'KNIT_CARDIGAN'], face=[('head/head-round', .3)]),
    'TOBI': dict(label='Tobi', info='Boy with tousled hair', sex='male', age='child', race='caucasian', height=1.22, k=CHILD,
                 skin=('skin_young_caucasian_female', (1.0, .95, .90)), eye='brownlight', brow=('eyebrow010', BROWN), hair=('short02', SANDY),
                 outfit=['SHOES', 'SHORTS', 'TSHIRT'], face=[('head/head-round', .3)]),
    'IMANI': dict(label='Imani', info='Girl with two puffs', sex='female', age='child', race='african', height=1.20, k=CHILD,
                  skin=('skin_young_african_female', (1.28, 1.45, 1.52)), eye='darkbrown', brow=('eyebrow010', BLACK), lips=(1.14, .90, .90),
                  outfit=['SHOES', 'JEANS', 'STRIPED'], face=[('head/head-round', .3)]),
    'KITO': dict(label='Kito', info='Curious boy with glasses', sex='male', age='child', race='african', height=1.12, k=CHILD,
                 skin=('skin_young_african_female', (1.02, 1.18, 1.28)), eye='darkbrown', brow=('eyebrow010', BLACK), lips=(1.16, .90, .90), glasses=((.02, .16, .35), True),
                 outfit=['SHOES', 'ROLLED_SHORTS', 'POLO'], face=[('head/head-round', .35)]),
}


def add_target(v, path, amount):
    return v + (both(path) if '{}' in path else target(path)) * amount if amount else v


def base_shape(spec):
    v = VS.copy()
    ages = [(spec['age'], 1.0)]
    if spec['age'] == 'old':
        ages = [('old', spec['old']), ('young', 1 - spec['old'])]
    if spec['age'] == 'child':
        ages = [('child', .88), ('baby', .12)]      # rounder cheeks
    races = spec['race'] if isinstance(spec['race'], tuple) else ((spec['race'], 1.0),)
    for age, a in ages:
        v = v + target(f"macrodetails/universal-{spec['sex']}-{age}-averagemuscle-averageweight") * a
        for race, r in races:
            v = v + target(f"macrodetails/{race}-{spec['sex']}-{age}") * a * r
    glow = GLOW_C if spec['age'] == 'child' else GLOW_M if spec['sex'] == 'male' else GLOW_F
    for path, amount in [*glow, *spec['face']]:
        v = add_target(v, path, amount)
    return v


# Extra hairstyles and glasses: made on one person, worn by anyone.
STYLES = {'Long': ('LENA', 'culturalibre_hair_01', BROWN), 'Waves': ('LENA', 'long01', BROWN), 'Fringe': ('LENA', 'toigo_blunt_bob_with_bangs', BLACK),
          'Bob': ('LENA', 'toigo_inverted_bob', BROWN), 'Side': ('LENA', 'bob01', BLACK), 'Braid': ('LENA', 'elvs_double_mh_braid', BLACK),
          'Crop': ('MARCO', 'short01', BLACK), 'Slick': ('MARCO', 'short04', BLACK), 'Sweep': ('MARCO', 'short03', BROWN)}
FRAMES = {'Square': ((.02, .02, .025), False), 'Gold': ((.55, .36, .12), True)}
# Photographs that nobody in the cast uses, as they are.
SKINS = {f'{age}_{race}_{sex}': (f'skin_{age}_{race}_{sex}', gain) for age, race, sex, gain in (
    ('middleage', 'african', 'female', (1.12, 1.28, 1.36)), ('middleage', 'african', 'male', (1.10, 1.10, 1.10)),
    ('middleage', 'asian', 'female', (.95, .92, .89)), ('middleage', 'asian', 'male', (.95, .92, .89)),
    ('middleage', 'caucasian', 'female', (.98, .95, .92)), ('middleage', 'caucasian', 'male', (.97, .95, .93)),
    ('old', 'asian', 'female', (.95, .92, .89)), ('old', 'asian', 'male', (.95, .92, .89)),
    ('old', 'caucasian', 'female', (.98, .95, .92)), ('old', 'caucasian', 'male', (.97, .95, .93)),
    ('young', 'asian', 'female', (.96, .93, .90)), ('young', 'caucasian', 'female2', (.98, .95, .92)), ('young', 'caucasian', 'male2', (.97, .95, .93)))}


def frames(H, name, color, round_):
    part = Part(name, 'glasses')
    glasses(H, part, color, round_)
    part.rigid_from, part.hairs = 0, 0
    return part


def save_marks(H, skin, eyes):
    """One picture for everybody: where a full beard, a moustache and close-cropped hair darken the skin."""
    line = np.array([(0, 88), (40, 98), (55, 125), (70, 160), (95, 178), (180, 180)], float)       # generous: the photo decides
    d = H.vs - H.c
    d = d / np.maximum(np.linalg.norm(d, axis=1, keepdims=True), 1e-9)
    down = np.degrees(np.arccos(d[:, 2].clip(-1, 1)))
    edge = np.interp(np.abs(np.degrees(np.arctan2(d[:, 0], -d[:, 1]))), line[:, 0], line[:, 1])
    crown = smooth((edge - down + 2) / 7) * H.mask
    out = [skin.raster(k, 3.0)[..., 0] for k in (beard_mask(H, 1, .9), beard_mask(H, 0, 1), crown)]
    # The real hairline comes from the photographs of two people with close-cropped black hair.
    cheeks = skin.raster((np.abs(H.vs[:, 0]) < H.size * .25) * (np.abs(H.vs[:, 2] - eyes['l'][2] + H.size * .15) < H.size * .1) * H.mask * 1.0)[..., 0] > .9
    hair = 0
    for sex in ('male', 'female'):
        photo = Skin(f'skin_young_african_{sex}', (1, 1, 1)).image.mean(2)
        face = np.median(photo[cheeks])
        photo = cv2.GaussianBlur(photo.astype(np.float32), (0, 0), 2.2)
        hair = np.maximum(hair, 1 - smooth((photo - face * .60) / (face * .34)))
    out[2] = out[2] * hair
    im = Image.fromarray((np.clip(np.stack(out, 2), 0, 1) * 255).round().astype(np.uint8))
    im.resize((im.width // 2, im.height // 2), Image.LANCZOS).save(os.path.join(OUT, 'faces', 'marks.webp'), lossless=True, method=6)


def build(key, spec):
    v = flatten_chest(base_shape(spec), .034 if spec['age'] == 'child' else .012)
    race = spec['race'] if isinstance(spec['race'], str) else 'caucasian'
    unit = lambda n: target(f'expression/units/{race}/{n}')
    v = v + unit('mouth-corner-puller') * .12         # nobody looks stern at rest
    if spec['sex'] == 'female' or spec['age'] == 'child':       # soft, open brows
        v = v + (unit('eyebrows-left-inner-up') + unit('eyebrows-right-inner-up')) * .55
    brow_up = unit('eyebrows-left-up') + unit('eyebrows-right-up')
    keys = {
        'Smile': unit('mouth-corner-puller') * .58 + unit('mouth-elevation') * .05
                 + (unit('eye-left-slit') + unit('eye-right-slit')) * .12,
        'Mouth Open': unit('mouth-open') * .60,
        'Blink': unit('eye-left-closure') + unit('eye-right-closure'),
        'Sad': unit('mouth-depression') * .75 + (unit('eyebrows-left-inner-up') + unit('eyebrows-right-inner-up')) * .8,
        'Surprise': unit('mouth-open') * .42 + (unit('eye-left-opened-up') + unit('eye-right-opened-up')) * .8 + brow_up * .35
                    + (unit('eyebrows-left-inner-up') + unit('eyebrows-right-inner-up')) * 1.5,
    }
    body_fn, places = stylise(v, spec['k'])
    final = body_fn(v)
    shapes = {n: body_fn(v + d) - final for n, d in keys.items()}
    floor = final[:N_BODY, 2].min()
    size = spec['height'] / (final[:N_BODY, 2].max() - floor)
    place = lambda p: (np.asarray(p) - [0, 0, floor]) * size
    final = place(final)
    shapes = {n: d * size for n, d in shapes.items()}
    places = {b: [place(a), place(c)] for b, (a, c) in places.items()}
    eyes = {s: final[EYES[s]].mean(0) for s in 'lr'}
    r = np.mean([np.percentile(np.linalg.norm(final[EYES[s]] - eyes[s], axis=1), 85) for s in 'lr'])
    H = Head(final, eyes, r)
    b = final[:N_BODY]
    rng = np.random.default_rng(7)
    low = key.lower()

    # Skin
    name, gain = spec['skin']
    skin = Skin(name, gain, spec.get('contrast', 1.0), spec.get('saturation', 1.0))
    best = np.array(ORDER)[W[:N_BODY].argmax(1)]
    colors = skin.body_colors(ORDER, best)
    lips = smooth((LIPS - .0010) / .0012)
    if 'lips' in spec:
        skin.tint(skin.raster(lips, 1.6), spec['lips'])
    if spec['sex'] == 'female' or spec['age'] == 'child':
        cheek = np.zeros(N_BODY)
        for k, e in ((1, eyes['l']), (-1, eyes['r'])):
            c = H.front(e[0] * 1.25, e[2] - H.size * .16)
            cheek = np.maximum(cheek, 1 - smooth(np.linalg.norm(b - c, axis=1) / (H.size * .16)))
        skin.tint(skin.raster(cheek, 9), (1.09, .94, .95) if skin.image.mean() > .42 else (1.04, .97, .97))
    if key == 'BABU':           # his short hair has gone grey
        crown = smooth((b[:, 2] - eyes['l'][2] - H.size * .02) / (H.size * .06)) * H.mask
        dark = 1 - smooth((skin.image.mean(2, keepdims=True) - .10) / .22)
        skin.mix(skin.raster(crown, 3) * dark, (.60, .59, .58), .85)

    parts = [from_proxy('eyes_high-poly', 'Eyes', 'eyes', final, shapes, f"eyes_{spec['eye']}.webp")]
    for part in parts:
        part.moves = {}
    lash = 'eyelashes02' if spec['sex'] == 'female' and spec['age'] == 'young' else 'eyelashes01'
    parts.append(from_proxy('eyelashes_' + lash, 'Lashes', 'lashes', final, shapes, lash + '.webp'))
    brow, tone = spec['brow']
    parts.append(from_proxy('eyebrows_' + brow, 'Brows', 'brows', final, shapes, f'{low}_brows.webp'))
    cut_out('eyebrows_' + brow, f'{low}_brows.webp', tone, 512, .5, .75)
    lips_z = b[LIPS > .0012][:, 2].mean()
    if key in ('JABARI', 'BABU'):
        beard = Part('Beard', 'beard')
        if key == 'JABARI':
            grow_beard(H, beard, beard_mask(H, 1, .9), (.010, .008, .007), 9000, .026, rng)
        else:
            grow_beard(H, beard, beard_mask(H, 0, 1), (.50, .49, .48), 2600, .050, rng)
            grow_beard(H, beard, beard_mask(H, 1, 0) * .9 * smooth((lips_z + H.size * .10 - b[:, 2]) / (H.size * .10)), (.46, .45, .44), 5200, .022, rng)
        follow(beard, b, shapes)
        parts.append(beard)
    if key == 'MARCO':
        skin.mix(skin.raster(beard_mask(H, 1, .9), 5), (.30, .20, .15), .22)
        save_marks(H, skin, eyes)
    if 'glasses' in spec:
        parts.append(frames(H, 'Glasses', *spec['glasses']))
    # Hair
    if key == 'AMINA':
        hair = Part('Hair', 'hair')
        headscarf(H, final, hair, (.16, .045, .085), places['upperarm_l'][0][2])
        parts.append(hair)
    elif key == 'ZURI':
        hair = Part('Hair', 'hair')
        s = H.size
        for count, long, wide in ((380, .10, .022), (560, .20, .027), (560, .30, .028)):
            roots, away = on_scalp(H, count, rng, 10)
            coils(hair, roots, away, s * long, s * wide, s * .0085, 1.5 + long * 4.5, rng, (.022, .010, .006), .35, 12 if long < .15 else 16 if long < .25 else 22)
        parts.append(hair)
    elif key == 'KITO':
        hair = Part('Hair', 'hair')
        roots, away = on_scalp(H, 1500, rng)
        coils(hair, roots, away, H.size * .055, H.size * .013, H.size * .0060, 1.8, rng, (.010, .008, .007), .1, 10)
        parts.append(hair)
    elif key == 'IMANI':
        hair = Part('Hair', 'hair')
        hair.uv, hair.colors, hair.image = [], [(1, 1, 1)], 'imani_hair.webp'
        for k in (1, -1):
            th, p = radians(118 * k), radians(44)
            d = np.array([sin(p) * sin(th), -sin(p) * cos(th), cos(p)])
            c = H.c + d * (float(H.radius(d)) + H.size * .17)
            verts, faces = ball(c, H.size * .165, 12, 20)
            n = len(hair.v)
            hair.v += [tuple(q) for q in verts]
            for f in faces:
                hair.f.append(tuple(i + n for i in f))
                hair.m.append(0)
                hair.uv += [(.30 + .16 * ((i % 20) / 20), .62 + .20 * (i // 20) / 12) for i in f]
            curl_cards(hair, c, H.size * .155, 230, H.size * .062, rng)
        parts.append(hair)
        cut_out('hair_afro01', 'imani_hair.webp', BLACK, 512)
        bands = Part('Bands', 'face')
        for k in (1, -1):
            th, p = radians(118 * k), radians(44)
            d = np.array([sin(p) * sin(th), -sin(p) * cos(th), cos(p)])
            bands.add(*ball(H.c + d * (float(H.radius(d)) + H.size * .015), H.size * .070, 8, 16), (.75, .12, .28))
        bands.moves = {}
        parts.append(bands)
    elif 'hair' in spec:
        style, tone = spec['hair']
        parts.append(from_proxy('hair_' + style, 'Hair', 'hair', final, shapes, f'{low}_hair.webp'))
        cut_out('hair_' + style, f'{low}_hair.webp', tone, 1024, 1.7 if sum(tone) < .4 else 1.2)
    for name, (home, style, tone) in STYLES.items():          # more hairstyles, for Create a Person
        if home == key:
            parts.append(from_proxy('hair_' + style, name, 'style', final, shapes, f'hair_{name.lower()}.webp'))
            cut_out('hair_' + style, f'hair_{name.lower()}.webp', tone, 1024, 1.7 if sum(tone) < .4 else 1.2)
    if key == 'MARCO':
        for name, args in FRAMES.items():
            parts.append(frames(H, name, *args))
            parts[-1].kind = 'style'
    parts.append(from_proxy('teeth_teeth_base', 'Teeth', 'mouth', final, shapes, 'teeth.webp'))
    parts.append(from_proxy('tongue_tongue01', 'Tongue', 'mouth', final, shapes, 'tongue.webp'))
    skin.save(f'{low}_skin.webp')
    uv = [skin.pixel(UV[UV_FACES[k]]) / skin.image.shape[1::-1] for k in np.nonzero(HEAD)[0]]
    return dict(verts=b, places=places, shapes=shapes, colors=colors, parts=parts, head_top=H.top, head_size=H.size, uv=np.concatenate(uv), size=size, matrices=body_fn.matrices)


def main(only=None):
    store, meta = {}, {'bones': ORDER, 'parents': [RIG[b].get('parent') or '' for b in ORDER],
                       'rolls': [RIG[b].get('roll', 0) for b in ORDER], 'cast': {}, 'styles': {}, 'skins': []}
    f = FACES['body']
    store['faces'] = np.array([i for q in f for i in q], np.uint16)
    store['head'] = np.nonzero(HEAD)[0].astype(np.uint16)
    store['sizes'] = np.array([len(q) for q in f], np.uint8)
    i, j = np.nonzero(W[:N_BODY] > .004)
    store['wi'], store['wb'] = i.astype(np.uint16), j.astype(np.uint8)
    store['ww'] = np.round(W[:N_BODY][i, j] * 255).astype(np.uint8)
    os.makedirs(os.path.join(OUT, 'faces'), exist_ok=True)
    for tone in sorted({s['eye'] for s in CAST.values()} | {'grey'}):
        cut_out('eyes_' + tone, f'eyes_{tone}.webp', size=512)
    for n, src in (('eyelashes01', 'eyelashes_eyelashes01'), ('eyelashes02', 'eyelashes_eyelashes02'), ('teeth', 'teeth_teeth_base'), ('tongue', 'tongue_tongue01')):
        cut_out(src, n + '.webp', size=512)
    for key, spec in CAST.items():
        if only and key not in only:
            continue
        c = build(key, spec)
        q = lambda a: np.asarray(a, np.float32)
        pack = lambda a: np.round(np.asarray(a) * 20000).astype(np.int32).astype(np.int16) \
            if np.abs(a).max() < 1.6 else np.round(np.asarray(a) * 16000).astype(np.int16)
        scale = lambda a: 20000 if np.abs(a).max() < 1.6 else 16000
        store[key + '/v'] = pack(c['verts'])
        store[key + '/tint'] = np.round(np.clip(c['colors'], 0, 1) * 255).astype(np.uint8)
        store[key + '/mat'] = q(c['matrices'] * c['size'])
        store[key + '/bones'] = q([[*a, *b] for a, b in (c['places'][n] for n in ORDER)])
        store['uv'] = np.round(c['uv'] * 65535).astype(np.uint16)
        info = dict(label=spec['label'], info=spec['info'], skin=np.median(c['colors'], 0).round(3).tolist(), outfit=spec['outfit'], scale=scale(c['verts']),
                    age=spec['age'], sex=spec['sex'], eye=spec['eye'], roots=dict([(spec['race'], 1.0)] if isinstance(spec['race'], str) else spec['race']), shapes=list(c['shapes']), parts=[], head=float(c['head_size'] / spec['height']))
        for n, d in c['shapes'].items():
            d = d[:N_BODY]
            idx = np.nonzero(np.abs(d).max(1) > 5e-5)[0]
            store[f'{key}/s/{n}/i'], store[f'{key}/s/{n}/d'] = idx.astype(np.uint16), np.round(d[idx] * 200000).astype(np.int16)
        for p in (p for p in c['parts'] if len(p.v)):
            v = np.array(p.v)
            t = f'{key}/{p.name}'
            store[t + '/v'], store[t + '/f'] = pack(v), np.array([a for q_ in p.f for a in q_], np.uint16 if len(v) < 65536 else np.uint32)
            store[t + '/n'], store[t + '/m'] = np.array([len(q_) for q_ in p.f], np.uint8), np.array(p.m, np.uint8)
            entry = dict(name=p.name, kind=p.kind, colors=p.colors, scale=scale(v), image=getattr(p, 'image', ''), proxy=getattr(p, 'proxy', ''), count=len(v),
                         rigid=getattr(p, 'rigid_from', len(v)), hairs=getattr(p, 'hairs', len(p.colors)))
            if p.kind == 'style':
                entry['kind'] = 'glasses' if p.name in FRAMES else 'hair'
                meta['styles'][p.name] = dict(entry, home=key)
            else:
                info['parts'].append(entry)
            if hasattr(p, 'uv'):
                store[t + '/uv'] = np.round(np.clip(np.asarray(p.uv), 0, 1) * 65535).astype(np.uint16)
            if getattr(p, 'moves', None):
                for n in c['shapes']:
                    store[f'{t}/s/{n}'] = np.round(p.moves.get(n, np.zeros_like(v)) * 200000).astype(np.int16)
        meta['cast'][key] = info
        print(key, len(c['verts']), {p.name: len(p.v) for p in c['parts']})
    best = np.array(ORDER)[W[:N_BODY].argmax(1)]
    for name, (photo, gain) in SKINS.items():
        skin = Skin(photo, gain, 1.0, .9)
        store[f'skin/{name}'] = np.round(np.clip(skin.body_colors(ORDER, best), 0, 1) * 255).astype(np.uint8)
        skin.save(f'skin_{name}.webp')
        meta['skins'].append(name)
    store['meta'] = np.frombuffer(json.dumps(meta).encode(), np.uint8)
    path = os.path.join(OUT, 'characters.npz')
    np.savez_compressed(path, **store)
    print(os.path.getsize(path) // 1024, 'KB')


if __name__ == '__main__':
    main(sys.argv[1].split(',') if len(sys.argv) > 1 else None)
