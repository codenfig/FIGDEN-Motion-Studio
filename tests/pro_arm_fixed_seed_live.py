"""Disposable V4.6 arm snap diagnostic; never saves."""
import bpy, sys, math, hashlib, importlib
from pathlib import Path
from mathutils import Matrix
repo = Path(__file__).resolve().parents[1]
sys.path.insert(0,str(repo))
import figden_motion_studio
figden_motion_studio.__path__.insert(0,str(repo/"figden_motion_studio"))
from figden_motion_studio.pro_safe_snap import safe_snap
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
for i,l in enumerate(limbs):
    if l["type"]!="arm":
        continue
    prop=rig.pose.bones[l["prop_bone"]]
    fk=rig.pose.bones[l["fk"][1]]
    ik=rig.pose.bones[l["ik"][1]]
    c=next(c for c in ik.constraints if c.type=="IK")
    iterations=c.iterations
    for axis,angle in [("X",0)]+[(a,d) for a in "XYZ" for d in (-60,-30,-15,15,30,60)]:
        try:
            restore()
            c.iterations=500
            prop["ik_fk"]=0.0
            fk.matrix_basis=saved[fk.name] @ Matrix.Rotation(math.radians(angle),4,axis)
            before=snapshot()
            if angle and axis!="Y":
                ik.matrix_basis=saved[ik.name] @ Matrix.Rotation(math.radians(-30),4,"X")
            assert error(before,snapshot())<=1e-5
            forward=safe_snap(bpy.context,rig,human,i,True,.001)
            reverse=None
            roundtrip=None
            if forward["accepted"]:
                assert prop["ik_fk"]==1.0
                reverse=safe_snap(bpy.context,rig,human,i,False,.001)
                if reverse["accepted"]:
                    assert prop["ik_fk"]==0.0
                    roundtrip=error(before,snapshot())
            else:
                assert prop["ik_fk"]==0.0
                assert error(before,snapshot())<=1e-5
            row=(l["side"],axis,angle,forward,reverse,roundtrip)
            results.append(row)
            print("FIXED SEED CASE",row,flush=True)
        finally:
            c.iterations=iterations
            restore()
            assert error(baseline,snapshot())<=1e-5
assert len(results)==38
assert hashlib.sha256(path.read_bytes()).hexdigest()==digest
accepted=[(s,a,d) for s,a,d,f,r,e in results if f["accepted"] and r and r["accepted"] and e<=.002]
print("ACCEPTED ROUNDTRIPS",accepted)
print("ROUNDTRIP COUNT",len(accepted),"/ 38")
print("CHARACTER FILE UNCHANGED")
print("FIGDEN FIXED SEED EXPERIMENT COMPLETED")
