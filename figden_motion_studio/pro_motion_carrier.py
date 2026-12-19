"""Independent sampled rigid trajectory; does not reparent character objects."""
import bpy
import math
from mathutils import Matrix
from bpy_extras.anim_utils import action_get_channelbag_for_slot

def create_carrier(context, samples):
    samples = list(samples)
    if not samples or len(samples)>10000:
        raise ValueError("Invalid sample count")
    previous = None
    for frame, matrix in samples:
        if not math.isfinite(frame) or (previous is not None and frame<=previous):
            raise ValueError("Invalid frame order")
        previous = frame
        if any(not math.isfinite(v) for row in matrix for v in row):
            raise ValueError("Non-finite transform")
        loc, rot, scale = matrix.decompose()
        rigid = Matrix.Translation(loc) @ rot.to_matrix().to_4x4()
        if max(abs(matrix[i][j]-rigid[i][j]) for i in range(4) for j in range(4))>1e-5:
            raise ValueError("Only rigid root motion is supported")
    carrier = bpy.data.objects.new("FIGDEN Root Motion Carrier", None)
    try:
        context.scene.collection.objects.link(carrier)
        carrier["figden_root_carrier"] = True
        carrier.empty_display_type = "ARROWS"
        carrier.hide_render = True
        carrier.rotation_mode = "QUATERNION"
        previous = None
        for frame, matrix in samples:
            loc, rot, _ = matrix.decompose()
            if previous is not None and rot.dot(previous)<0:
                rot.negate()
            previous = rot.copy()
            carrier.location = loc
            carrier.rotation_quaternion = rot
            for channel in ("location","rotation_quaternion"):
                if not carrier.keyframe_insert(data_path=channel,frame=frame):
                    raise RuntimeError("Carrier keyframe failed")
        ad = carrier.animation_data
        bag = action_get_channelbag_for_slot(ad.action,ad.action_slot)
        for fc in bag.fcurves:
            for key in fc.keyframe_points:
                key.interpolation = "LINEAR"
        context.scene.frame_set(context.scene.frame_current,subframe=context.scene.frame_subframe)
        return carrier
    except Exception:
        remove_carrier(carrier)
        raise

def remove_carrier(carrier):
    if not carrier.get("figden_root_carrier") or carrier.children:
        raise ValueError("Expected independent FIGDEN root carrier")
    ad = carrier.animation_data
    action = ad.action if ad else None
    bpy.data.objects.remove(carrier,do_unlink=True)
    if action is not None and action.users==0:
        bpy.data.actions.remove(action)
