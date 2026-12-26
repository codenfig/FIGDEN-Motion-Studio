"""Builds figden_motion_studio_pro/characters.npz: an original cast of cartoon characters.

Shapes start from the MakeHuman/MPFB base mesh and targets, which are CC0. Proportions,
faces, hair and accessories are sculpted here in code. Run with the bpy module:
    MPFB_DATA=/path/to/mpfb2/src/mpfb/data python tools/make_characters.py
"""
import gzip
import json
import os
import sys
from math import cos, pi, radians, sin
import numpy as np
import bpy  # noqa: F401  (provides mathutils)
from mathutils import Vector
from mathutils.bvhtree import BVHTree
from mathutils.kdtree import KDTree

DATA = os.environ['MPFB_DATA']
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
_ear = np.abs(both('ears/{}-ear-scale-incr')).max(1)[:N_BODY]
print('ear reach', np.round(np.percentile(_ear[_ear > 1e-5], [10, 30, 50, 70, 90]), 5))
EAR_CORE = _ear > np.percentile(_ear[_ear > 1e-5], 45)     # the ear itself, without the cheek around it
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
    return apply, places


def grow_eyes(vs, k, tall=1.42):
    """Big round eyes. The front of the eye keeps its place, so they do not bulge."""
    centres = {s: vs[EYES[s]].mean(0) for s in 'lr'}
    r0 = np.mean([np.percentile(np.linalg.norm(vs[EYES[s]] - centres[s], axis=1), 85) for s in 'lr'])
    move = {s: np.array([(1 if s == 'l' else -1) * r0 * (k - 1) * .42, r0 * (k - 1) * .80, -r0 * (k - 1) * .05])
            for s in 'lr'}

    def apply(points):
        out = points.copy()
        for s in 'lr':
            c = centres[s]
            q = points - c
            d = np.linalg.norm(q, axis=1)
            f = 1 - smooth((d - r0 * 1.15) / (r0 * 2.3))
            # Lids: open wider, but stay wrapped around the ball.
            lid = 1 - smooth((d - r0 * 1.05) / (r0 * .9))
            turned = q * (1, 1, 1 + (tall - 1) * 1)
            turned *= (d / np.maximum(np.linalg.norm(turned, axis=1), 1e-9))[:, None]
            q2 = q + (turned - q) * lid[:, None]
            out += f[:, None] * (q2 * k + move[s] - q)
        return out
    return apply, r0 * k, {s: centres[s] + move[s] for s in 'lr'}


EDGES = np.array(sorted({tuple(sorted((q[i], q[i - 1]))) for q in FACES['body'] for i in range(len(q))}))
COUNT = np.maximum(np.bincount(EDGES.ravel(), minlength=len(VS)), 1)[:, None]


def soften(vs, middles, r, rounds=45):
    """Relax the skin between lids and cheeks, so big eyes sit in a smooth cartoon face."""
    w = np.zeros(len(vs))
    for s, c in middles.items():
        d = np.linalg.norm((vs - c) * (1, .8, 1), axis=1) / r
        w = np.maximum(w, smooth((d - 1.12) / .30) * (1 - smooth((d - 2.5) / 1.1)))
    lips = np.zeros(len(vs))
    lips[:N_BODY] = LIPS > .0004
    nose = np.abs(target('nose/nose-point-width-decr') + target('nose/nose-nostrils-width-decr')).max(1) > .0004
    w *= (1 - lips) * np.where(nose, .30, 1) * (np.arange(len(vs)) < N_BODY)
    w[:N_BODY] *= 1 - EAR

    def apply(points):
        out = points.copy()
        for _ in range(rounds):
            total = np.zeros_like(out)
            np.add.at(total, EDGES[:, 0], out[EDGES[:, 1]])
            np.add.at(total, EDGES[:, 1], out[EDGES[:, 0]])
            out += (w * .8)[:, None] * (total / COUNT - out)
        return out
    return apply


def flatten_chest(vs, sigma):
    """Simple, smooth cartoon torso: average the front surface over an area in space, not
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


# -- The cartoon head ----------------------------------------------------------------------------
# A designed shape instead of realistic bones: rounded solids melted together, in units of head
# height (0 = chin, 1 = crown; x = width, y = depth with the face at negative y).
# Each solid: centre (y, z), radii (x, y, z).
FACE_SHAPES = {
    'WOMAN': dict(solids=[((.05, .62), (.415, .455, .385)), ((-.09, .37), (.355, .335, .27)), ((-.23, .16), (.15, .16, .145))],
                  melt=.13, eye=.122, gap=.174, nose=.036, bridge=.25, wide=1.02, open=(.60, .52)),
    'MAN': dict(solids=[((.05, .62), (.395, .445, .385)), ((-.08, .36), (.345, .335, .27)), ((-.17, .17), (.225, .215, .165))],
                melt=.12, eye=.106, gap=.166, nose=.052, bridge=.55, wide=1.0, open=(.52, .46), neck=1.22),
    'CHILD': dict(solids=[((.05, .61), (.450, .470, .395)), ((-.10, .33), (.405, .350, .255)), ((-.20, .14), (.165, .17, .14))],
                  melt=.14, eye=.138, gap=.194, nose=.034, bridge=.10, wide=.95, open=(.64, .58)),
}


def blend_min(a, b, k):
    h = np.clip(.5 + .5 * (b - a) / k, 0, 1)
    return b + (a - b) * h - k * h * (1 - h)


def solid(p, centre, radii):
    q = (p - centre) / radii
    n = np.linalg.norm(q, axis=1)
    g = np.linalg.norm(q / radii, axis=1)
    return n * (n - 1) / np.maximum(g, 1e-9)


class CartoonHead:
    def __init__(self, shape, nose_z):
        self.k, self.nose_z = shape, nose_z
        front = self.radius(np.array([[0, -1.0, 0]]), np.array([0, 0, nose_z]), False)[0]
        self.nose_y = -front
        self.balls = []         # eyeballs, once they are placed: skin bulges softly over them

    def distance(self, p, nose=True):
        d = None
        for (y, z), radii in self.k['solids']:
            e = solid(p, np.array([0, y, z]), np.array(radii))
            d = e if d is None else blend_min(d, e, self.k['melt'])
        if nose:
            n = self.k['nose']
            tip = solid(p, np.array([0, self.nose_y + n * .05, self.nose_z]), np.array([n * 1.12, n * 1.25, n]))
            up = solid(p, np.array([0, self.nose_y + n * 1.0, self.nose_z + .085]), np.array([n * .72, n * 1.0 * (.6 + self.k['bridge']), .095]))
            d = blend_min(d, blend_min(tip, up, .035), .030)
            for centre, r in self.balls:
                d = blend_min(d, np.linalg.norm(p - centre, axis=1) - r, .055)
        return d

    def radius(self, dirs, c, nose=True):
        # Walk in from outside to the outermost surface.
        t = np.full(len(dirs), 1.3)
        for _ in range(90):
            t = t - np.clip(self.distance(c + dirs * t[:, None], nose), -.05, .1) * .8
        return t


def resculpt(final, eyes, r, shape):
    """Wrap the realistic head skin onto the cartoon head. Lips, nostrils and lids keep their fine
    shape; everything else takes the new form. Returns (vertices, eyes, eye radius, mouth shift)."""
    body = final[:N_BODY]
    hw = W[:N_BODY, ORDER.index('head')]
    face = (hw > .6) & ~EAR_CORE
    chin, top = body[face][:, 2].min(), body[face][:, 2].max()
    # The real chin: follow the front of the face down until it turns back towards the neck.
    front_y = body[LIPS > .0012][:, 1].min()
    profile = body[face & (np.abs(body[:, 0]) < .006) & (body[:, 1] < front_y + (top - chin) * .16)]
    chin = profile[:, 2].min()
    s = top - chin
    skull = body[face & (body[:, 2] > chin + s * .35)]
    mid_y = (skull[:, 1].min() + skull[:, 1].max()) / 2
    origin = np.array([0, mid_y, chin])
    unit = lambda q: (q - origin) / s
    c = np.array([0, .02, .50])
    p = unit(body)
    lips = p[LIPS > .0012].mean(0)
    central = face & (np.abs(p[:, 0]) < .02) & (p[:, 2] < unit(eyes['l'])[2]) & (p[:, 2] > lips[2] + .03)
    nose_z = p[central][p[central][:, 1].argmin()][2]
    head = CartoonHead(shape, nose_z + .012)
    q = p - c
    old = np.linalg.norm(q, axis=1)
    d = q / np.maximum(old, 1e-9)[:, None]
    # How deep each point lies under the outermost skin (nostrils, inside of the lips).
    tree = BVHTree.FromPolygons([Vector(v) for v in p], [f for f in FACES['body'] if not EAR_CORE[f].any()])
    outer = np.array([(lambda h: h[3] if h[0] else None)(tree.ray_cast(Vector(c + e * 1.6), Vector(-e))) or 0 for e in d])
    outer = np.where(outer > 0, 1.6 - outer, old)
    depth = np.clip(outer - old, 0, .12) * (np.linalg.norm((p - [0, lips[1], (lips[2] + nose_z) / 2]) * (1, .5, 1), axis=1) < .16)
    # Lip relief: the difference between the skin and a smoothed version of it.
    near = np.nonzero(face & (np.linalg.norm((p - lips) * (1, .6, 1.25), axis=1) < .20))[0]
    g = np.exp(-((p[near][:, None, [0, 2]] - p[near][None][:, :, [0, 2]]) ** 2).sum(2) / (2 * .060 ** 2))
    smoothed = (g @ outer[near]) / g.sum(1)
    relief = np.zeros(N_BODY)
    fade = 1 - smooth((np.linalg.norm((p[near] - lips) * (1, .5, 1.5), axis=1) - .11) / .06)
    relief[near] = np.clip(outer[near] - smoothed, -.030, .030) * fade * .50
    target_r = head.radius(d, c) - depth + relief
    # Narrower mouths suit the style.
    squeeze = np.ones(N_BODY)
    m = np.linalg.norm((p - lips) * (1, .5, 1.35), axis=1)
    squeeze -= (1 - shape['wide']) * (1 - smooth((m - .08) / .12)) * face
    new = c + d * target_r[:, None]
    new[:, 0] *= squeeze
    # Slimmer lips.
    close_by = (1 - smooth((m - .06) / .10)) * face
    centre_z = (c + d * target_r[:, None])[LIPS > .0012][:, 2].mean()
    new[:, 2] = centre_z + (new[:, 2] - centre_z) * (1 - close_by * shape.get('slim', .22))
    # Everything below the jaw line (chin at the front, ear at the back) is neck and stays put.
    jaw = np.interp(p[:, 1], [-.34, -.20, .06, .30], [.0, .03, .20, .24])
    w = smooth((hw - .30) / .35) * smooth((p[:, 2] - jaw + .055) / .085) * ~EAR_CORE
    move = (new - p) * w[:, None]
    # Eyes: set into the new surface, lids carried along on the eyeballs.
    r_new, places = shape['eye'], {}
    lid_w = np.zeros(N_BODY)
    lid_move = np.zeros_like(move)
    for k, side in ((1, 'l'), (-1, 'r')):
        e_old = unit(eyes[side])
        flat = np.array([k * shape['gap'], 0, e_old[2] - .012])
        ray = np.array([[0, -1.0, 0]])
        y = -head.radius(ray, np.array([flat[0], 0, flat[2]]), False)[0]
        e_new = np.array([flat[0], y + r_new * .88, flat[2]])
        places[side] = origin + e_new * s
        v = p - e_old
        dist = np.linalg.norm(v, axis=1)
        ratio = dist / (r / s)
        turned = v * (r_new / (r / s))
        far = np.linalg.norm(turned, axis=1)
        # Eyes look slightly outwards on the rounder face, so turn the lids a little too.
        a = k * .16
        turned = turned @ np.array([[cos(a), sin(a) * 1, 0], [-sin(a), cos(a), 0], [0, 0, 1]])
        keep = np.maximum(far, r_new * 1.045)
        turned = np.where((ratio > .97)[:, None], turned * (keep / np.maximum(far, 1e-9))[:, None], turned)
        k_lid = (1 - smooth((ratio - 1.10) / .62)) * face
        lid_move += (e_new + turned - p) * k_lid[:, None]
        lid_w = np.maximum(lid_w, k_lid)
    move = move * (1 - lid_w[:, None]) + lid_move
    # Ears ride on the side of the head.
    for k in (1, -1):
        ear = EAR_CORE & (p[:, 0] * k > 0)
        root = p[ear][np.abs(p[ear][:, 0]).argmin()]
        skin = np.nonzero(face & (p[:, 0] * k > 0))[0]
        base = skin[np.argsort(np.linalg.norm(p[skin] - root, axis=1))[:60]]
        move[ear] = np.median(move[base], axis=0) + (p[ear].mean(0) - p[ear]) * .08
    # Settle the joins, leaving the finely shaped parts alone.
    soft = (1 - lid_w) * smooth((m - .13) / .08) * smooth((np.linalg.norm((p - [0, p[central][:, 1].min(), nose_z]), axis=1) - .10) / .05)
    soft = np.where(hw > .05, soft, 0) * np.where(EAR_CORE, .5, 1)
    edges = EDGES[(EDGES < N_BODY).all(1)]
    count = np.maximum(np.bincount(edges.ravel(), minlength=N_BODY), 1)[:, None]
    for _ in range(14):
        total = np.zeros_like(move)
        np.add.at(total, edges[:, 0], move[edges[:, 1]])
        np.add.at(total, edges[:, 1], move[edges[:, 0]])
        move += (soft * .6)[:, None] * (total / count - move)
    out = p + move
    # Shape the eye openings first, so that the polish can blend the lids into the face.
    draft = final.copy()
    draft[:N_BODY] = origin + out * s
    out = unit(eyelids(Head(draft, places, r_new * s), r_new * s).shape(draft[:N_BODY], *shape['open']))
    # Polish: relax every plain area of skin so that no dents or old bone structure remain.
    ring = np.full(N_BODY, 9.0)
    for side in 'lr':
        ring = np.minimum(ring, np.linalg.norm(out - unit(places[side]), axis=1) / r_new)
    tip = np.linalg.norm(p - [0, p[central][:, 1].min(), nose_z], axis=1)
    # Only the lid edges hug the eyeball. Lid skin further out belongs to the face surface.
    exposed = (outer - old) < .012
    for side in 'lr':       # the inside of the sockets is not skin
        exposed &= np.linalg.norm(p - unit(eyes[side]), axis=1) > r / s * .97
    lid_skin = smooth((ring - 1.10) / .16)
    for side in 'lr':
        v = out - unit(places[side])
        far = np.linalg.norm(v, axis=1)
        up = np.arcsin(np.clip(v[:, 2] / np.maximum(far, 1e-9), -1, 1))
        across = np.arctan2(v[:, 0], -v[:, 1])
        rim = np.hypot(across / .86, np.where(up > 0, up / shape['open'][0], up / shape['open'][1]))
        close_to = exposed & (far < r_new * 1.45)
        lid_skin[close_to] = np.maximum(lid_skin, smooth((rim - 1.10) / .40))[close_to]
    calm = lid_skin * smooth((m - .105) / .05) * smooth((tip - .085) / .04)
    calm *= face * smooth((p[:, 2] - jaw + .03) / .09)
    ear_near = np.array([False] * N_BODY)
    ear_near[edges[EAR_CORE[edges].any(1)].ravel()] = True
    calm[ear_near] *= .3
    head.balls = [(unit(places[k]), r_new * 1.03) for k in 'lr']
    skin = np.nonzero(calm > .01)[0]
    for turn in range(30):
        total = np.zeros_like(out)
        np.add.at(total, edges[:, 0], out[edges[:, 1]])
        np.add.at(total, edges[:, 1], out[edges[:, 0]])
        out += (calm * .7)[:, None] * (total / count - out)
        v = out[skin] - c           # ... and back onto the designed surface
        v /= np.linalg.norm(v, axis=1, keepdims=True)
        goal = c + v * head.radius(v, c)[:, None]
        out[skin] += (goal - out[skin]) * calm[skin][:, None]
    # A slim neck set back under the chin gives the face a clear jaw line.
    trunk = (hw + W[:N_BODY, ORDER.index('neck_01')] > .35) & ~EAR_CORE
    axis_y = np.median(p[trunk & (p[:, 2] < -.08) & (p[:, 2] > -.22)][:, 1])
    flat = out[:, :2] - [0, axis_y]
    wide = np.linalg.norm(flat, axis=1)
    slim = np.median(wide[trunk & (p[:, 2] < -.08) & (p[:, 2] > -.22)]) * shape.get('neck', 1.05)
    k = trunk * smooth((jaw - .01 - p[:, 2]) / .13) * smooth((p[:, 2] + .40) / .22)
    goal = np.minimum(wide, slim + np.maximum(wide - slim, 0) * .12)
    out[:, :2] += flat * ((goal / np.maximum(wide, 1e-9) - 1) * k)[:, None]
    fold = trunk * smooth((jaw - .005 - p[:, 2]) / .05) * smooth((p[:, 2] + .46) / .12)
    for _ in range(10):
        total = np.zeros_like(out)
        np.add.at(total, edges[:, 0], out[edges[:, 1]])
        np.add.at(total, edges[:, 1], out[edges[:, 0]])
        out += (fold * .6)[:, None] * (total / count - out)
    # Nothing may cut into an eyeball.
    for side in 'lr':
        e = unit(places[side])
        v = out - e
        dist = np.linalg.norm(v, axis=1)
        inside = face & (dist < r_new * 1.045) & (v[:, 1] < r_new * .25) & (lid_w < .9)
        out[inside] = e + v[inside] * (r_new * 1.045 / np.maximum(dist[inside], 1e-9))[:, None]
    sides = lambda q: [round(float(np.ptp(q[face & (np.abs(q[:, 2] - z) < .03)][:, 0])), 2) for z in (.15, .3, .45, .6, .75)]
    print('   widths', sides(p), '->', sides(out), 'wanted', [round(2 * float(head.radius(np.array([[1.0, 0, 0]]), np.array([0, 0, z]))[0]), 2) for z in (.15, .3, .45, .6, .75)])
    result = final.copy()
    result[:N_BODY] = origin + out * s
    lip = LIPS > .0012
    return result, places, r_new * s, (move[lip].mean(0)) * s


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


LINE = np.array([(0, 50), (35, 54), (62, 78), (76, 97), (90, 95), (102, 98), (122, 118), (150, 122), (180, 124)], float)


def scalp(H, color, part, vol=.10, ridge=.05, waves=15, length=0, line=0, quiff=0, sweep=0, curl=.0,
          cover=58, rows=34, cols=168, crown=.0):
    """Hair as one sculpted shell with grooves. length: how far it hangs, in head heights."""
    s = H.size
    grid = []
    for j in range(cols):
        th = 2 * pi * j / cols                        # 0 = face, turning to the character's left
        a = abs(((np.degrees(th) + 180) % 360) - 180)
        end = np.interp(a, LINE[:, 0], LINE[:, 1]) + line * (1 - smooth((a - 60) / 40))
        hang = length * s * smooth((a - cover) / 22)
        column = []
        top_len = 1 - .5 * min(length, 1)
        for i in range(rows):
            t = i / (rows - 1)
            cut = top_len if hang > 0 else 1
            q = min(t / cut, 1)
            ph = radians((min(end, 92) if hang > 0 else end) * q)
            d = np.array([sin(ph) * sin(th), -sin(ph) * cos(th), cos(ph)])
            r = float(H.radius(d))
            side = th + sweep * q
            groove = abs(sin(waves * side / 2 + 1.2 * sin(3 * th)))
            taper = 1 if hang > 0 else smooth((1 - q) / .16)
            thick = s * (vol * (1 + crown * cos(ph)) + ridge * groove * smooth(q * 3))
            thick *= taper
            if quiff:
                thick += s * quiff * np.exp(-((a - 8) / 42) ** 2) * np.exp(-((q - .74) / .24) ** 2) * (1 + .25 * groove)
            p = H.c + d * (r + thick + (0 if taper == 1 else -s * .012 * (1 - taper)))
            if t > cut:
                u = (t - cut) / (1 - cut)
                out = np.array([sin(th), -cos(th), 0])
                p = p + np.array([0, 0, -hang * u]) + out * s * (.05 * sin(pi * u * .8) - curl * u ** 3)
            column.append(p)
        grid.append(column)
    grid = np.array(grid)
    verts = grid.reshape(-1, 3)
    faces = [(j * rows + i, j * rows + i + 1, ((j + 1) % cols) * rows + i + 1, ((j + 1) % cols) * rows + i)
             for j in range(cols) for i in range(rows - 1)]
    part.add(verts, faces, color)


def lock(H, part, color, az, ph, length, width, lift=.03, droop=.6, twist=0, sides=7, back=0):
    """One chunky lock. az: 0 = face, 90 = left. ph: angle from the crown."""
    s, th, p = H.size, radians(az), radians(ph)
    d = np.array([sin(p) * sin(th), -sin(p) * cos(th), cos(p)])
    base = H.c + d * (float(H.radius(d)) + s * .02)
    down = np.array([sin(th) * cos(p), -cos(th) * cos(p), -sin(p)])
    side = np.cross(d, down)
    path = [base + d * s * (lift * sin(pi * min(u * 1.1, 1)) + back * u) + down * s * length * u
            + side * s * twist * u * u + np.array([0, 0, -s * droop * length * u * u * .5])
            for u in np.linspace(0, 1, 9)]
    radii = [s * width * max(sin(pi * (.18 + .80 * u)) ** .8, .03) for u in np.linspace(0, 1, 9)]
    part.add(*tube(path, radii, sides), color)


def curls(H, part, color, size=.085, puff=.09, rng=None, low=0, count=230):
    n = np.arange(count) + .5
    ph, th = np.arccos(1 - 1.62 * n / count), pi * (1 + 5 ** .5) * n
    for p, t in zip(ph, th):
        a = abs(((np.degrees(t) + 180) % 360) - 180)
        if np.degrees(p) > np.interp(a, LINE[:, 0], LINE[:, 1]) + low * smooth((a - 60) / 30) + 2:
            continue
        d = np.array([sin(p) * sin(t), -sin(p) * cos(t), cos(p)])
        r = H.size * size * rng.uniform(.85, 1.25)
        part.add(*ball(H.c + d * (float(H.radius(d)) + H.size * puff * rng.uniform(.75, 1.1)), r, 6, 9), color)


def bun(H, part, color, az, ph, r, out=.10):
    th, p = radians(az), radians(ph)
    d = np.array([sin(p) * sin(th), -sin(p) * cos(th), cos(p)])
    c = H.c + d * (float(H.radius(d)) + H.size * out)
    verts, faces = ball(c, H.size * r, 14, 28)
    verts = [c + (v - c) * (1 + .07 * abs(sin(6 * np.arctan2(v[2] - c[2], v[0] - c[0]))))for v in map(np.array, verts)]
    part.add(verts, faces, color)


def tail(H, part, color, az, ph, length, width, band, side=0):
    s, th, p = H.size, radians(az), radians(ph)
    d = np.array([sin(p) * sin(th), -sin(p) * cos(th), cos(p)])
    start = H.c + d * (float(H.radius(d)) + s * .06)
    out = np.array([d[0], d[1], 0]) / max(np.hypot(d[0], d[1]), 1e-6)
    path = [start + out * s * .30 * sin(pi * min(u * .75, .75)) + np.array([0, 0, s * (.10 * sin(pi * u) - length * u ** 1.4)])
            for u in np.linspace(0, 1, 16)]
    r = [s * width * (.42 + .9 * sin(pi * u ** .75)) * (1 if u < .96 else .3) for u in np.linspace(0, 1, 16)]
    verts, faces = tube(path, r, 20)
    verts = np.array(verts)
    for i in range(16):
        c = np.array(path[i])
        for j in range(20):
            verts[i * 20 + j] = c + (verts[i * 20 + j] - c) * (1 + .13 * abs(sin(j * pi / 20 * 5)))
    part.add(verts, faces, color)
    part.add(*ball(start + out * s * .02, s * width * .62, 8, 12), band)


def brows(H, part, color, thick=.022, tilt=-.10, arch=.26):
    for k, e in ((1, H.eyes['l']), (-1, H.eyes['r'])):
        path = []
        for u in np.linspace(-1, 1, 11):
            x = e[0] + k * (u * .92 + .06) * H.r
            z = e[2] + H.r * (1.42 + arch * (1 - u * u) + tilt * u)
            path.append(H.front(x, z) + [0, -H.size * .006, 0])
        part.add(*tube(path, [H.size * thick * (1.0 - .62 * ((u + .55) / 1.55) ** 2 if u > -.55 else
                                                .55 + .45 * (u + 1) / .45) for u in np.linspace(-1, 1, 11)],
                       8, .55), color)


def lashes(H, part, color=(.02, .012, .01), thick=.010, wing=.10):
    """A line along the real edge of the upper lid."""
    for k, s in ((1, 'l'), (-1, 'r')):
        sides, high = H.lid[s]
        c, keep = H.eyes[s], np.nonzero(~np.isnan(high))[0]
        if len(keep) < 5:
            continue
        a = np.linspace(sides[keep[1]], sides[keep[-2]], 17)
        u = np.interp(a, sides[keep], np.convolve(np.pad(high[keep], 2, mode='edge'), np.ones(5) / 5, 'valid'))
        path = [c + H.r * 1.075 * np.array([sin(x) * cos(y), -cos(x) * cos(y), sin(y)]) for x, y in zip(a, u)]
        if k < 0:
            path = path[::-1]
        path.append(path[-1] + (path[-1] - path[-3]) * wing * 4 + np.array([0, 0, H.r * wing]))
        part.add(*tube(path, [H.size * thick * (.25 + .85 * smooth(i / 12)) * (1 if i < 17 else .15) for i in range(18)], 7), color)


def eyeballs(H, iris):
    part = Part('Eyes', 'eyes')
    H.r *= .965
    dark = tuple(c * .35 for c in iris)
    for e in H.eyes.values():
        sides = 32
        zones = [0, .12, .24, .345, .35, .46, .57, .66, .665, .73, .78] + list(np.linspace(.88, pi, 12))
        rings = len(zones) - 1
        verts, faces = [], []
        for i in range(rings + 1):
            p = zones[i]
            for j in range(sides):
                a = 2 * pi * j / sides
                verts.append(e + H.r * np.array([sin(p) * cos(a), -cos(p), sin(p) * sin(a)]))
        for zone, lo, hi in (((.01, .008, .008), 0, 3), (iris, 3, 7), (dark, 7, 9), ((.85, .85, .84), 9, rings)):
            faces = [(i * sides + (j + 1) % sides, (i + 1) * sides + (j + 1) % sides, (i + 1) * sides + j, i * sides + j)
                     for i in range(lo, hi) for j in range(sides)]
            used = sorted({q for f in faces for q in f})
            new = {o: n for n, o in enumerate(used)}
            part.add([verts[q] for q in used], [tuple(new[q] for q in f) for f in faces], zone)
        part.add(*ball(e + H.r * np.array([.20, -.955, .235]), H.r * .13, 6, 10, (1, .35, 1)), (1.0, 1.0, 1.0))
    return part


def glasses(H, part, color, round_=True):
    part.rigid = len(part.v)        # frames never bend with the face
    r = min(H.r * 1.38, abs(H.eyes['l'][0]) * .90)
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
        part.add(*tube(ring, [H.size * .010] * 33, 8), color)
        rims[k] = ring
        side = max(rims[k], key=lambda q: q[0] * k)
        ear = np.abs(H.vs[EAR][:, 0]).max() * .93
        part.add(*tube([side, (k * ear, (side[1] + H.c[1]) / 2, side[2] + H.size * .01),
                        (k * ear, H.c[1] + H.size * .10, side[2] - H.size * .01)], [H.size * .009] * 3, 8), color)
    a, b = min(rims[1], key=lambda q: q[0]), max(rims[-1], key=lambda q: q[0])
    part.add(*tube([a, ((a[0] + b[0]) / 2, y - H.r * .12, a[2] + H.r * .10), b], [H.size * .009] * 3, 8), color)


def mouth_of(H):
    lips = H.vs[LIPS > .0012]
    return lips.mean(0), np.ptp(lips[:, 0]) / 2


def moustache(H, part, color, big=1.0):
    m, half = mouth_of(H)
    for k in (1, -1):
        path = []
        for u in np.linspace(0, 1, 9):
            x, z = k * half * (.04 + 1.12 * u), m[2] + H.size * (.056 - .010 * u - .020 * u * u)
            path.append(H.front(x, z) + [0, -H.size * .012, 0])
        part.add(*tube(path, [H.size * .026 * big * max(sin(pi * (.30 + .66 * u)), .08) for u in np.linspace(0, 1, 9)], 9, .8), color)


def beard(H, part, color, full=1.0):
    """Lower face surface, lifted off the skin and faded out towards its edge."""
    m, half = mouth_of(H)
    v, s = H.vs, H.size
    low = m[2] - s * .30
    normal = np.zeros_like(v)
    for f in FACES['body']:
        n = np.cross(v[f[1]] - v[f[0]], v[f[2]] - v[f[0]])
        normal[f] += n
    normal /= np.maximum(np.linalg.norm(normal, axis=1, keepdims=True), 1e-12)
    x, y, z = v.T
    back = H.c[1] + s * .02
    top = m[2] - s * .035 + s * .25 * smooth((np.abs(x) - half * 1.0) / (s * .20))
    inside = np.minimum.reduce([(top - z) / (s * .08), (z - low) / (s * .08), (back - s * .06 - y) / (s * .12),
                                (np.hypot(x / half * .92, (z - m[2]) / (s * .056)) - 1) / .5])
    k = smooth(inside + .15) * H.mask * ~EAR
    chin = np.exp(-((x / (s * .16)) ** 2)) * smooth((m[2] - z) / (s * .12))
    grain = .5 + .5 * np.sin(x / s * 85 + 3 * np.sin(z / s * 30))
    edge = .30
    depth = smooth((k - edge) / (1 - edge)) ** .6
    thick = s * full * (.022 + .05 * chin + .004 * grain) * depth
    out = v + normal * (thick + s * .0025)[:, None]
    # Cut the patch exactly along k = edge, for a clean outline.
    index, verts, faces = {}, [], []

    def corner(i, j):
        name = (min(i, j), max(i, j))
        if name not in index:
            if i == j:
                p = out[i]
            else:
                u = (edge - k[i]) / (k[j] - k[i])
                p = v[i] + (v[j] - v[i]) * u + normal[i] * s * .0005
            index[name] = len(verts)
            verts.append(p)
        return index[name]

    for f in FACES['body']:
        ring = []
        for i, j in zip(f, f[1:] + f[:1]):
            if k[i] >= edge:
                ring.append(corner(i, i))
            if (k[i] >= edge) != (k[j] >= edge):
                ring.append(corner(i, j))
        if len(ring) > 2:
            faces.append(tuple(ring))
    part.add(verts, faces, color)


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
    top_z, low_z = H.eyes['l'][2] + s * .26, chin + s * .015
    cz, hz = (top_z + low_z) / 2, (top_z - low_z) / 2
    hx = abs(H.eyes['l'][0]) + H.r * 1.12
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
    part.add(*tube(path, [s * .030] * 49, 8), color)


def eyelids(H, r):
    """Returns a function that closes the upper lids over the eyeballs."""
    sides, ups = np.linspace(-1.5, 1.5, 61), np.linspace(-1.2, 1.2, 97)
    opening = {}
    for s, c in H.eyes.items():
        low, high = [], []
        for a in sides:         # look out of the eye: where is there no skin in the way?
            free = [u for u in ups if H.tree.ray_cast(
                Vector(c), Vector((sin(a) * cos(u), -cos(a) * cos(u), sin(u))), r * 1.6)[0] is None]
            free = [u for u in free if abs(u) < 1.15]
            low.append(min(free) if len(free) > 1 else np.nan)
            high.append(max(free) if len(free) > 1 else np.nan)
        low, high = np.array(low), np.array(high)
        ok = ~np.isnan(low)
        run = np.nonzero(ok)[0]
        middle = np.interp(sides, sides[run], (low + high)[run] / 2)
        size = np.where(ok, high - low, 0)
        size = np.convolve(np.pad(size, 2, mode='edge'), np.ones(5) / 5, 'valid')
        opening[s] = middle, size
        H.lid = dict(getattr(H, 'lid', {}), **{s: (sides, high)})

    def shape(points, up_to, down_to):
        """Move both lid edges to a designed almond opening (radians above and below centre)."""
        out = np.array(points, float)
        for s, c in H.eyes.items():
            q = out - c
            d = np.linalg.norm(q, axis=1)
            up = np.arcsin(np.clip(q[:, 2] / np.maximum(d, 1e-9), -1, 1))
            side = np.arctan2(q[:, 0], -q[:, 1])
            middle, size = (np.interp(side, sides, k, left=0, right=0) for k in opening[s])
            run = sides[opening[s][1] > .02]
            centre, half = (run[0] + run[-1]) / 2, (run[-1] - run[0]) / 2
            arc = np.clip(1 - ((side - centre) / half) ** 2, 0, 1) ** .62
            near = (q[:, 1] < 0) * (1 - smooth((d - r * 1.12) / (r * .45)))
            top, low = middle + size / 2, middle - size / 2
            wt = np.clip((1.42 - up) / np.maximum(1.42 - top, .05), 0, 1) * (up > middle) * near
            wl = np.clip((up + 1.42) / np.maximum(low + 1.42, .05), 0, 1) * (up <= middle) * near
            goal_t, goal_l = up_to * arc, -down_to * arc
            inside = smooth(size / .22)     # fades out towards the corners of the eye
            new = up + ((goal_t - top) * wt + (goal_l - low) * wl) * inside
            far = np.where((near > .02) & (d < r * 1.3), np.maximum(d, r * 1.045), d)
            flat = np.cos(new) * far
            moved = np.column_stack([np.sin(side) * flat, -np.cos(side) * flat, np.sin(new) * far])
            out = np.where(((near > 0) & (inside > 0))[:, None], c + moved, out)
        return out

    def close(points):
        out = np.array(points, float)
        for s, c in H.eyes.items():
            q = out - c
            d = np.linalg.norm(q, axis=1)
            up = np.arcsin(np.clip(q[:, 2] / np.maximum(d, 1e-9), -1, 1))
            side = np.arctan2(q[:, 0], -q[:, 1])
            middle, size = (np.interp(side, sides, k, left=0, right=0) for k in opening[s])
            edge, meet = middle + size / 2, middle - size * .42
            roof = 1.40
            w = np.clip((roof - up) / np.maximum(roof - edge, .05), 0, 1)
            w *= (up > middle) * (q[:, 1] < 0) * (1 - smooth((d - r * 1.22) / (r * .25)))
            new = up - (edge - meet) * w
            far = np.where(w > .02, np.maximum(d, r * 1.05), d)
            flat = np.cos(new) * far
            moved = np.column_stack([np.sin(side) * flat, -np.cos(side) * flat, np.sin(new) * far])
            out = np.where(((w > 0) & (size > 0))[:, None], c + moved, out)
        return out
    close.shape = shape
    return close


JAW = target('expression/units/caucasian/mouth-open')
LOWER = np.clip(JAW[:, 2] / JAW[:N_BODY, 2].min(), 0, 1)


def open_mouth(H, final, amount=.105, wide=1.0):
    """Displacement of every vertex when the jaw drops, designed for the cartoon head."""
    s = H.size
    m, half = mouth_of(H)
    x, _, z = final.T
    lips = np.zeros(len(final), bool)
    lips[:N_BODY] = LIPS > .0004
    seam = m[2]
    below = np.maximum(seam - z, 0) / s
    # Narrow at the lips, so the corners hold, and wider down the chin and cheeks.
    reach = half * wide * (1.0 + 7.0 * below)
    across = np.clip(1 - (x / reach) ** 2, 0, 1)
    fade = 1 - smooth((below - .13) / .15)
    near = np.hypot(x / (half * 1.25), (z - seam) / (s * .085)) < 1
    lower = np.where(lips | near, LOWER > .38, z < seam - s * .02)
    k = across * fade * lower
    k[N_BODY:] = 0
    edges = EDGES[(EDGES < N_BODY).all(1)]
    # Soften only between points on the same side of the lips.
    same = edges[lower[edges[:, 0]] == lower[edges[:, 1]]]
    count = np.maximum(np.bincount(same.ravel(), minlength=len(final)), 1)
    head = np.zeros(len(final), bool)
    head[:N_BODY] = H.mask
    for _ in range(6):
        total = np.bincount(same[:, 0], k[same[:, 1]], len(final)) + np.bincount(same[:, 1], k[same[:, 0]], len(final))
        k = np.where(head & lower, k * .5 + total / count * .5, k)
    for group, share in (('helper-lower-teeth', .85), ('helper-tongue', .75)):
        k[list(GROUPS[group])] = share
    move = np.zeros_like(final)
    move[:, 2] = -k * amount * s
    move[:, 1] = k * amount * s * .28
    lift = np.clip(1 - (x / (half * .9)) ** 2, 0, 1) * lips * ~lower
    move[:, 2] += lift * amount * s * .10
    return move


# -- The cast -------------------------------------------------------------------------------------
BLACK, BROWN, AUBURN = (.012, .009, .008), (.055, .022, .010), (.17, .032, .010)
SILVER, SANDY, RED = (.48, .47, .46), (.30, .15, .05), (.32, .05, .012)
DEEP, WARM, OLIVE, LIGHT, FAIR = (.105, .040, .018), (.22, .095, .045), (.42, .22, .12), (.62, .36, .23), (.72, .45, .33)
HAZEL, DARK, BLUE, GREEN = (.16, .07, .02), (.055, .022, .010), (.05, .18, .42), (.05, .22, .10)

MAN = dict(neck=(1.0, 1.55), upperarm=(.88, 1), lowerarm=(.90, 1), hand=(1.10, 1.10), thigh=(.86, 1.04), calf=(.90, 1.04), foot=(1.12, 1), ball=(1.12, 1), head=(1.95, .98))
WOMAN = dict(neck=(.86, 1.60), upperarm=(.80, .97), lowerarm=(.84, .97), hand=(1.0, 1.0), thigh=(.90, 1.05), calf=(.86, 1.05), foot=(1.04, 1), ball=(1.04, 1), head=(2.06, .95), spine=(.94, 1))
CHILD = dict(neck=(.84, 1.75), upperarm=(.86, .95), lowerarm=(.94, .95), hand=(1.12, 1.12), thigh=(.92, .95), calf=(.98, .92), foot=(1.22, 1), ball=(1.22, 1), head=(2.12, .93))
OLD = dict(MAN, thigh=(.88, .92), calf=(.92, .92), head=(1.95, .95))
OLDW = dict(WOMAN, thigh=(.96, .90), calf=(.94, .90), head=(2.04, .92), spine=(1.06, 1))
SMALL = ('nose/nose-scale-horiz-decr', .5), ('nose/nose-scale-vert-decr', .7), ('nose/nose-scale-depth-decr', .5)
CAST = {
    'JABARI': dict(label='Jabari', info='Young father with a beard', sex='male', age='young', race='african', eye=1.55, height=1.82,
                   k=MAN, skin=DEEP, iris=DARK, outfit=['SHOES', 'JEANS', 'TSHIRT', 'BOMBER'], face=[('head/head-square', .4)]),
    'ZURI': dict(label='Zuri', info='Young mother with natural curls', sex='female', age='young', race='african', eye=1.70, height=1.68,
                 k=WOMAN, skin=WARM, iris=HAZEL, outfit=['LOAFERS', 'PRINT_DRESS'], face=[('head/head-oval', .4), *SMALL]),
    'AMINA': dict(label='Amina', info='Woman wearing a headscarf', sex='female', age='young', race='african', eye=1.68, height=1.66,
                  k=WOMAN, skin=OLIVE, iris=HAZEL, outfit=['LOAFERS', 'KAFTAN'], face=[('head/head-round', .4), *SMALL]),
    'MARCO': dict(label='Marco', info='Cheerful man with a quiff', sex='male', age='young', race='caucasian', eye=1.55, height=1.86,
                  k=dict(MAN, upperarm=(.80, 1.02), thigh=(.80, 1.08), calf=(.84, 1.08)), skin=LIGHT, iris=BLUE,
                  outfit=['SHOES', 'TROUSERS', 'MARBLE_SWEAT'], face=[('head/head-rectangular', .5)]),
    'LENA': dict(label='Lena', info='Woman with a short bob', sex='female', age='young', race='caucasian', eye=1.72, height=1.70,
                 k=WOMAN, skin=FAIR, iris=GREEN, outfit=['SHOES', 'BOOTCUT', 'HENLEY'], face=[('head/head-invertedtriangular', .4), *SMALL]),
    'KENJI': dict(label='Kenji', info='Student with spiky hair and glasses', sex='male', age='young', race='asian', eye=1.58, height=1.74,
                  k=dict(MAN, upperarm=(.80, 1), thigh=(.80, 1.03)), skin=LIGHT, iris=DARK, outfit=['HIGH_TOPS', 'CARGO_JOGGERS', 'HOODIE'],
                  face=[('head/head-oval', .5)]),
    'NIA': dict(label='Nia', info='Dancer with a high ponytail', sex='female', age='young', race='african', eye=1.70, height=1.67,
                k=WOMAN, skin=DEEP, iris=DARK, outfit=['HIGH_TOPS', 'JOGGERS', 'CROP_TOP'], face=[('head/head-oval', .5), *SMALL]),
    'BABU': dict(label='Babu', info='Grandfather with a silver moustache', sex='male', age='old', race='african', eye=1.45, height=1.70,
                 k=OLD, skin=WARM, iris=DARK, outfit=['SANDALS', 'KANZU', 'KUFI'], face=[('head/head-square', .3)]),
    'BIBI': dict(label='Bibi', info='Grandmother with a silver bun', sex='female', age='old', race='african', eye=1.58, height=1.58,
                 k=OLDW, skin=OLIVE, iris=HAZEL, outfit=['LOAFERS', 'SHIRT_DRESS', 'KNIT_CARDIGAN'], face=[('head/head-round', .5)]),
    'TOBI': dict(label='Tobi', info='Boy with tousled hair', sex='male', age='child', race='caucasian', eye=1.72, height=1.22,
                 k=CHILD, skin=LIGHT, iris=HAZEL, outfit=['SHOES', 'SHORTS', 'TSHIRT'], face=[('head/head-round', .5), *SMALL]),
    'IMANI': dict(label='Imani', info='Girl with two puffs', sex='female', age='child', race='african', eye=1.78, height=1.20,
                  k=CHILD, skin=WARM, iris=DARK, outfit=['SHOES', 'JEANS', 'STRIPED'], face=[('head/head-round', .6), *SMALL]),
    'KITO': dict(label='Kito', info='Curious boy with glasses', sex='male', age='child', race='african', eye=1.70, height=1.12,
                 k=dict(CHILD, head=(2.24, .92)), skin=DEEP, iris=DARK, outfit=['SHOES', 'ROLLED_SHORTS', 'POLO'],
                 face=[('head/head-round', .7), *SMALL]),
}


def dress_head(key, H, body, places, rng, spec_sex):
    hair, face = Part('Hair', 'hair'), Part('Face', 'face')
    sh = places['upperarm_l'][0][2]
    if key == 'JABARI':
        scalp(H, BLACK, hair, vol=.030, ridge=.004, waves=60, line=2)
        beard(H, face, BLACK, .75); moustache(H, face, BLACK, .8); brows(H, face, BLACK, .024)
    elif key == 'ZURI':
        scalp(H, BROWN, hair, vol=.05, ridge=.0); curls(H, hair, BROWN, .105, .13, rng, 22, 300)
        brows(H, face, BLACK, .019); lashes(H, face)
    elif key == 'AMINA':
        headscarf(H, body, hair, (.30, .06, .14), sh); brows(H, face, BROWN, .019); lashes(H, face)
    elif key == 'MARCO':
        scalp(H, BROWN, hair, vol=.045, ridge=.03, waves=26, quiff=.20, sweep=.5)
        for a in (-24, -10, 4, 18): lock(H, hair, BROWN, a, 34, .22, .060, .10, -1.2, .10, back=.10)
        brows(H, face, BROWN, .026)
    elif key == 'LENA':
        scalp(H, AUBURN, hair, vol=.085, ridge=.035, waves=22, length=.52, curl=.17, cover=50, sweep=.3)
        for a, l, w in ((-6, .34, .075), (12, .42, .085), (30, .46, .085), (46, .44, .075), (-26, .30, .070), (-42, .36, .070)):
            lock(H, hair, AUBURN, a, 22, l, w, .05, .3, .22 if a > 0 else -.20)
        brows(H, face, AUBURN, .019); lashes(H, face)
    elif key == 'KENJI':
        scalp(H, BLACK, hair, vol=.055, ridge=.03, waves=24)
        for i in range(46):
            a, p = rng.uniform(-180, 180), rng.uniform(4, 66)
            lock(H, hair, BLACK, a, p * (.75 if abs(a) < 50 else 1), rng.uniform(.17, .25), .050, .06, -.4, rng.uniform(-.1, .1), 6, .12)
        for a in (-34, -18, -2, 14, 30): lock(H, hair, BLACK, a, 38, .24, .046, .05, .2, rng.uniform(-.06, .06), 6)
        brows(H, face, BLACK, .022); glasses(H, face, (.02, .02, .025), False)
    elif key == 'NIA':
        scalp(H, BLACK, hair, vol=.028, ridge=.016, waves=30); tail(H, hair, BLACK, 180, 38, .85, .15, (.60, .10, .02))
        brows(H, face, BLACK, .019); lashes(H, face)
    elif key == 'BABU':
        scalp(H, SILVER, hair, vol=.032, ridge=.008, waves=50, line=-14)
        moustache(H, face, SILVER, 1.35); beard(H, face, SILVER, .45); brows(H, face, SILVER, .030); glasses(H, face, (.16, .09, .03))
    elif key == 'BIBI':
        scalp(H, SILVER, hair, vol=.050, ridge=.030, waves=26, sweep=.2); bun(H, hair, SILVER, 180, 36, .19, .12)
        brows(H, face, (.30, .29, .28), .016); lashes(H, face); glasses(H, face, (.30, .04, .06))
    elif key == 'TOBI':
        scalp(H, SANDY, hair, vol=.075, ridge=.04, waves=20, sweep=.6)
        for i in range(30):
            a, p = rng.uniform(-180, 180), rng.uniform(8, 60)
            lock(H, hair, SANDY, a, p, rng.uniform(.20, .30), .060, .06, .1, rng.uniform(.02, .2), 7, .03)
        for a in (-36, -20, -4, 12, 28): lock(H, hair, SANDY, a, 32, .32, .060, .05, .2, .12)
        brows(H, face, BROWN, .018)
    elif key == 'IMANI':
        scalp(H, BLACK, hair, vol=.030, ridge=.016, waves=30)
        for a in (-118, 118):
            th, p = radians(a), radians(44)
            d = np.array([sin(p) * sin(th), -sin(p) * cos(th), cos(p)])
            c = H.c + d * (float(H.radius(d)) + H.size * .19)
            i = np.arange(60) + .5
            q, w = np.arccos(1 - 2 * i / 60), pi * (1 + 5 ** .5) * i
            hair.add(*ball(c, H.size * .17, 8, 12), BLACK)
            for q1, w1 in zip(q, w):
                e = np.array([sin(q1) * cos(w1), sin(q1) * sin(w1), cos(q1)])
                hair.add(*ball(c + e * H.size * .165, H.size * .060 * rng.uniform(.9, 1.2), 5, 8), BLACK)
            hair.add(*ball(H.c + d * (float(H.radius(d)) + H.size * .035), H.size * .075, 6, 12), (.75, .12, .28))
        brows(H, face, BLACK, .019); lashes(H, face)
    elif key == 'KITO':
        scalp(H, BLACK, hair, vol=.030, ridge=.0); curls(H, hair, BLACK, .062, .045, rng, 0, 330)
        brows(H, face, BLACK, .018); glasses(H, face, (.02, .16, .35))
    if spec_sex == 'male':
        lashes(H, face, thick=.0055, wing=.0)
    return hair, face


def build(key, spec):
    v = VS + target(f"macrodetails/universal-{spec['sex']}-{spec['age']}-averagemuscle-averageweight") \
        + target(f"macrodetails/{spec['race']}-{spec['sex']}-{spec['age']}")
    v = v + both('eyes/{}-eye-height2-incr') * .9 + both('eyes/{}-eye-height1-incr') * .5 \
        + both('eyes/{}-eye-height3-incr') * .5 \
        + target('expression/units/caucasian/mouth-corner-puller') * .75
    v = v + target('mouth/mouth-angles-up') * .6 + both('ears/{}-ear-scale-incr') * .2
    for path, amount in spec['face']:
        v = v + target(path) * amount
    # Cartoon faces are smoother than real ones: relax fine detail around cheeks and brow.
    eye_fn, r_eye, middles = grow_eyes(v, spec['eye'])
    if spec['age'] == 'child' or spec['sex'] == 'male':
        v = flatten_chest(v, .045)
        eye_fn, r_eye, middles = grow_eyes(v, spec['eye'])
    open_eyes = eye_fn(v)
    relax = soften(open_eyes, middles, r_eye)
    grown = relax(open_eyes)
    body_fn, places = stylise(grown, spec['k'])
    unit = 'expression/units/caucasian/'
    keys = {
        'Smile': target(unit + 'mouth-corner-puller') * .9 + target(unit + 'mouth-elevation') * .3,
        'Mouth Open': target(unit + 'mouth-open') * .85,
        'Blink': np.zeros_like(VS),      # made by eyelids()
        'Sad': target(unit + 'mouth-depression') * .9,
        'Surprise': target(unit + 'mouth-open') * .5 + target(unit + 'eye-left-opened-up') + target(unit + 'eye-right-opened-up'),
    }
    final = body_fn(grown)
    # The eyeballs move rigidly with the head.
    A = np.diag([spec['k']['head'][0]] * 2 + [spec['k']['head'][0] * spec['k']['head'][1]])
    joint = ends(grown, 'head')[0]
    eye_at = {s: places['head'][0] + A @ (c - joint) for s, c in middles.items()}
    shapes = {n: body_fn(relax(eye_fn(v + d))) - final for n, d in keys.items()}
    floor = final[:N_BODY, 2].min()
    size = spec['height'] / (final[:N_BODY, 2].max() - floor)
    place = lambda p: (np.asarray(p) - [0, 0, floor]) * size
    final = place(final)
    shapes = {n: d * size for n, d in shapes.items()}
    places = {b: [place(a), place(c)] for b, (a, c) in places.items()}
    eyes = {s: place(c) for s, c in eye_at.items()}
    r = r_eye * size * spec['k']['head'][0]
    kind = 'CHILD' if spec['age'] == 'child' else 'MAN' if spec['sex'] == 'male' else 'WOMAN'
    shape = dict(FACE_SHAPES[kind], **spec.get('shape', {}))
    final, eyes, r, mouth_shift = resculpt(final, eyes, r, shape)
    # Relaxed upper lids: covering the top of the iris looks calm instead of startled.
    H = Head(final, eyes, r)
    rng = np.random.default_rng(7)
    eyelids(H, r)       # measures the lid edges for the lash lines
    hair, face = dress_head(key, H, final, places, rng, spec['sex'])
    inside = Part('Mouth', 'face')
    b = final[:N_BODY]
    close = eyelids(H, r)
    shapes['Blink'] = np.zeros_like(final)
    shapes['Blink'][:N_BODY] = close(b) - b
    shapes['Mouth Open'] = open_mouth(H, final)
    shapes['Surprise'] = open_mouth(H, final, .075, .80)
    wide_open = shape['open'][0] * 1.28, shape['open'][1] * 1.12
    shapes['Surprise'][:N_BODY] += close.shape(b, *wide_open) - b
    if face.v:
        fv = np.array(face.v)
        # Beards and brows move with the skin beneath them, lashes with the lids.
        kd = KDTree(N_BODY)
        for i, q in enumerate(b):
            kd.insert(q, i)
        kd.balance()
        under = [kd.find(q)[1] for q in fv]
        face.moves = {n: d[:N_BODY][under] for n, d in shapes.items()}
        face.moves['Blink'] = close(fv) - fv
        above = fv[:, 2] > max(e[2] for e in eyes.values()) + r * 1.12
        face.moves['Surprise'][above] += [0, 0, H.size * .030]
        lid = close.shape(fv, *wide_open) - fv
        on_lid = np.min([np.linalg.norm(fv - e, axis=1) for e in eyes.values()], axis=0) < r * 1.16
        face.moves['Surprise'][on_lid] = lid[on_lid]
        for n in face.moves:
            face.moves[n][getattr(face, 'rigid', len(fv)):] = 0
    # Inside of the mouth: points that the closed lips hide from the front.
    m, half = mouth_of(H)
    hidden = np.zeros(N_BODY)
    for i in np.nonzero(H.mask & (np.abs(b[:, 0]) < half * 1.15) & (np.abs(b[:, 2] - m[2]) < H.size * .12))[0]:
        if H.tree.ray_cast(Vector(b[i] - [0, H.size * .008, 0]), Vector((0, -1, 0)))[0]:
            hidden[i] = 1
    # Simple cartoon teeth and tongue.
    front = H.vs[LIPS > .0012][:, 1].min()
    s = H.size
    arc = np.linspace(-1, 1, 15)
    teeth = [(u * half * .74, front + s * (.054 + .050 * u * u), m[2] - s * .002) for u in arc]
    inside.add(*tube(teeth, [s * .027 * (1 - .35 * u ** 4) for u in arc], 10, .45), (.84, .83, .79))
    fixed = len(inside.v)
    inside.add(*ball((0, front + s * .150, m[2] - s * .040), s * .056, 10, 14, (.95, 1.0, .36)), (.50, .07, .08))
    drop = {n: shapes[n][list(GROUPS['helper-tongue'])].mean(0) for n in ('Mouth Open', 'Surprise')}
    inside.moves = {n: np.array([[0, 0, 0]] * fixed + [d] * (len(inside.v) - fixed), float) for n, d in drop.items()}
    lips = smooth((LIPS - .0010) / .0012)
    cheek = np.zeros(N_BODY)
    for k, e in ((1, eyes['l']), (-1, eyes['r'])):
        c = H.front(e[0] * 1.12, e[2] - r * 1.75)
        cheek = np.maximum(cheek, 1 - smooth(np.linalg.norm(b - c, axis=1) / (H.size * .17)))
    return dict(verts=b, places=places, shapes={n: d for n, d in shapes.items()}, tint=np.stack([lips, cheek, hidden], 1),
                parts=[eyeballs(H, spec['iris']), hair, face, inside], head_top=H.top, head_size=H.size)


def main(only=None):
    store, meta = {}, {'bones': ORDER, 'parents': [RIG[b].get('parent') or '' for b in ORDER],
                       'rolls': [RIG[b].get('roll', 0) for b in ORDER], 'cast': {}}
    f = FACES['body']
    store['faces'] = np.array([i for q in f for i in q], np.uint16)
    store['sizes'] = np.array([len(q) for q in f], np.uint8)
    i, j = np.nonzero(W[:N_BODY] > .004)
    store['wi'], store['wb'] = i.astype(np.uint16), j.astype(np.uint8)
    store['ww'] = np.round(W[:N_BODY][i, j] * 255).astype(np.uint8)
    for key, spec in CAST.items():
        if only and key not in only:
            continue
        c = build(key, spec)
        q = lambda a: np.asarray(a, np.float32)
        pack = lambda a: np.round(np.asarray(a) * 20000).astype(np.int32).astype(np.int16) \
            if np.abs(a).max() < 1.6 else np.round(np.asarray(a) * 16000).astype(np.int16)
        scale = lambda a: 20000 if np.abs(a).max() < 1.6 else 16000
        store[key + '/v'] = pack(c['verts'])
        store[key + '/tint'] = np.round(c['tint'] * 255).astype(np.uint8)
        store[key + '/bones'] = q([[*a, *b] for a, b in (c['places'][n] for n in ORDER)])
        info = dict(label=spec['label'], info=spec['info'], skin=spec['skin'], outfit=spec['outfit'], scale=scale(c['verts']),
                    age=spec['age'], shapes=list(c['shapes']), parts=[], head=float(c['head_size'] / spec['height']))
        for n, d in c['shapes'].items():
            d = d[:N_BODY]
            idx = np.nonzero(np.abs(d).max(1) > 5e-5)[0]
            store[f'{key}/s/{n}/i'], store[f'{key}/s/{n}/d'] = idx.astype(np.uint16), np.round(d[idx] * 200000).astype(np.int16)
        for p in c['parts']:
            v = np.array(p.v)
            t = f'{key}/{p.name}'
            store[t + '/v'], store[t + '/f'] = pack(v), np.array([a for q_ in p.f for a in q_], np.uint16)
            store[t + '/n'], store[t + '/m'] = np.array([len(q_) for q_ in p.f], np.uint8), np.array(p.m, np.uint8)
            info['parts'].append(dict(name=p.name, kind=p.kind, colors=p.colors, scale=scale(v)))
            if hasattr(p, 'moves'):
                for n in c['shapes']:
                    store[f'{t}/s/{n}'] = np.round(p.moves.get(n, np.zeros_like(v)) * 200000).astype(np.int16)
            if hasattr(p, 'source'):
                for n, d in c['shapes'].items():
                    store[f'{t}/s/{n}'] = np.round(d[p.source] * 200000).astype(np.int16)
        meta['cast'][key] = info
        print(key, len(c['verts']), {p.name: len(p.v) for p in c['parts']})
    store['meta'] = np.frombuffer(json.dumps(meta).encode(), np.uint8)
    path = os.path.join(OUT, 'characters.npz')
    np.savez_compressed(path, **store)
    print(os.path.getsize(path) // 1024, 'KB')


if __name__ == '__main__':
    main(sys.argv[1].split(',') if len(sys.argv) > 1 else None)
