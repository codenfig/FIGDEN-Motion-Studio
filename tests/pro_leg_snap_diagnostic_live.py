"""Disposable V4.6 arm snap diagnostic; never saves."""
import bpy, sys, math, hashlib, importlib
from pathlib import Path
from mathutils import Matrix
repo = Path(__file__).resolve().parents[1]
sys.path.insert(0,str(repo))
import figden_motion_studio
figden_motion_studio.__path__.insert(0,str(repo/"figden_motion_studio"))
from figden_motion_studio.pro_arm_snap import snap_with_arm_fallback as safe_snap
path = Path(bpy.data.filepath)
digest = hashlib.sha256(path.read_bytes()).hexdigest()
scene = bpy.context.scene
assert scene["FIGDEN_VERSION"] == "4.6"
rig = bpy.data.objects[scene["FIGDEN_CONTROL_RIG"]]
source = bpy.data.objects["Human.rig"]
human = bpy.data.objects["Human"]
if bpy.context.object and bpy.context.object.mode != "OBJECT":
    bpy.ops.object.mode_set(mode="OBJECT")
bpy.ops.object.select_all(action="DESELECT")
rig.hide_set(False)
source.hide_set(True)
rig.select_set(True)
bpy.context.view_layer.objects.active = rig
bpy.ops.object.mode_set(mode="POSE")
scene.tool_settings.use_keyframe_insert_auto = False
limbs = importlib.import_module("bl_ext.user_default.rigger.utils").get_meta(rig)["limbs"]
saved = {b.name:b.matrix_basis.copy() for b in rig.pose.bones}
modes = {l["prop_bone"]:rig.pose.bones[l["prop_bone"]]["ik_fk"] for l in limbs}
def snapshot():
    rig.update_tag()
    source.update_tag()
    bpy.context.view_layer.update()
    obj = human.evaluated_get(bpy.context.evaluated_depsgraph_get())
    mesh = obj.to_mesh()
    try:
        pts = [obj.matrix_world @ v.co for v in mesh.vertices]
        assert len(pts)==13380 and all(math.isfinite(x) for p in pts for x in p)
        return pts
    finally:
        obj.to_mesh_clear()
def error(a,b):
    return max((x-y).length for x,y in zip(a,b))
def restore():
    for n,m in saved.items():
        rig.pose.bones[n].matrix_basis = m
    for n,v in modes.items():
        rig.pose.bones[n]["ik_fk"] = v
baseline = snapshot()
results=[]
for side in ("R","L","R"):
    for i,l in enumerate(limbs):
        if l["type"]!="leg" or l["side"]!=side:
            continue
        for angle in (-15,-30,-60):
            try:
                restore()
                rig.pose.bones[l["prop_bone"]]["ik_fk"]=0.0
                joint=rig.pose.bones[l["fk"][1]]
                joint.matrix_basis=saved[joint.name] @ Matrix.Rotation(math.radians(angle),4,"X")
                snapshot()
                for direction in (True,False):
                    before=snapshot()
                    mode=rig.pose.bones[l["prop_bone"]]["ik_fk"]
                    result=safe_snap(bpy.context,rig,human,i,direction,.001)
                    displacement=error(before,snapshot())
                    results.append(result["accepted"])
                    print("LEG DIAGNOSTIC",side,angle,"TO IK" if direction else "TO FK",result,"ACTUAL",displacement,flush=True)
                    if not result["accepted"]:
                        assert rig.pose.bones[l["prop_bone"]]["ik_fk"]==mode
                        assert displacement<=1e-5
                        break
                    assert displacement<.001
                    assert rig.pose.bones[l["prop_bone"]]["ik_fk"]==float(direction)
            finally:
                restore()
                assert error(baseline,snapshot())<=1e-5
assert hashlib.sha256(path.read_bytes()).hexdigest()==digest
print("LEG DIAGNOSTIC ACCEPTED",sum(results),"/",len(results))
print("CHARACTER FILE UNCHANGED")
print("FIGDEN LEG DIAGNOSTIC COMPLETED")
