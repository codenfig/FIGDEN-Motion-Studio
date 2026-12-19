"""Read-only V4.6 static IK/FK regression."""
import bpy
import sys
import math
import hashlib
import importlib
from pathlib import Path
from mathutils import Matrix

repo = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(repo))
import figden_motion_studio
figden_motion_studio.__path__.insert(0, str(repo / "figden_motion_studio"))
from figden_motion_studio.pro_safe_snap import safe_snap

path = Path(bpy.data.filepath)
digest = hashlib.sha256(path.read_bytes()).hexdigest()
scene = bpy.context.scene
assert scene["FIGDEN_VERSION"] == "4.6"
human = bpy.data.objects["Human"]
source = bpy.data.objects["Human.rig"]
rig = bpy.data.objects[scene["FIGDEN_CONTROL_RIG"]]
if bpy.context.object and bpy.context.object.mode != "OBJECT":
    bpy.ops.object.mode_set(mode="OBJECT")
bpy.ops.object.select_all(action="DESELECT")
rig.hide_set(False)
source.hide_set(True)
rig.select_set(True)
bpy.context.view_layer.objects.active = rig
bpy.ops.object.mode_set(mode="POSE")
scene.tool_settings.use_keyframe_insert_auto = False
utils = importlib.import_module("bl_ext.user_default.rigger.utils")
limbs = utils.get_meta(rig)["limbs"]
saved = {b.name:b.matrix_basis.copy() for b in rig.pose.bones}
modes = {l["prop_bone"]:rig.pose.bones[l["prop_bone"]]["ik_fk"] for l in limbs}
assert set(modes) == {"foot_ik.L","foot_ik.R","hand_ik.L","hand_ik.R"}

def snapshot():
    rig.update_tag()
    source.update_tag()
    bpy.context.view_layer.update()
    obj = human.evaluated_get(bpy.context.evaluated_depsgraph_get())
    mesh = obj.to_mesh()
    try:
        pts = [obj.matrix_world @ v.co for v in mesh.vertices]
        assert len(pts) == 13380
        assert all(math.isfinite(x) for p in pts for x in p)
        return pts
    finally:
        obj.to_mesh_clear()

def error(a,b):
    assert len(a)==len(b)
    return max((x-y).length for x,y in zip(a,b))

def restore():
    for n,m in saved.items():
        rig.pose.bones[n].matrix_basis = m
    for n,v in modes.items():
        rig.pose.bones[n]["ik_fk"] = v

baseline = snapshot()
passed = 0
failed = []
for i, limb in enumerate(limbs):
    name = limb["prop_bone"]
    prop = rig.pose.bones[name]
    leg = name.startswith("foot_ik")
    joint = ("shin_fk" if leg else "forearm_fk") + name[-2:]
    try:
        restore()
        prop["ik_fk"] = 0.0
        rig.pose.bones[joint].matrix_basis = saved[joint] @ Matrix.Rotation(math.radians(-30 if leg else 30),4,"X")
        posed = snapshot()
        for target in (True,False):
            before = snapshot()
            result = safe_snap(bpy.context,rig,human,i,target,tolerance=.001)
            print(name,"TO IK" if target else "TO FK",result)
            if not result["accepted"]:
                assert prop["ik_fk"] == float(not target)
                assert error(before,snapshot()) <= 1e-5
                failed.append((name,target))
                break
            assert prop["ik_fk"] == float(target)
            passed += 1
        else:
            assert error(posed,snapshot()) <= .002
    finally:
        restore()
        restored = error(baseline,snapshot())
        print("RESTORE ERROR",restored)
        assert restored <= 1e-5
assert hashlib.sha256(path.read_bytes()).hexdigest() == digest
print("PASSED SWITCHES:",passed)
print("FAILED SWITCHES:",failed)
print("CHARACTER FILE UNCHANGED")
assert passed == 8 and not failed
print("FIGDEN V4.6 SAFE SNAP PASSED")
