"""Bake supported pose transform F-curves into an independent Action."""
import math
import bpy
from bpy_extras.anim_utils import action_get_channelbag_for_slot
from .pro_actions import _animation

def bake_action(scene, rig, frames):
    ad = _animation(scene, rig)
    original, slot = ad.action, ad.action_slot
    if original is None or slot is None or len(original.slots)!=1:
        raise ValueError("Single-slot Action required")
    if len(original.layers)!=1 or len(original.layers[0].strips)!=1:
        raise ValueError("Single-layer single-strip Action required")
    frames = tuple(float(f) for f in frames)
    if not 2<=len(frames)<=10000 or any(not math.isfinite(f) or abs(f)>100000 for f in frames):
        raise ValueError("Invalid sample range")
    if any(b<=a for a,b in zip(frames,frames[1:])):
        raise ValueError("Frames must increase")
    bag = action_get_channelbag_for_slot(original,slot)
    if not bag or not bag.fcurves or len(bag.fcurves)*len(frames)>2000000:
        raise ValueError("Missing channels or sample budget exceeded")
    allowed = {b.path_from_id(c) for b in rig.pose.bones for c in
               ("location","rotation_euler","rotation_quaternion","rotation_axis_angle","scale")}
    driven = {(f.data_path,f.array_index) for f in ad.drivers}
    values = {}
    for fc in bag.fcurves:
        key = fc.data_path,fc.array_index
        if fc.data_path not in allowed or key in driven or fc.mute or fc.modifiers or fc.sampled_points or not fc.keyframe_points:
            raise ValueError("Unsupported animation channel: "+fc.data_path)
        if key in values:
            raise ValueError("Duplicate animation channel")
        if any(k.interpolation not in {"LINEAR","BEZIER"} for k in fc.keyframe_points):
            raise ValueError("Unsupported interpolation")
        ys = [fc.evaluate(f) for f in frames]
        if not all(math.isfinite(y) for y in ys):
            raise ValueError("Non-finite animation sample")
        values[key] = ys
    working = original.copy()
    try:
        working.name = original.name + " | Dense Bake"
        working.use_fake_user = False
        target = action_get_channelbag_for_slot(working,working.slots[0])
        for fc in target.fcurves:
            ys = values[(fc.data_path,fc.array_index)]
            fc.keyframe_points.clear()
            fc.keyframe_points.add(len(frames))
            fc.keyframe_points.foreach_set("co",[v for pair in zip(frames,ys) for v in pair])
            for k in fc.keyframe_points:
                k.interpolation = "LINEAR"
            fc.update()
        return working
    except Exception:
        if working.users==0:
            bpy.data.actions.remove(working)
        raise
