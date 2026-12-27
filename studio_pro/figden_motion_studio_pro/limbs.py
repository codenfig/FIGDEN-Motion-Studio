# SPDX-License-Identifier: GPL-3.0-or-later
"""Hands, feet, arms, legs and head in any proportion, for the FIGDEN characters.

Every bone gets its own stretch in the resting pose. The body, hair, clothes and skeleton all follow the
same stretch, so motions, physics and finger curling keep working. Nothing is lost: the stretch can be
undone exactly, whatever was changed in between.
"""
import json
import numpy as np
import bpy
from mathutils import Vector
from . import ages, cast

STATE = 'figden_limbs'          # on the rig: the proportions that all its meshes and bones have now
# id: (label, group, how much a full slider changes it)
SLIDERS = {
    'hand_size': ('Hand Size', 'Hands', 1.55), 'palm_width': ('Palm Width', 'Hands', 1.35),
    'finger_length': ('Finger Length', 'Hands', 1.75), 'finger_thick': ('Finger Thickness', 'Hands', 1.6),
    'finger_gap': ('Finger Spacing', 'Hands', 1.45), 'thumb_length': ('Thumb Length', 'Hands', 1.6), 'claws': ('Claws', 'Hands', 1),
    'foot_size': ('Foot Size', 'Feet', 1.5), 'foot_width': ('Foot Width', 'Feet', 1.45), 'toe_length': ('Toe Length', 'Feet', 1.9),
    'arm_length': ('Arm Length', 'Arms and Legs', 1.35), 'arm_thick': ('Arm Thickness', 'Arms and Legs', 1.6),
    'leg_length': ('Leg Length', 'Arms and Legs', 1.35), 'leg_thick': ('Leg Thickness', 'Arms and Legs', 1.45),
    'neck_length': ('Neck Length', 'Head', 1.8), 'head_size': ('Head Size', 'Head', 1.6),
}
SHAPES = {
    'Natural': {}, 'Slim Hands': dict(finger_length=.35, finger_thick=-.5, palm_width=-.4), 'Strong Hands': dict(hand_size=.3, palm_width=.45, finger_thick=.6),
    'Long Fingers': dict(finger_length=1, finger_thick=-.25, thumb_length=.6), 'Big Hands': dict(hand_size=1), 'Small Hands': dict(hand_size=-.7),
    'Claws': dict(claws=1, finger_length=.5, finger_thick=.15), 'Big Feet': dict(foot_size=1, foot_width=.3), 'Small Feet': dict(foot_size=-.6),
    'Long Legs': dict(leg_length=.8, leg_thick=-.1), 'Athlete': dict(arm_thick=.45, leg_thick=.35, hand_size=.15, arm_length=.1),
    'Cartoon': dict(head_size=.75, hand_size=.7, finger_thick=.6, finger_length=-.25, foot_size=.6, arm_thick=-.3, leg_thick=-.2, leg_length=-.35),
    'Toy': dict(head_size=1.2, leg_length=-1, arm_length=-.6, hand_size=.3, foot_size=.3, neck_length=-.8, finger_length=-.4, finger_thick=.6),
    'Giant': dict(head_size=-.5, hand_size=.7, finger_thick=.5, arm_length=.45, arm_thick=.8, foot_size=.6, leg_thick=.7, neck_length=-.3),
    'Alien': dict(head_size=.7, neck_length=.7, arm_length=.8, arm_thick=-.7, leg_thick=-.6, finger_length=1.1, finger_thick=-.5, hand_size=.2),
}
_CACHE = {}


def wanted(rig):
    p = rig.figden_pro_person
    return {k: round(getattr(p, k), 4) for k in SLIDERS if abs(getattr(p, k)) > 1e-4}


def rest(key):
    """Skeleton and skin weights this person was made with."""
    if key not in _CACHE:
        with np.load(cast.PATH, allow_pickle=False) as z:
            bones = z[key + '/bones'].astype(float)
            w = np.zeros((len(z[key + '/v']), len(bones)), np.float32)
            w[z['wi'].astype(int), z['wb'].astype(int)] = z['ww'] / 255
            skin = z[key + '/v'].astype(float) / cast.meta()['cast'][key]['scale']
        _CACHE[key] = dict(head=bones[:, :3], tail=bones[:, 3:], skin=skin, weights=w / np.maximum(w.sum(1, keepdims=True), 1e-6))
    return _CACHE[key]


def aged(key, years):
    """Skeleton and skin at the chosen age, before any stretching."""
    r = rest(key)
    if not years:
        return r
    d = ages.total(key, years, 'bones')
    return dict(r, head=r['head'] + d[:, :3], tail=r['tail'] + d[:, 3:], skin=r['skin'] + ages.total(key, years, 'body'))


def carry(rig, before, after):
    """Clothes roughly follow a body that grows or shrinks, until they are fitted again."""
    key, names = rig['figden_character'], cast.meta()['bones']
    a, b = aged(key, before), aged(key, after)
    size = np.linalg.norm(b['tail'] - b['head'], axis=1) / np.linalg.norm(a['tail'] - a['head'], axis=1)
    whole = np.ptp(b['skin'][:, 2]) / np.ptp(a['skin'][:, 2])
    size = np.sqrt(size * whole)
    off = b['head'] - a['head'] * size[:, None]
    for obj in [o for o in rig.children if o.type == 'MESH' and not o.get('figden_body') and not o.get('figden_piece')]:
        w = weights_of(obj, names)
        if w is not None:
            for points in points_of(obj.data):
                points.foreach_set('co', (read(points) * (w @ size)[:, None] + w @ off).astype(np.float32).ravel())
            obj.data.update()


def stretches(key, want, years=0):
    """(names, 3x3 matrices, offsets, heads, tails): a point p of bone i goes to matrix[i] @ p + offset[i]."""
    m, r = cast.meta(), aged(key, years)
    names, head, tail = m['bones'], r['head'], r['tail']
    size = {k: SLIDERS[k][2] ** want.get(k, 0) for k in SLIDERS}
    at = {n: i for i, n in enumerate(names)}
    A, new = np.zeros((len(names), 3, 3)), np.zeros((len(names), 3))
    off = np.zeros((len(names), 3))
    for i, (n, parent) in enumerate(zip(names, m['parents'])):
        side = n[-1]
        axis = (tail[i] - head[i]) / np.linalg.norm(tail[i] - head[i])
        long, thick, extra, shift = 1.0, 1.0, np.eye(3), np.zeros(3)
        part = n.split('_')[0]
        if part in ('upperarm', 'lowerarm'):
            long, thick = size['arm_length'], size['arm_thick']
        elif part in ('thigh', 'calf'):
            long, thick = size['leg_length'], size['leg_thick']
        elif part in ('foot', 'ball'):
            long = thick = size['foot_size']
            long *= size['toe_length'] if part == 'ball' else 1
            extra = np.diag((size['foot_width'], 1, 1))
        elif part in ('hand', 'index', 'middle', 'ring', 'pinky', 'thumb'):
            long = thick = size['hand_size']
            across = head[at[f'index_01_{side}']] - head[at[f'pinky_01_{side}']]
            across /= np.linalg.norm(across)
            if part == 'hand':
                extra = np.eye(3) + (size['palm_width'] - 1) * np.outer(across, across)
            else:
                long *= size['thumb_length'] if part == 'thumb' else size['finger_length']
                thick *= size['finger_thick']
                if n[-4:-2] == '01' and part != 'thumb':
                    middle = (head[at[f'middle_01_{side}']] + head[at[f'ring_01_{side}']]) / 2
                    shift = across * ((head[i] - middle) @ across) * (size['finger_gap'] - 1) * size['hand_size']
        elif part == 'neck':
            long = size['neck_length']
        elif part == 'head':
            long = thick = size['head_size']
        A[i] = (thick * np.eye(3) + (long - thick) * np.outer(axis, axis)) @ extra
        if parent:
            j = at[parent]
            new[i] = A[j] @ head[i] + off[j] + shift
        else:
            new[i] = head[i]
        off[i] = new[i] - A[i] @ head[i]
    # Feet stay on the floor
    feet = np.nonzero(r['weights'][:, [at[n] for n in names if n.startswith(('foot', 'ball'))]].sum(1) > .9)[0]
    low = blend(r['weights'][feet], A, off, r['skin'][feet])[:, 2].min() - r['skin'][feet, 2].min()
    off[:, 2] -= low
    new[:, 2] -= low
    keep = names.index('Root')
    A[keep], off[keep], new[keep] = np.eye(3), 0, head[keep]
    ends = new + np.einsum('bij,bj->bi', A, tail - head)
    ends[keep] = tail[keep]
    return names, A, off, new, ends


def blend(weights, A, off, points):
    a = (weights @ A.reshape(len(A), 9)).reshape(-1, 3, 3)
    return np.einsum('vij,vj->vi', a, points) + weights @ off


def weights_of(obj, names):
    """Skin weights of any mesh on the rig, or None if it does not follow our bones."""
    n = len(obj.data.vertices)
    known = (obj.data.as_pointer(), n)
    if obj.get('figden_body'):
        return rest(obj.parent['figden_character'])['weights']
    if known in _CACHE:
        return _CACHE[known]
    at = {name: i for i, name in enumerate(names)}
    groups = {g.index: at[g.name] for g in obj.vertex_groups if g.name in at}
    if not groups:
        return None
    w = np.zeros((n, len(names)), np.float32)
    if len(groups) == 1:
        w[:, next(iter(groups.values()))] = 1
    else:
        for i, v in enumerate(obj.data.vertices):
            for g in v.groups:
                if g.group in groups:
                    w[i, groups[g.group]] = g.weight
        total = w.sum(1, keepdims=True)
        w = np.where(total > 1e-6, w / np.maximum(total, 1e-6), 0)
        w[total[:, 0] <= 1e-6, names.index('pelvis')] = 1
    if len(_CACHE) > 80:
        for k in [k for k in _CACHE if isinstance(k, tuple)]:
            del _CACHE[k]
    _CACHE[known] = w
    return w


def claw_shape(key):
    """What the Claws slider adds: fingertips that run out into a point."""
    if ('claw', key) not in _CACHE:
        r, names = rest(key), cast.meta()['bones']
        d = np.zeros_like(r['skin'])
        for i, n in enumerate(names):
            if '_03_' not in n:
                continue
            on = np.nonzero(r['weights'][:, i] > .4)[0]
            axis = r['tail'][i] - r['head'][i]
            size = np.linalg.norm(axis)
            axis /= size
            p = r['skin'][on] - r['head'][i]
            along = p @ axis
            u = np.clip((along / max(along.max(), 1e-9) - .30) / .70, 0, 1)
            round_ = p - along[:, None] * axis
            f = (u * u * (3 - 2 * u))[:, None]
            down = np.array((0, 0, -1.0)) if abs(axis[2]) < .8 else np.array((0, -1.0, 0))
            d[on] += axis * size * 1.15 * f ** 1.5 - round_ * .86 * f + down * size * .12 * f ** 2
        _CACHE['claw', key] = d.astype(np.float32)
    return _CACHE['claw', key]


def points_of(mesh):
    return [mesh.vertices, *([k.data for k in mesh.shape_keys.key_blocks] if mesh.shape_keys else [])]


def read(points):
    co = np.empty(len(points) * 3, np.float32)
    points.foreach_get('co', co)
    return co.reshape(-1, 3).astype(float)


def convert(rig, new):
    """Take every mesh from the proportions it has to the new ones. The skeleton follows with set_bones."""
    old = json.loads(rig.get(STATE, '{}'))
    if old == new:
        return False
    key = rig['figden_character']
    years = rig.get(ages.SHAPED, 0)
    names, A0, t0, _, _ = stretches(key, old, years)
    _, A1, t1, _, _ = stretches(key, new, years)
    same = np.abs(A0 - A1).max((1, 2)) + np.abs(t0 - t1).max(1) < 1e-7
    more = new.get('claws', 0) - old.get('claws', 0)
    for obj in [o for o in rig.children if o.type == 'MESH']:
        w = weights_of(obj, names)
        claw = obj.get('figden_body') and abs(more) > 1e-6
        if w is None or (not claw and not w[:, ~same].any()):
            continue
        a, b = ((w @ A.reshape(-1, 9)).reshape(-1, 3, 3) for A in (A0, A1))
        back, s0, s1 = np.linalg.inv(a), w @ t0, w @ t1
        for points in points_of(obj.data):
            flat = np.einsum('vij,vj->vi', back, read(points) - s0)
            if claw:
                flat += claw_shape(key) * more
            points.foreach_set('co', (np.einsum('vij,vj->vi', b, flat) + s1).astype(np.float32).ravel())
        obj.data.update()
    rig[STATE] = json.dumps(new)
    return True


def set_bones(rig):
    """Give the skeleton the proportions that the meshes have. The pose and the animation stay."""
    names, _, _, heads, tails = stretches(rig['figden_character'], json.loads(rig.get(STATE, '{}')), rig.get(ages.SHAPED, 0))
    bones = rig.data.bones
    if all((bones[n].head_local - Vector(h)).length < 1e-6 and (bones[n].tail_local - Vector(t)).length < 1e-6
           for n, h, t in zip(names, heads, tails) if n in bones):
        return
    context = bpy.context
    active, mode = context.view_layer.objects.active, context.mode
    if active and mode != 'OBJECT':
        bpy.ops.object.mode_set(mode='OBJECT')
    hidden = rig.hide_get()
    rig.hide_set(False)
    context.view_layer.objects.active = rig
    bpy.ops.object.mode_set(mode='EDIT')
    try:
        for n, h, t in zip(names, heads, tails):
            b = rig.data.edit_bones.get(n)
            if b:
                roll = b.roll
                b.head, b.tail = Vector(h), Vector(t)
                b.roll = roll
    finally:
        bpy.ops.object.mode_set(mode='OBJECT')
    rig.hide_set(hidden)
    context.view_layer.objects.active = active
    if mode == 'POSE' and active == rig:
        bpy.ops.object.mode_set(mode='POSE')
    for obj in rig.children:
        if obj.parent_type == 'BONE' and obj.get('figden_piece'):
            cast.follow_head(obj, rig)


class natural:
    """with natural(rig): the meshes have their original proportions, so that faces and hair can be worked on."""
    def __init__(self, rig):
        self.rig, self.state = rig, json.loads(rig.get(STATE, '{}'))

    def __enter__(self):
        convert(self.rig, {})

    def __exit__(self, *error):
        convert(self.rig, self.state)


def apply(rig):
    if convert(rig, wanted(rig)):
        set_bones(rig)
