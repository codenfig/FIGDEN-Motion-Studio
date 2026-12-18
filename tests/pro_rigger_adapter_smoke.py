"""Synthetic Blender smoke test for read-only Rigger inspection."""
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import bpy
from figden_motion_studio.pro_rigger_adapter import CONTROLS, SWITCHES, inspect_rig

data = bpy.data.armatures.new("Synthetic Rigger")
rig = bpy.data.objects.new("Synthetic Rigger", data)
bpy.context.collection.objects.link(rig)
bpy.context.view_layer.objects.active = rig
rig.select_set(True)
bpy.ops.object.mode_set(mode="EDIT")
for name in CONTROLS.values():
    b = data.edit_bones.new(name)
    b.head = (0, 0, 0)
    b.tail = (0, 0, 1)
    b.use_deform = False
bpy.ops.object.mode_set(mode="OBJECT")
assert inspect_rig(rig) is None
for limb, name in SWITCHES.items():
    rig.pose.bones[name]["ik_fk"] = 0.0 if limb.startswith("hand") else 1.0
action = bpy.data.actions.new("Preserve")
rig.animation_data_create().action = action
before = {b.name: b.matrix_basis.copy() for b in rig.pose.bones}
report = inspect_rig(rig)
assert report["limbs"]["hand.L"]["mode"] == "FK"
assert report["limbs"]["foot.R"]["mode"] == "IK"
assert not report["root_motion_verified"]
assert not report["snapping_verified"]
assert rig.animation_data.action == action
assert all(b.matrix_basis == before[b.name] for b in rig.pose.bones)
rig.pose.bones["hand_ik.L"]["ik_fk"] = 0.5
assert inspect_rig(rig)["limbs"]["hand.L"]["mode"] == "BLEND"
rig.pose.bones["hand_ik.L"]["ik_fk"] = 2.0
assert inspect_rig(rig) is None
rig.pose.bones["hand_ik.L"]["ik_fk"] = 0.0
data.bones["head"].use_deform = True
assert inspect_rig(rig) is None
assert inspect_rig(None) is None
print("RIGGER ADAPTER SMOKE PASSED")
