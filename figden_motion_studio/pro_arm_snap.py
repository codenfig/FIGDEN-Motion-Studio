"""Experimental V4.6 static arm snapping fallback; no UI or keyframes."""
import importlib
import math
from mathutils import Matrix
from .pro_safe_snap import safe_snap

def snap_with_arm_fallback(context, rig, mesh, limb_index, to_ik, tolerance=0.001):
    native = safe_snap(context, rig, mesh, limb_index, to_ik, tolerance)
    if native["accepted"] or not to_ik:
        return native
    if context.scene.get("FIGDEN_VERSION") != "4.6" or context.scene.get("FIGDEN_CONTROL_RIG") != rig.name or len(rig.data.bones) != 594:
        return native
    limbs = importlib.import_module("bl_ext.user_default.rigger.utils").get_meta(rig)["limbs"]
    limb = limbs[limb_index]
    if limb["type"] != "arm":
        return native
    joint = rig.pose.bones[limb["ik"][1]]
    constraints = [c for c in joint.constraints if c.type == "IK"]
    if len(constraints) != 1:
        return native
    constraint = constraints[0]
    iterations = constraint.iterations
    pose = {b.name:b.matrix_basis.copy() for b in rig.pose.bones}
    modes = {l["prop_bone"]:rig.pose.bones[l["prop_bone"]]["ik_fk"] for l in limbs}
    def snapshot():
        rig.update_tag()
        context.view_layer.update()
        obj = mesh.evaluated_get(context.evaluated_depsgraph_get())
        data = obj.to_mesh()
        try:
            return [obj.matrix_world @ v.co for v in data.vertices]
        finally:
            obj.to_mesh_clear()
    def error(a,b):
        if not a or len(a)!=len(b):
            return math.inf
        values=[(x-y).length for x,y in zip(a,b)]
        return max(values) if all(map(math.isfinite,values)) else math.inf
    before=snapshot()
    accepted=False
    try:
        constraint.iterations=500
        joint.matrix_basis=Matrix.Rotation(math.radians(-30),4,"X")
        if error(before,snapshot())>1e-5:
            return native
        result=safe_snap(context,rig,mesh,limb_index,True,tolerance)
        constraint.iterations=iterations
        displacement=error(before,snapshot())
        accepted=result["accepted"] and displacement<tolerance
        return {"accepted":accepted,"max_error":displacement}
    finally:
        constraint.iterations=iterations
        if not accepted:
            for n,m in pose.items():
                rig.pose.bones[n].matrix_basis=m
            for n,v in modes.items():
                rig.pose.bones[n]["ik_fk"]=v
            if error(before,snapshot())>1e-5:
                raise RuntimeError("Arm fallback rollback failed")
