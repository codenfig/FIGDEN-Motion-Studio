"""Experimental, unanimated Rigger snapping transaction.

No registration, keyframe writes, or external add-on installation.
Use only on a disposable character until runtime validation is complete.
"""
import math
import importlib
from .pro_rigger_adapter import inspect_rig


def safe_snap(context, rig, mesh, limb_index, to_ik, tolerance=0.001):
    import bpy
    if not math.isfinite(tolerance) or tolerance <= 0:
        raise ValueError("Invalid tolerance")
    if context.object != rig or context.mode != "POSE":
        raise ValueError("Active control rig in Pose Mode required")
    if inspect_rig(rig) is None or mesh.type != "MESH":
        raise ValueError("Unsupported character")
    source = mesh.find_armature()
    if source is None or not any(
        getattr(c, "target", None) == rig
        for b in source.pose.bones for c in b.constraints
    ):
        raise ValueError("Mesh is not linked to the control rig")
    if any(o.animation_data and (
        o.animation_data.action or len(o.animation_data.nla_tracks)
    ) for o in context.scene.objects):
        raise ValueError("Animated scenes are not supported")
    utils = importlib.import_module("bl_ext.user_default.rigger.utils")
    limbs = utils.get_meta(rig)["limbs"]
    if type(limb_index) is not int or not 0 <= limb_index < len(limbs):
        raise ValueError("Invalid limb index")
    if type(to_ik) is not bool:
        raise ValueError("Expected boolean target mode")
    prop = rig.pose.bones[limbs[limb_index]["prop_bone"]]
    target = float(to_ik)
    if prop["ik_fk"] != 1.0 - target:
        raise ValueError("Expected opposite endpoint mode")
    op = bpy.ops.rigger.snap_ik_to_fk if to_ik else bpy.ops.rigger.snap_fk_to_ik
    if not op.poll():
        raise ValueError("Rigger operator unavailable")

    def update():
        rig.update_tag()
        context.view_layer.update()

    def snapshot():
        update()
        obj = mesh.evaluated_get(context.evaluated_depsgraph_get())
        data = obj.to_mesh()
        try:
            return [obj.matrix_world @ v.co for v in data.vertices]
        finally:
            obj.to_mesh_clear()

    def error(a, b):
        if not a or len(a) != len(b):
            return math.inf
        values = [(x-y).length for x,y in zip(a,b)]
        return max(values) if all(map(math.isfinite, values)) else math.inf

    pose = {b.name: b.matrix_basis.copy() for b in rig.pose.bones}
    modes = {l["prop_bone"]: rig.pose.bones[l["prop_bone"]]["ik_fk"]
             for l in limbs}
    settings = context.scene.tool_settings
    auto = settings.use_keyframe_insert_auto
    before = snapshot()
    accepted = False
    displacement = math.inf
    try:
        settings.use_keyframe_insert_auto = False
        result = op(limb=limb_index)
        displacement = error(before, snapshot())
        accepted = ("FINISHED" in result and prop["ik_fk"] == target
                    and displacement < tolerance)
    finally:
        try:
            if not accepted:
                for name, matrix in pose.items():
                    rig.pose.bones[name].matrix_basis = matrix
                for name, value in modes.items():
                    rig.pose.bones[name]["ik_fk"] = value
                if error(before, snapshot()) > 0.00001:
                    raise RuntimeError("Rollback verification failed")
        finally:
            settings.use_keyframe_insert_auto = auto
    return {"accepted": accepted, "max_error": displacement}
