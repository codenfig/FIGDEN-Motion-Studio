# SPDX-License-Identifier: GPL-3.0-or-later
"""IK controls for hands and feet, with pose-preserving IK/FK switching."""
from math import pi
import bpy
from mathutils import Matrix, Vector
from .rigmap import SIDES, body_axes, check_rig
from .rigging import object_mode, select_only

LIMBS = {'arm': ('upper_arm', 'forearm', 'hand', 1), 'leg': ('thigh', 'shin', 'foot', -1)}
IK, COPY = 'FIGDEN IK', 'FIGDEN IK Rotation'


def limbs(mapping):
    for kind, (a, b, c, bend) in LIMBS.items():
        for s in SIDES:
            yield kind, s, mapping[f'{a}.{s}'], mapping[f'{b}.{s}'], mapping[f'{c}.{s}'], bend


def ctrl(end, s, what):
    return f'FIGDEN_{end}_{what}.{s}'


def has_ik(rig):
    return any(c.name.startswith(IK) for pb in rig.pose.bones for c in pb.constraints)


def _pole_angle(rig, upper, fore, pole):
    """Angle that makes Blender's IK reproduce the rest pose exactly."""
    u, f = rig.data.bones[upper], rig.data.bones[fore]
    end = f.tail_local
    normal = (end - u.head_local).cross(pole - u.head_local)
    axis = u.tail_local - u.head_local
    side = normal.cross(axis)
    x = u.matrix_local.to_3x3().col[0]
    angle = x.angle(side)
    return -angle if x.cross(side).angle(axis) < pi / 2 else angle


def add_ik(context, rig):
    mapping = check_rig(rig)
    if has_ik(rig):
        raise ValueError('This rig already has FIGDEN IK controls')
    bones = rig.data.bones
    for kind, s, up, fore, end, _ in limbs(mapping):
        if bones[fore].parent != bones[up] or bones[end].parent != bones[fore]:
            raise ValueError('IK needs simple two-bone limbs. This rig has twist bones '
                             '(MPFB "default"); use the MPFB "Game engine" rig for IK')
    axes = body_axes(rig, mapping)
    select_only(context, [rig], rig)
    mode_poles = {}
    bpy.ops.object.mode_set(mode='EDIT')
    try:
        eb = rig.data.edit_bones
        for kind, s, up, fore, end, bend in limbs(mapping):
            a, b, c = eb[up].head.copy(), eb[fore].head.copy(), eb[end].head.copy()
            size = (c - a).length
            line = (c - a).normalized()
            out = axes @ Vector((0, bend, 0))
            out = (out - line * out.dot(line)).normalized()
            target = eb.new(ctrl('hand' if kind == 'arm' else 'foot', s, 'IK'))
            target.head, target.tail, target.roll = eb[end].head, eb[end].tail, eb[end].roll
            pole = eb.new(ctrl('elbow' if kind == 'arm' else 'knee', s, 'Pole'))
            pole.head = b + out * size * .6
            pole.tail = pole.head + out * size * .1
            for x in (target, pole):
                x.use_deform = False
            mode_poles[(kind, s)] = (target.name, pole.name)
    finally:
        bpy.ops.object.mode_set(mode='OBJECT')
    for kind, s, up, fore, end, _ in limbs(mapping):
        target, pole = mode_poles[(kind, s)]
        ik = rig.pose.bones[fore].constraints.new('IK')
        ik.name = IK
        ik.target, ik.subtarget = rig, target
        ik.pole_target, ik.pole_subtarget = rig, pole
        ik.chain_count = 2
        ik.pole_angle = _pole_angle(rig, up, fore, rig.data.bones[pole].head_local)
        cp = rig.pose.bones[end].constraints.new('COPY_ROTATION')
        cp.name = COPY
        cp.target, cp.subtarget = rig, target
        ik.influence = cp.influence = 0
    to_ik(context, rig)


def set_influence(rig, value):
    for pb in rig.pose.bones:
        for c in pb.constraints:
            if c.name.startswith(IK):
                c.influence = value


def to_ik(context, rig):
    """Move the IK controls onto the current pose, then let them drive."""
    mapping = check_rig(rig)
    context.view_layer.update()
    plan = {}
    for kind, s, up, fore, end, bend in limbs(mapping):
        P = rig.pose.bones
        a, b, c = P[up].head.copy(), P[fore].head.copy(), P[end].head.copy()
        line = (c - a).normalized()
        out = (b - a) - line * (b - a).dot(line)
        if out.length < (c - a).length * .01:       # nearly straight: use the bone's own side
            rest = rig.data.bones[up].matrix_local.to_3x3()
            fwd = body_axes(rig, mapping) @ Vector((0, bend, 0))
            out = P[up].matrix.to_3x3() @ (rest.inverted() @ fwd)
            out -= line * out.dot(line)
        out.normalize()
        ends = ('hand', 'elbow') if kind == 'arm' else ('foot', 'knee')
        plan[ctrl(ends[0], s, 'IK')] = P[end].matrix.copy()
        size = (b - a).length + (c - b).length
        plan[ctrl(ends[1], s, 'Pole')] = Matrix.Translation(b + out * size * .6)
    for name, m in plan.items():
        if name in rig.pose.bones:
            rig.pose.bones[name].matrix = m
    context.view_layer.update()
    set_influence(rig, 1)
    context.view_layer.update()


def to_fk(context, rig):
    """Copy the IK result onto the FK bones, then switch IK off."""
    mapping = check_rig(rig)
    context.view_layer.update()
    names = [n for _, _, up, fore, end, _ in limbs(mapping) for n in (up, fore, end)]
    pose = {n: rig.pose.bones[n].matrix.copy() for n in names}
    set_influence(rig, 0)
    for n in names:     # parents first, updating as we go
        context.view_layer.update()
        rig.pose.bones[n].matrix = pose[n]
    context.view_layer.update()


def remove_ik(context, rig):
    if has_ik(rig):
        to_fk(context, rig)
    for pb in rig.pose.bones:
        for c in [c for c in pb.constraints if c.name.startswith(IK)]:
            pb.constraints.remove(c)
    object_mode(context)
    select_only(context, [rig], rig)
    bpy.ops.object.mode_set(mode='EDIT')
    eb = rig.data.edit_bones
    for b in [b for b in eb if b.name.startswith('FIGDEN_')]:
        eb.remove(b)
    bpy.ops.object.mode_set(mode='OBJECT')
