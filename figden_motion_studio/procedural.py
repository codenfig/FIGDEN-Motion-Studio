"""Blender 4.5 procedural motion presets."""
import bpy
import math
from bpy_extras.anim_utils import action_get_channelbag_for_slot

def head_turn(scene, rig, duration=4.0, intensity=0.7, loop=True, axis='Y'):
    if rig.type != 'ARMATURE' or 'head' not in rig.pose.bones:
        raise ValueError('Select an armature with a head bone')
    if duration <= 0 or not 0 <= intensity <= 1 or axis not in 'XYZ':
        raise ValueError('Invalid motion settings')
    if rig.data.pose_position != 'POSE':
        raise ValueError('Switch armature from Rest Position to Pose Position')
    head = rig.pose.bones['head']
    fps = scene.render.fps / scene.render.fps_base
    span = max(4, round(duration * fps))
    ad = rig.animation_data_create()
    if ad.use_tweak_mode:
        raise ValueError('Exit NLA tweak mode first')
    old = ad.action
    old_slot = ad.action_slot
    old_mode = head.rotation_mode
    old_basis = head.matrix_basis.copy()
    if old:
        old.use_fake_user = True
    action = bpy.data.actions.new('FIGDEN Head Turn')
    action.use_fake_user = True
    try:
        ad.action = action
        head.rotation_mode = 'XYZ'
        base = head.rotation_euler.copy()
        for fraction, sign in [(0,0),(.25,1),(.5,0),(.75,-1),(1,0)]:
            head.rotation_euler = base.copy()
            head.rotation_euler['XYZ'.index(axis)] += math.radians(35)*intensity*sign
            if not head.keyframe_insert('rotation_euler', frame=1+round(span*fraction), group='Head'):
                raise RuntimeError('Could not insert head keyframe')
        bag = action_get_channelbag_for_slot(action, ad.action_slot)
        if bag is None:
            raise RuntimeError('Action channel bag not found')
        for curve in bag.fcurves:
            for key in curve.keyframe_points:
                key.interpolation = 'BEZIER'
                key.handle_left_type = key.handle_right_type = 'AUTO_CLAMPED'
            if loop:
                curve.modifiers.new('CYCLES')
        scene.frame_start = 1
        scene.frame_end = span if loop else span+1
        scene.frame_set(1)
        return action
    except Exception:
        ad.action = old
        if old and old_slot:
            ad.action_slot = old_slot
        head.rotation_mode = old_mode
        head.matrix_basis = old_basis
        bpy.data.actions.remove(action)
        raise
