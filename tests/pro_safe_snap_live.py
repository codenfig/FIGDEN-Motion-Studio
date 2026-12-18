"""Live smoke test: run in the disposable one-click character GUI console."""
import bpy
import math
from mathutils import Matrix
from figden_motion_studio.pro_safe_snap import safe_snap

rig = bpy.data.objects["Human.rig_rig"]
mesh = bpy.data.objects["Human"]
assert bpy.context.object == rig and bpy.context.mode == "POSE"
pbs = rig.pose.bones
pose = {b.name: b.matrix_basis.copy() for b in pbs}
names = ["foot_ik.L", "foot_ik.R", "hand_ik.L", "hand_ik.R"]
modes = {n: pbs[n]["ik_fk"] for n in names}
auto = bpy.context.scene.tool_settings.use_keyframe_insert_auto
actions = set(bpy.data.actions.keys())

def restore():
    for n, m in pose.items():
        pbs[n].matrix_basis = m
    for n, v in modes.items():
        pbs[n]["ik_fk"] = v
    rig.update_tag()
    bpy.context.view_layer.update()

try:
    for i, side in enumerate(("L", "R")):
        for degrees in (-30, 30):
            restore()
            prop = pbs["foot_ik." + side]
            prop["ik_fk"] = 0.0
            shin = pbs["shin_fk." + side]
            shin.matrix_basis = shin.matrix_basis @ Matrix.Rotation(
                math.radians(degrees), 4, "X")
            rig.update_tag()
            bpy.context.view_layer.update()
            result = safe_snap(bpy.context, rig, mesh, i, True)
            expected = degrees < 0
            print(side, degrees, result)
            assert result["accepted"] == expected
            assert prop["ik_fk"] == float(expected)
            assert bpy.context.scene.tool_settings.use_keyframe_insert_auto == auto
            assert set(bpy.data.actions.keys()) == actions
finally:
    restore()
print("LIVE SAFE SNAP ACCEPTANCE AND REJECTION PASSED")
