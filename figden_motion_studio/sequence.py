"""Bake consecutive MPFB presets into one Action."""
import bpy
import math
from mathutils import Quaternion, Vector
from bpy_extras.anim_utils import action_get_channelbag_for_slot
from .procedural import PRESETS, MOTION_ITEMS

def generate_sequence(scene, rig, clips, intensity=.7, transition=.25):
    if rig.type != 'ARMATURE' or rig.data.pose_position != 'POSE':
        raise ValueError('Select an armature in Pose Position')
    if not clips or not 0 <= intensity <= 1 or transition < 0:
        raise ValueError('Invalid sequence settings')
    fps = scene.render.fps / scene.render.fps_base
    prepared = []
    for preset, seconds in clips:
        if not math.isfinite(seconds) or seconds <= 0:
            raise ValueError('Invalid clip duration')
        tracks = [('head','Y',(0,35,0,-35,0))] if preset == 'HEAD_TURN' else PRESETS[preset][1]
        prepared.append((tracks,max(4,round(seconds*fps))))
    names = sorted({name for tracks,_ in prepared for name,_,_ in tracks})
    missing = [name for name in names if name not in rig.pose.bones]
    if missing:
        raise ValueError('Missing bones: '+', '.join(missing))
    ad = rig.animation_data_create()
    if ad.use_tweak_mode or any(not t.mute for t in ad.nla_tracks):
        raise ValueError('Exit tweak mode and mute existing NLA tracks first')
    old, slot = ad.action, ad.action_slot
    saved = {n:(rig.pose.bones[n].rotation_mode,rig.pose.bones[n].matrix_basis.copy()) for n in names}
    # Keep existing rotation modes so older actions remain usable.
    if any(mode == 'AXIS_ANGLE' for mode,_ in saved.values()):
        raise ValueError('Axis-angle bones are not supported by this sequencer')
    timeline = scene.frame_start,scene.frame_end,scene.frame_current
    if old:
        old.use_fake_user = True
    action = bpy.data.actions.new('FIGDEN Performance Sequence')
    action.use_fake_user = True
    axes = {'X':Vector((1,0,0)), 'Y':Vector((0,1,0)), 'Z':Vector((0,0,1))}
    try:
        ad.action = action
        frame = 1
        for tracks,span in prepared:
            offsets = {n:(axis,angles) for n,axis,angles in tracks}
            for i in range(5):
                at = frame+round(span*i/4)
                for n in names:
                    bone = rig.pose.bones[n]
                    axis,angles = offsets.get(n,('X',(0,0,0,0,0)))
                    q = Quaternion(axes[axis],math.radians(angles[i])*intensity)
                    if bone.rotation_mode == 'QUATERNION':
                        bone.rotation_quaternion = q
                        path = 'rotation_quaternion'
                    else:
                        bone.rotation_euler = q.to_euler(bone.rotation_mode)
                        path = 'rotation_euler'
                    if not bone.keyframe_insert(path,frame=at,group=n):
                        raise RuntimeError('Keyframe failed: '+n)
            frame += span+max(1,round(transition*fps))
        bag = action_get_channelbag_for_slot(action,ad.action_slot)
        if bag is None:
            raise RuntimeError('Missing action channels')
        for curve in bag.fcurves:
            for key in curve.keyframe_points:
                key.interpolation = 'BEZIER'
                key.handle_left_type = key.handle_right_type = 'AUTO_CLAMPED'
        scene.frame_start = 1
        scene.frame_end = frame-max(1,round(transition*fps))
        scene.frame_set(1)
        return action
    except Exception:
        ad.action = old
        if old and slot:
            ad.action_slot = slot
        for n,(mode,basis) in saved.items():
            rig.pose.bones[n].rotation_mode = mode
            rig.pose.bones[n].matrix_basis = basis
        bpy.data.actions.remove(action)
        scene.frame_start,scene.frame_end = timeline[:2]
        scene.frame_set(timeline[2])
        raise

def all_motions(scene, rig, duration=4, intensity=.7, transition=.25):
    return generate_sequence(scene,rig,[(item[0],duration) for item in MOTION_ITEMS],intensity,transition)
