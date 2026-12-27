# SPDX-License-Identifier: GPL-3.0-or-later
"""Keeps hands and forearms out of the body, whatever its shape and clothes.

The body is measured once per motion: skin, hair and clothes are sorted by the bone that moves
them, and each part becomes a closed convex shape. While a pose is solved, small balls along the
forearm, the palm and the fingers are pushed out of those shapes, and the arm follows.
"""
import bmesh
import numpy as np
from mathutils import Matrix, Vector
from .rigmap import SIDES

SIGN = {'L': 1, 'R': -1}
PARTS = ('hips', 'chest', 'head', 'thigh.L', 'thigh.R', 'shin.L', 'shin.R')
MOST = 2500         # points looked at per mesh: plenty for a shape, and quick


def slot_of_bones(skel):
    """{bone name: slot that carries it}; bones between two slots go with the nearer one."""
    direct = {n: s for s, n in skel.map.items()}
    blend = {step[0]: step[4] for step in skel.steps if step[4]}
    finger = {n: f'hand.{s}' for n, s, _ in skel.fingers}
    out = {}
    for b in skel.rig.data.bones:       # parents come before children
        if b.name in direct:
            out[b.name] = direct[b.name]
        elif b.name in finger:
            out[b.name] = 'finger:' + b.name
        elif b.name in blend:
            low, high, w = blend[b.name]
            # The neck is left out: a hand near the chin is not inside anything.
            out[b.name] = None if high == 'head' else high if w >= .5 else low
        else:
            out[b.name] = out.get(b.parent.name) if b.parent else None
    return out


def points_by_slot(skel, meshes):
    """{slot: rest positions in body space} of everything the character is made of and wears."""
    rig, slots, found = skel.rig, slot_of_bones(skel), {}
    inverse = rig.matrix_world.inverted()
    for o in meshes:
        n = len(o.data.vertices)
        if not n or o.get('figden_part') == 'hair':      # a hand may disappear in thick hair
            continue
        if o.parent == rig and o.parent_type == 'BONE' and o.parent_bone in rig.data.bones:
            bone = rig.data.bones[o.parent_bone]
            to = (bone.matrix_local @ Matrix.Translation((0, bone.length, 0))
                  @ o.matrix_parent_inverse @ o.matrix_basis)
            whole = slots.get(o.parent_bone)
        else:
            to, whole = inverse @ o.matrix_world, None
        to = np.array(skel.inv.to_4x4() @ to)
        names = {g.index: slots.get(g.name) for g in o.vertex_groups if g.name in slots}
        verts = o.data.vertices
        for i in range(0, n, max(1, n // MOST)):
            v = verts[i]
            slot = whole
            if not whole:
                best = 0
                for g in v.groups:
                    if g.weight > best and g.group in names:
                        best, slot = g.weight, names[g.group]
            if slot:
                found.setdefault(slot, []).append((*v.co, 1))
        for slot, rows in found.items():        # finish this mesh: into body space
            if rows and len(rows[-1]) == 4:
                done = [r for r in rows if len(r) == 3]
                new = np.array([r for r in rows if len(r) == 4]) @ to.T
                found[slot] = done + [tuple(r) for r in new[:, :3]]
    return {s: np.array(r) for s, r in found.items()}


def hull(points):
    """Outward planes (normals, offsets) around the points, or None."""
    if len(points) < 12:
        return None
    bm = bmesh.new()
    try:
        for p in points:
            bm.verts.new(p)
        made = bmesh.ops.convex_hull(bm, input=bm.verts)
        faces = [g for g in made['geom'] if isinstance(g, bmesh.types.BMFace)]
        centre = points.mean(0)
        rows = {}
        for f in faces:
            if f.calc_area() < 1e-10:
                continue
            f.normal_update()
            n = np.array(f.normal)
            c = np.array(f.verts[0].co)
            if n @ (centre - c) > 0:
                n = -n
            key = tuple(np.round(n * 12))       # nearly parallel faces count once
            off = n @ c
            if key not in rows or off > rows[key][1]:
                rows[key] = n, off
    finally:
        bm.free()
    if len(rows) < 4:
        return None
    return np.array([r[0] for r in rows.values()]), np.array([r[1] for r in rows.values()])


def thickness(points, a, b, usual):
    """Radius of a limb around the line a-b."""
    if len(points) < 6:
        return usual
    line = b - a
    t = np.clip((points - a) @ line / max(line @ line, 1e-12), 0, 1)
    return float(np.clip(np.percentile(np.linalg.norm(points - a - t[:, None] * line, axis=1), 60),
                         usual * .4, usual * 2.2))


class Body:
    def __init__(self, skel, meshes):
        self.skel = skel
        H = {s: np.array(v) for s, v in skel.head.items()}
        self.H = H
        found = points_by_slot(skel, meshes)
        self.scale = skel.unit / .85            # leg length of a 1.7 m adult
        # Raised knees lift a skirt or a robe away from where it hangs at rest.
        loose = any('FIGDEN Loose' in o.vertex_groups for o in meshes)
        self.parts = {}
        for s in PARTS:
            if s in H and s in found:
                p = found[s]
                if s == 'hips':         # thighs carry the seat; the pelvis must reach them
                    p = np.vstack([p] + [found[t][found[t][:, 2] > H[t][2] - .03 * self.scale]
                                         for t in ('thigh.L', 'thigh.R') if t in found])
                planes = hull(p)
                if planes:
                    n, o = planes
                    room = .034 * self.scale if loose and s not in ('chest', 'head') else 0
                    self.parts[s] = n, o - n @ H[s] + room      # relative to the joint
        self.finger = {s: [] for s in SIDES}
        bones = skel.rig.data.bones
        to = np.array(skel.inv)
        for name, s, digit in skel.fingers:
            b = bones[name]
            up = b.parent.name if b.parent and any(f[0] == b.parent.name for f in skel.fingers) else None
            a, c = to @ np.array(b.head_local), to @ np.array(b.tail_local)
            r = thickness(found.get('finger:' + name, np.empty((0, 3))), a, c, .009 * self.scale)
            self.finger[s].append((name, up, digit, a, c, r))
        self.radius = {}
        for s in SIDES:
            fore = found.get(f'forearm.{s}', np.empty((0, 3)))
            hand = found.get(f'hand.{s}', np.empty((0, 3)))
            a, c = H[f'forearm.{s}'], H[f'hand.{s}']
            self.radius[s] = thickness(fore, a, c, .036 * self.scale)
            middle = hand.mean(0) if len(hand) else c + (c - a) * .3
            self.radius['palm' + s] = thickness(hand, c, middle, .022 * self.scale)
            self.finger[s].insert(0, ('', None, None, c, middle, self.radius['palm' + s]))

    def balls(self, s, curl, axis):
        """Ball centres of one hand relative to the wrist, in the hand's rest frame."""
        wrist = self.H[f'hand.{s}']
        turn, start, out = {}, {}, []
        for name, up, digit, a, c, r in self.finger[s]:
            if not name:
                out.append((c - wrist, r))
                continue
            bent = curl[0 if digit == 'index' else 1] if isinstance(curl, tuple) else curl
            above = turn.get(up, np.eye(3))
            if up in start:
                old, new = start[up]
                here = new + above @ (a - old)
            else:
                here = a - wrist
            R = above @ np.array(Matrix.Rotation(np.radians(bent), 3, axis))
            turn[name], start[name] = R, (a, here)
            out.append((here + R @ (c - a), r))
        return np.array([b[0] for b in out]), np.array([b[1] for b in out])


def push_out(p, r, parts, side, soft):
    """How far each ball has to move to be outside every body part."""
    move = np.zeros_like(p)
    for name, (R, at, n, o) in parts.items():
        q = (p + move - at) @ R         # into the part's own frame
        d = q @ n.T - o                 # distance beyond every face
        # Leave on the arm's own side, and not through the back.
        bias = np.maximum(0, -n[:, 0] * side) * .10 + np.maximum(0, n[:, 1]) * .05
        if name == 'head':      # beside the ear or before the face, never down to the throat
            bias = bias + np.maximum(0, -n[:, 2]) * .9
        e = d - bias * (soft * 60)
        w = np.exp(np.clip((e - e.max(1, keepdims=True)) / soft, -40, 0))
        w /= w.sum(1, keepdims=True)
        gap = d.max(1) - r
        out = w @ n
        out /= np.maximum(np.linalg.norm(out, axis=1, keepdims=True), 1e-6)
        inside = d.max(1) < r
        if not inside.any() and gap.min() > soft * 3:
            continue
        along = np.where(gap < 0, (r - (w * d).sum(1)), 0)
        near = soft * np.log1p(np.exp(np.clip(-gap / soft, -30, 30)))      # soft landing
        amount = np.where(gap < 0, np.maximum(along, near), near)
        move += (amount[:, None] * out) @ R.T
    return move


def clear_arms(body, D, joints, shoulders, arms, curl):
    """Correct {slot: rotation} of both arms. Limb directions point down their own -Z."""
    skel = body.skel
    soft = .006 * body.scale
    parts = {}
    for name, (n, o) in body.parts.items():
        R = D[name] @ skel.canon[name] if name in skel.canon else D[name]
        parts[name] = np.array(R), np.array(joints[name]), n, o
    for s in SIDES:
        up, fore, hand = (D[f'{x}.{s}'] for x in ('upper_arm', 'forearm', 'hand'))
        a, b = arms[s]
        S = np.array(shoulders[s])
        offsets, radii = body.balls(s, curl[s], skel.curl_axis[s])
        along = np.array([.35, .6, .85, 1.0])
        for _ in range(7):
            u, v = np.array(up.col[2]) * -a, np.array(fore.col[2]) * -b
            E = S + u
            wrist = E + v
            G = np.array(hand @ skel.canon[f'hand.{s}'])
            p = np.vstack([E + along[:, None] * v, wrist + offsets @ G.T])
            r = np.concatenate([np.full(len(along), body.radius[s] * .85), radii * .9])
            move = push_out(p, r, parts, SIGN[s], soft)
            size = np.linalg.norm(move, axis=1)
            if size.max() < .0015 * body.scale:
                break
            k = len(along)
            # The wrist follows the ball in most trouble; the elbow follows the forearm.
            w = size ** 3 / (size ** 3).sum()
            to_wrist = (w[:, None] * move).sum(0)
            f = size[:k] ** 2 * (1 - along)
            to_elbow = (f[:, None] * move[:k]).sum(0) / f.sum() * 1.2 if f.sum() > 1e-12 else 0
            W, E = wrist + to_wrist * 1.05, E + to_elbow + to_wrist * .25
            up, fore, hand = bend_to(up, fore, hand, S, E, W, a, b)
        D[f'upper_arm.{s}'], D[f'forearm.{s}'], D[f'hand.{s}'] = up, fore, hand


def bend_to(up, fore, hand, S, E, W, a, b):
    """Reach W with the elbow as near E as possible, turning each bone as little as possible."""
    line = Vector(W - S)
    dist = min(max(line.length, abs(a - b) + 1e-3 * a), (a + b) * .9995)
    e = line.normalized() if line.length > 1e-9 else Vector((0, 0, -1))
    n = Vector(E - S)
    n -= e * n.dot(e)
    if n.length < 1e-6:
        n = Vector((0, 1, 0)) - e * e.y
    n.normalize()
    t = (a * a - b * b + dist * dist) / (2 * dist)
    mid = e * t + n * max(a * a - t * t, 0) ** .5
    new_up, new_fore = mid.normalized(), (e * dist - mid).normalized()
    q = (-up.col[2]).rotation_difference(new_up).to_matrix()
    k = (-fore.col[2]).rotation_difference(new_fore).to_matrix()
    return q @ up, k @ fore, k @ hand
