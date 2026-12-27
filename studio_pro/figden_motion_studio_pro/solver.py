# SPDX-License-Identifier: GPL-3.0-or-later
"""Turns a rig-independent Pose into bone rotations for one particular skeleton.

Poses are described in body space, so the same motion works on a T-pose Mixamo rig
and an A-pose MPFB rig. Legs are always solved from foot targets, which is what
keeps feet planted instead of sliding.
"""
from math import radians, sqrt
import re
import bpy
import numpy as np
from mathutils import Matrix, Quaternion, Vector
from .contact import clear_arms
from .rigmap import SIDES, body_axes, check_rig, find_fingers, split_side

DOWN = Vector((0, 0, -1))
SIGN = {'L': 1, 'R': -1}
FOREARM = .6        # share of a hand's roll that the forearm takes
ROLL = 95           # a forearm turns no further than this either way


def rot(axis, degrees):
    return Matrix.Rotation(radians(degrees), 3, axis)


def torso(pitch=0, roll=0, yaw=0):
    """Degrees: lean forward, lean to own left, turn to own left."""
    return rot('Z', yaw) @ rot('Y', roll) @ rot('X', pitch)


class Arm:
    """Arm pose. Angles in degrees from hanging straight down.

    flex: swing forward, out: lift sideways, turn: rotate the forearm inward,
    elbow: bend, palm: turn the palm down (+) or up (-), wrist: bend the hand toward the palm.
    With `to`, the wrist reaches that point instead: (outward, forward, up) in arm
    lengths from the base of the skull ('head') or between the shoulders ('chest').
    `pole` is where the elbow points: (outward, forward, up).
    """
    def __init__(self, flex=4, out=9, turn=5, elbow=14, palm=0, wrist=0,
                 to=None, near='chest', pole=(.5, -.5, -1)):
        self.flex, self.out, self.turn, self.elbow = flex, out, turn, elbow
        self.palm, self.wrist = palm, wrist
        self.to, self.near, self.pole = to, near, pole


class Foot:
    """Foot target. Distances in leg lengths, relative to the standing position.

    pitch > 0 lifts the heel (pivots on the ball), pitch < 0 lifts the toes.
    yaw turns the toes outward; orbit swings the whole foot around the body.
    """
    def __init__(self, out=0, fwd=0, up=0, pitch=0, yaw=6, orbit=0):
        self.out, self.fwd, self.up = out, fwd, up
        self.pitch, self.yaw, self.orbit = pitch, yaw, orbit


class Pose:
    def __init__(self):
        self.shift = (0, 0, -.015)      # hips: left, forward, up (leg lengths)
        self.hips = (0, 0, 0)           # pitch, roll, yaw
        self.chest = (0, 0, 0)          # relative to hips
        self.head = (0, 0, 0)           # relative to chest
        self.shrug = {'L': 0, 'R': 0}
        self.arm = {'L': Arm(), 'R': Arm()}   # Arm, or (Arm, Arm, blend 0..1)
        self.foot = {'L': Foot(), 'R': Foot()}
        self.curl = {'L': 14, 'R': 14}  # finger bend per joint, or (index, others)
        self.knees = 0                  # degrees the knees point outward

    def mirrored(self):
        p = Pose()
        p.shift = (-self.shift[0],) + tuple(self.shift[1:])
        for n in ('hips', 'chest', 'head'):
            a, b, c = getattr(self, n)
            setattr(p, n, (a, -b, -c))
        for n in ('shrug', 'arm', 'foot', 'curl'):
            v = getattr(self, n)
            setattr(p, n, {'L': v['R'], 'R': v['L']})
        for f in p.foot.values():
            f.orbit = -f.orbit
        p.knees = self.knees
        return p


def _frame(direction, hinge):
    z = -direction.normalized()
    x = (hinge - z * hinge.dot(z)).normalized()
    return Matrix((x, z.cross(x), z)).transposed()


def two_bone(start, target, a, b, pole, bend):
    """Rotations of a two-bone limb. bend = -1 for knees (forward), 1 for elbows."""
    line = target - start
    dist = min(max(line.length, abs(a - b) + 1e-4 * a), (a + b) * .9995)
    e = line.normalized() if line.length > 1e-9 else DOWN.copy()
    n = pole - e * pole.dot(e)
    if n.length < 1e-6:
        n = Vector((0, bend, 0)) - e * (bend * e.y)
    n.normalize()
    along = (a * a - b * b + dist * dist) / (2 * dist)
    height = sqrt(max(a * a - along * along, 0))
    mid = e * along + n * height
    hinge = n.cross(e) * -bend
    return _frame(mid, hinge), _frame(e * dist - mid, hinge)


def mean_turn(turns, weights):
    first = turns[len(turns) // 2].to_quaternion()
    total = [0.0] * 4
    for m, w in zip(turns, weights):
        q = m.to_quaternion()
        q.make_compatible(first)
        for i in range(4):
            total[i] += q[i] * w
    return Quaternion(total).normalized().to_matrix()


class Skeleton:
    """Rest-pose measurements of a rig, plus conversion from body space to bones."""
    body = None         # set to keep the hands out of the character's own body

    def __init__(self, rig):
        self.rig = rig
        self.map = check_rig(rig)
        self.axes = body_axes(rig, self.map)
        self.inv = self.axes.transposed()
        bones = rig.data.bones
        self.head = {s: self.inv @ bones[n].head_local for s, n in self.map.items()}
        self.leg = {}
        self.arm = {}
        self.canon = {}
        for s in SIDES:
            h = self.head
            pairs = {'upper_arm': ('upper_arm', 'forearm'), 'forearm': ('forearm', 'hand'),
                     'thigh': ('thigh', 'shin'), 'shin': ('shin', 'foot')}
            length = {}
            for part, (p, q) in pairs.items():
                d = h[f'{q}.{s}'] - h[f'{p}.{s}']
                length[part] = max(d.length, 1e-6)
                self.canon[f'{part}.{s}'] = d.rotation_difference(DOWN).to_matrix()
            self.canon[f'hand.{s}'] = self.canon[f'forearm.{s}']
            self.arm[s] = (length['upper_arm'], length['forearm'])
            self.leg[s] = (length['thigh'], length['shin'])
        self.unit = sum(self.leg['L'] + self.leg['R']) / 2
        self.reach = sum(self.arm['L'] + self.arm['R']) / 2
        self.ball, self.narrow = {}, {}
        for s in SIDES:
            foot = bones[self.map[f'foot.{s}']]
            ankle = self.head[f'foot.{s}']
            ball = self.head.get(f'toe.{s}') or self.inv @ foot.tail_local
            if ankle.y - ball.y < self.unit * .04:   # unusable foot bone (pointing down)
                ball = ankle + Vector((0, -.15, -.07)) * self.unit
            # Stand naturally even if the rest pose has the legs spread wide.
            hip = self.head[f'thigh.{s}'].x - self.head['hips'].x
            wide = ankle.x - self.head['hips'].x - 1.35 * hip
            self.narrow[s] = Vector((-wide if wide * SIGN[s] > 0 else 0, 0, 0))
            self.ball[s] = ball
        self.fingers = find_fingers(rig)
        self._measure_palms()
        self._order()

    def _measure_palms(self):
        """Find which way each palm faces, so hands and finger curls look right."""
        bones = self.rig.data.bones
        self.curl_axis = {}
        for s in SIDES:
            c = self.canon[f'hand.{s}']
            self.curl_axis[s] = c.transposed() @ Vector((0, SIGN[s], 0))
            wrist = self.map[f'hand.{s}']
            knuckles = {}
            for n, side, digit in self.fingers:
                above = [b.name for b in bones[n].parent_recursive]
                if side == s and wrist in above and not any(f[0] in above for f in self.fingers):
                    knuckles[n] = (digit, self.inv @ bones[n].head_local)
            index = next((v for d, v in knuckles.values() if d == 'index'), None)
            if index is None or len(knuckles) < 2:
                continue
            pinky = max((v for _, v in knuckles.values()), key=lambda v: (v - index).length)
            across = c @ (index - pinky)
            across.z = 0
            if across.length < 1e-6:
                continue
            # Hanging straight down, the index finger should be at the front.
            twist = across.normalized().rotation_difference(Vector((0, -1, 0)))
            half = twist.copy()
            half.identity()
            half = half.slerp(twist, .5)
            self.canon[f'hand.{s}'] = twist.to_matrix() @ c
            self.canon[f'forearm.{s}'] = half.to_matrix() @ self.canon[f'forearm.{s}']
            self.curl_axis[s] = (pinky - index).normalized() * SIGN[s]

    def _order(self):
        """Hierarchy walk covering mapped bones, everything between them, and fingers."""
        bones = self.rig.data.bones
        slot_of = {n: s for s, n in self.map.items()}
        for b in bones:     # MPFB default rig: five separate toes that move as one
            base, side = split_side(b.name)
            if side and re.match(r'toe[1-5]1$', base) and f'toe.{side}' not in self.map:
                slot_of[b.name] = f'toe.{side}'
        finger = {n: (s, d) for n, s, d in self.fingers}
        need = set()
        for n in list(slot_of) + list(finger):
            b = bones[n]
            while b and b.name not in need:
                need.add(b.name)
                b = b.parent
        hips, chest = self.map['hips'], self.map['chest']

        def between(top, bottom):
            chain, b = [], bones[bottom].parent
            while b and b.name != top:
                chain.append(b.name)
                b = b.parent
            return chain[::-1] if b else []

        blend = {}
        for a, b, chain in (('hips', 'chest', between(hips, chest)),
                            ('chest', 'head', between(chest, self.map['head']))):
            for i, n in enumerate(chain):
                blend[n] = (a, b, (i + 1) / (len(chain) + 1))
        self.steps = []
        for b in bones:     # parents always come before children
            if b.name in need:
                rest = b.matrix_local.to_3x3().normalized()
                self.steps.append((b.name, b.parent.name if b.parent and b.use_inherit_rotation
                                   else None, rest, slot_of.get(b.name), blend.get(b.name),
                                   finger.get(b.name)))
        # Bones that receive keys: the pose uses these and no others.
        self.keyed = [s[0] for s in self.steps if s[3] or s[4] or s[5]]
        self.passive = [s[0] for s in self.steps if not (s[3] or s[4] or s[5])]

    # -- Pose -> body-space rotations ------------------------------------
    def _arm(self, spec, s, D, origin):
        if isinstance(spec, tuple):
            a, b, w = spec
            ra, rb = self._arm(a, s, D, origin), self._arm(b, s, D, origin)
            return [x.to_quaternion().slerp(y.to_quaternion(), w).to_matrix()
                    for x, y in zip(ra, rb)]
        k, chest = SIGN[s], D['chest']
        if spec.to:
            def vec(v):
                return Vector((v[0] * k, -v[1], v[2]))
            base = origin[spec.near] + D[spec.near] @ (vec(spec.to) * self.reach)
            up, fore = two_bone(origin[s], base, *self.arm[s], chest @ vec(spec.pole), 1)
        else:
            # A shoulder can only lift the arm overhead by turning it outward on the way.
            open_ = min(max(spec.out - 90, 0) * 1.5, 84) * min(max((spec.turn + 84) / 84, 0), 1)
            up = (chest @ rot('X', -spec.flex) @ rot('Y', -spec.out * k)
                  @ rot('Z', (open_ - spec.turn) * k))
            fore = up @ rot('X', -spec.elbow)
        # Turning the hand over happens along the whole forearm; a wrist alone cannot twist.
        roll = max(-ROLL, min(ROLL, spec.palm)) * -k
        hand = fore @ rot('Z', roll) @ rot('Y', spec.wrist * k)
        return [up, fore @ rot('Z', roll * FOREARM), hand]

    def solve(self, pose, place=(0, 0, 0), arms=None, weights=None):
        """Return ({slot: body-space rotation}, hips offset). place = (left, back, heading).

        `arms` with `weights` gives several arm poses to average.
        """
        H, D, u = self.head, {}, self.unit
        D['hips'] = torso(*pose.hips)
        D['chest'] = D['hips'] @ torso(*pose.chest)
        D['head'] = D['chest'] @ torso(*pose.head)
        shift = Vector((pose.shift[0], -pose.shift[1], pose.shift[2])) * u
        # Feet first: if a leg cannot reach its target, the hips come down to meet it.
        ankle, turn = {}, {}
        for s in SIDES:
            f, rest, ball = pose.foot[s], H[f'foot.{s}'], self.ball[s]
            pivot = ball if f.pitch >= 0 else Vector(
                (rest.x, rest.y + (rest.y - ball.y) * .35, ball.z))
            yaw = rot('Z', f.yaw * SIGN[s])
            turn[s] = yaw @ rot('X', f.pitch)
            off = Vector((f.out * SIGN[s], -f.fwd, f.up)) * u
            ankle[s] = rest + yaw @ (pivot - rest) + turn[s] @ (rest - pivot) + off + self.narrow[s]
            if f.orbit:
                around = rot('Z', f.orbit)
                centre = Vector((H['hips'].x, H['hips'].y, 0))
                ankle[s] = centre + around @ (ankle[s] - centre)
                turn[s], yaw = around @ turn[s], around @ yaw
            D[f'foot.{s}'] = turn[s]
            # Toes stay flat while the heel lifts, and straighten as the foot leaves the ground.
            lift = min(max(f.up / .07, 0), 1) if f.pitch > 0 else 1
            toe = yaw @ rot('X', f.pitch * lift * lift * (3 - 2 * lift))
            D[f'toe.{s}'] = rot('Z', f.orbit) @ toe if f.orbit else toe
        drop = 0
        for s in SIDES:
            hip = H['hips'] + shift + D['hips'] @ (H[f'thigh.{s}'] - H['hips'])
            flat = (ankle[s] - hip).to_2d().length
            reach = sum(self.leg[s]) * .998
            top = ankle[s].z + sqrt(max(reach * reach - flat * flat, 0))
            drop = max(drop, hip.z - top)
        shift.z -= drop
        for s in SIDES:
            hip = H['hips'] + shift + D['hips'] @ (H[f'thigh.{s}'] - H['hips'])
            aim = pose.hips[2] * .5 + pose.foot[s].orbit * .7 + SIGN[s] * (pose.foot[s].yaw * .5 + pose.knees)
            knee = rot('Z', aim) @ Vector((0, -1, 0))
            D[f'thigh.{s}'], D[f'shin.{s}'] = two_bone(hip, ankle[s], *self.leg[s], knee, -1)
        pos = {'chest': H['hips'] + shift + D['hips'] @ (H['chest'] - H['hips'])}
        neck = pos['chest'] + D['chest'] @ (H['head'] - H['chest'])
        shoulders = {}
        for s in SIDES:
            D[f'clavicle.{s}'] = D['chest'] @ rot('Y', -pose.shrug[s] * SIGN[s])
            joint = H.get(f'clavicle.{s}', H['chest'])
            C = D[f'clavicle.{s}'] if f'clavicle.{s}' in H else D['chest']
            shoulders[s] = (pos['chest'] + D['chest'] @ (joint - H['chest'])
                            + C @ (H[f'upper_arm.{s}'] - joint))
        joints = {'hips': H['hips'] + shift, 'chest': pos['chest'], 'head': neck}
        for s in SIDES:
            hip = joints[f'thigh.{s}'] = H['hips'] + shift + D['hips'] @ (H[f'thigh.{s}'] - H['hips'])
            joints[f'shin.{s}'] = hip - D[f'thigh.{s}'].col[2] * self.leg[s][0]
        origin = dict(shoulders, chest=(shoulders['L'] + shoulders['R']) / 2, head=neck)
        for s in SIDES:
            tries = [self._arm(a[s], s, D, origin) for a in arms or [pose.arm]]
            for part, turns in zip(('upper_arm', 'forearm', 'hand'), zip(*tries)):
                D[f'{part}.{s}'] = turns[0] if len(turns) == 1 else mean_turn(turns, weights)
        if self.body:
            clear_arms(self.body, D, joints, shoulders, self.arm, pose.curl)
        for slot, c in self.canon.items():
            D[slot] = D[slot] @ c
        D['curl'] = pose.curl
        return self.place(D, shift, place)

    def place(self, D, shift, place):
        """Move and turn the whole character on the ground."""
        left, back, heading = place
        if heading:
            R = rot('Z', heading)
            D = {k: (v if k == 'curl' else R @ v) for k, v in D.items()}
            shift = R @ shift
        return D, shift + Vector((left, back, 0))

    # -- Body-space rotations -> bone channels ---------------------------
    def channels(self, D, shift):
        """{bone: local quaternion}, hips local location."""
        world, out, loc = {}, {}, None
        axes, inv = self.axes, self.inv
        for name, parent, rest, slot, blend, finger in self.steps:
            above = world.get(parent) or Matrix.Identity(3)
            if slot and slot in D:
                d = axes @ D[slot] @ inv
            elif blend:
                a, b, w = blend
                d = axes @ D[a].to_quaternion().slerp(D[b].to_quaternion(), w).to_matrix() @ inv
            elif finger and 'curl' in D:
                s, digit = finger
                bent = D['curl'][s]
                if isinstance(bent, tuple):
                    bent = bent[0 if digit == 'index' else 1]
                bend = Matrix.Rotation(radians(bent), 3, self.curl_axis[s])
                d = above @ axes @ bend @ inv
            else:
                world[name] = above
                continue
            world[name] = d
            out[name] = (rest.transposed() @ above.transposed() @ d @ rest).to_quaternion()
            if slot == 'hips':
                loc = rest.transposed() @ (above.transposed() @ (axes @ shift))
        return out, loc


# -- Writing Actions (Blender 4.3 up to 5.x store F-curves differently) -----
def new_action(rig, name):
    """Empty Action for this rig: (action, F-curve collection, group collection)."""
    action = bpy.data.actions.new(name)
    if hasattr(action, 'slots'):
        slot = action.slots.new('OBJECT', rig.name)
        strip = action.layers.new('Layer').strips.new(type='KEYFRAME')
        bag = strip.channelbag(slot, ensure=True)
        return action, bag.fcurves, bag.groups
    return action, action.fcurves, action.groups


def assign_action(rig, action):
    rig.animation_data_create()
    rig.animation_data.action = action
    slots = getattr(action, 'slots', None)
    if slots and rig.animation_data.action_slot is None:
        slot = next((s for s in slots if s.target_id_type in ('OBJECT', 'UNSPECIFIED')), None)
        if slot:
            rig.animation_data.action_slot = slot


def slopes(frames, values, loop):
    """Change per frame at every key, so that curves run through the keys without a hitch."""
    f, v = np.asarray(frames, float), np.asarray(values, float)
    step = np.diff(v) / np.diff(f)
    gap = np.diff(f)
    mid = (step[:-1] * gap[1:] + step[1:] * gap[:-1]) / (gap[:-1] + gap[1:])
    first, last = step[0], step[-1]
    if loop:            # the end of a loop runs on into its start
        first = last = (step[0] * gap[-1] + step[-1] * gap[0]) / (gap[0] + gap[-1])
    return np.concatenate([[first], mid, [last]])


def write_action(rig, name, frames, samples, hips, linear=False, smooth=None):
    """samples: [(quats, hips location)] per frame, as returned by Skeleton.channels.

    smooth: 'LOOP' or 'ONCE' for generated motions, which get exact handles.
    """
    action, curves, groups = new_action(rig, name)
    for bone in samples[0][0]:
        pb = rig.pose.bones[bone]
        rows, prev = [], None
        for quats, _ in samples:
            q = quats[bone]
            if pb.rotation_mode == 'QUATERNION':
                if prev is not None:
                    q.make_compatible(prev)
                rows.append(tuple(q))
                prev = q
            elif pb.rotation_mode == 'AXIS_ANGLE':
                if prev is not None:
                    q.make_compatible(prev)
                prev = q
                axis, angle = q.to_axis_angle()
                rows.append((angle, *axis))
            else:
                prev = q.to_euler(pb.rotation_mode, prev) if prev else q.to_euler(pb.rotation_mode)
                rows.append(tuple(prev))
        prop = {'QUATERNION': 'rotation_quaternion',
                'AXIS_ANGLE': 'rotation_axis_angle'}.get(pb.rotation_mode, 'rotation_euler')
        tracks = [(prop, rows)]
        if bone == hips:
            tracks.append(('location', [tuple(loc) for _, loc in samples]))
        group = groups.new(bone)
        for prop, rows in tracks:
            path = f'pose.bones["{bpy.utils.escape_identifier(bone)}"].{prop}'
            for i in range(len(rows[0])):
                values = [r[i] for r in rows]
                keys = list(zip(frames, values))
                if max(values) - min(values) < 1e-6:
                    keys = keys[:1]         # constant channel: one key is enough
                if smooth and len(keys) > 2:
                    # A quaternion can come back with the opposite sign: then it is no loop.
                    whole = smooth == 'LOOP' and (prop == 'location' or sum(
                        a * b for a, b in zip(rows[0], rows[-1])) > 0)
                    smooth_keys(curves.new(path, index=i), group, frames, values, whole)
                    continue
                fc = curves.new(path, index=i)
                fc.group = group
                fc.keyframe_points.add(len(keys))
                fc.keyframe_points.foreach_set('co', [x for k in keys for x in k])
                for kp in fc.keyframe_points:
                    kp.interpolation = 'LINEAR' if linear else 'BEZIER'
                    kp.handle_left_type = kp.handle_right_type = 'AUTO_CLAMPED'
                fc.update()
    action.use_frame_range = True
    action.frame_start, action.frame_end = frames[0], frames[-1]
    return action


def smooth_keys(fc, group, frames, values, loop):
    fc.group = group
    n = len(frames)
    f, v = np.asarray(frames, float), np.asarray(values, float)
    slope = slopes(f, v, loop)
    gap = np.diff(f)
    before, after = np.r_[gap[0], gap] / 3, np.r_[gap, gap[-1]] / 3
    points = fc.keyframe_points
    points.add(n)
    kinds = points[0].bl_rna.properties
    bezier = kinds['interpolation'].enum_items['BEZIER'].value
    aligned = kinds['handle_left_type'].enum_items['ALIGNED'].value
    points.foreach_set('interpolation', [bezier] * n)
    points.foreach_set('handle_left_type', [aligned] * n)
    points.foreach_set('handle_right_type', [aligned] * n)
    points.foreach_set('co', np.column_stack([f, v]).ravel())
    points.foreach_set('handle_left', np.column_stack([f - before, v - slope * before]).ravel())
    points.foreach_set('handle_right', np.column_stack([f + after, v + slope * after]).ravel())


def rest_passive_bones(rig, skeleton):
    """Clear leftover offsets on in-between bones (root, twist bones) and on scale."""
    for n in skeleton.passive:
        rig.pose.bones[n].matrix_basis = Matrix.Identity(4)
    for n in skeleton.keyed:
        rig.pose.bones[n].scale = (1, 1, 1)
        rig.pose.bones[n].location = (0, 0, 0)
