# SPDX-License-Identifier: GPL-3.0-or-later
"""Copy motion capture (BVH, FBX, or any rig in the scene) onto the character."""
import os
import bpy
from .solver import Skeleton, assign_action, rest_passive_bones, write_action


def source_range(rig):
    ad = rig.animation_data
    if ad and ad.action:
        a, b = ad.action.frame_range
        return round(a), round(b)
    strips = [s for t in ad.nla_tracks for s in t.strips] if ad else []
    if strips:
        return round(min(s.frame_start for s in strips)), round(max(s.frame_end for s in strips))
    raise ValueError('The source rig has no animation')


def retarget(context, source, target, start=1, step=1, in_place=False):
    """Bake source's animation onto target as a new Action."""
    if source == target:
        raise ValueError('Source and character are the same rig')
    try:
        src = Skeleton(source)
    except ValueError as exc:
        raise ValueError(f'Source rig: {exc}') from exc
    dst = Skeleton(target)
    first, last = source_range(source)
    marks = sorted({*range(first, last + 1, max(1, step)), last})
    scale = dst.unit / src.unit
    rest = {s: source.data.bones[n].matrix_local.to_3x3().normalized().transposed()
            for s, n in src.map.items()}
    names = src.map
    scene, now = context.scene, context.scene.frame_current
    samples, origin = [], None
    wm = context.window_manager
    wm.progress_begin(0, len(marks))
    try:
        for i, frame in enumerate(marks):
            scene.frame_set(frame)
            D = {}
            for slot, bone in names.items():
                m = source.pose.bones[bone].matrix.to_3x3().normalized()
                d = src.inv @ (m @ rest[slot]) @ src.axes
                if slot in src.canon:       # allow for T-pose versus A-pose rest shapes
                    d = d @ src.canon[slot].transposed() @ dst.canon[slot]
                D[slot] = d
            for s in 'LR':                  # parts only the target has follow their parent
                D.setdefault(f'clavicle.{s}', D['chest'])
                D.setdefault(f'toe.{s}', D[f'foot.{s}'])
            pos = src.inv @ source.pose.bones[names['hips']].head
            shift = (pos - src.head['hips']) * scale
            if origin is None:
                origin = shift.copy()
            # Start where the character stands; keep height changes exactly.
            shift.x, shift.y = ((0, 0) if in_place else
                                (shift.x - origin.x, shift.y - origin.y))
            samples.append(dst.channels(D, shift))
            wm.progress_update(i)
    finally:
        wm.progress_end()
        scene.frame_set(now)
    rest_passive_bones(target, dst)
    label = source.animation_data.action.name if source.animation_data.action else source.name
    action = write_action(target, f'FIGDEN {label}', [start + m - first for m in marks],
                          samples, dst.map['hips'], linear=step == 1)
    assign_action(target, action)
    return action


def import_file(context, path):
    """Import a .bvh or .fbx and return (animated armature, every new data-block)."""
    ext = os.path.splitext(path)[1].lower()
    before = set(bpy.data.objects)
    actions = set(bpy.data.actions)
    try:
        if ext == '.bvh':
            bpy.ops.import_anim.bvh(filepath=path, use_fps_scale=True, update_scene_fps=False,
                                    update_scene_duration=False)
        elif ext == '.fbx':
            try:
                bpy.ops.import_scene.fbx(filepath=path)
            except AttributeError:
                bpy.ops.wm.fbx_import(filepath=path)
        else:
            raise ValueError('Choose a .bvh or .fbx file')
    except AttributeError as exc:
        raise ValueError(f'Enable Blender\'s {ext[1:].upper()} importer in '
                         'Preferences > Add-ons') from exc
    new = [o for o in bpy.data.objects if o not in before]
    rigs = [o for o in new if o.type == 'ARMATURE' and o.animation_data]
    if not rigs:
        cleanup(new, [a for a in bpy.data.actions if a not in actions])
        raise ValueError('No animated skeleton found in that file')
    return rigs[0], new, [a for a in bpy.data.actions if a not in actions]


def cleanup(objects, actions):
    for o in objects:
        data = o.data
        bpy.data.objects.remove(o)
        if data and data.users == 0:
            bpy.data.batch_remove([data])
    for a in actions:
        if a.users == 0 or (a.users == 1 and a.use_fake_user):
            bpy.data.actions.remove(a)
