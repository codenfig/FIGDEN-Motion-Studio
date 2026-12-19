"""Test native snapping with partitioned anatomical collections; never saves."""
import bpy, sys, math, hashlib, importlib
from pathlib import Path
from mathutils import Matrix
repo = Path(__file__).resolve().parents[1]
sys.path.insert(0,str(repo))
import figden_motion_studio
figden_motion_studio.__path__.insert(0,str(repo/"figden_motion_studio"))
assert Path(figden_motion_studio.__file__).resolve()==repo/"figden_motion_studio/__init__.py"
assert len([c for c in figden_motion_studio.CLASSES if issubclass(c,bpy.types.Operator)])==118
def safe_snap(context,rig,mesh,i,direction,tolerance):
    prior=snapshot()
    result=bpy.ops.figden.pro_snap(limb=limbs[i]["prop_bone"],to_ik=direction)
    return {"accepted":result=={"FINISHED"},"max_error":error(prior,snapshot())}
from figden_motion_studio import pro_visibility as visibility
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
native_drivers=sorted((f.data_path,f.array_index,f.driver.expression) for f in rig.animation_data.drivers)
assert len(native_drivers)==74
from figden_motion_studio.pro_physics import VIS_KEY
def visibility_state():
    return ({c.name:(c.is_visible,c.is_solo,sorted(b.name for b in c.bones)) for c in rig.data.collections_all},
            {b.name:b.hide for b in rig.data.bones})
original_visibility=visibility_state()
assert VIS_KEY not in rig
presets=list(visibility.PRESETS)
assert len(presets)==6
count_presets=0
for preset in presets+list(reversed(presets)):
    assert bpy.ops.figden.pro_visibility(preset=preset)=={"FINISHED"}
    assert {c.name for c in rig.data.collections if c.is_visible}==visibility.PRESETS[preset]
    assert visibility_state()[1]==original_visibility[1]
    assert error(baseline,snapshot())<=1e-5
    count_presets+=1
assert count_presets==12
print("VISIBILITY SWITCHES PASS 12/12")
assert bpy.ops.figden.pro_visibility(preset="Full Rig")=={"FINISHED"}
results=[]
selected=[(i,l) for i,l in enumerate(limbs) if l["type"] in ("arm","leg")]
assert len(selected)==4
for scenario in range(6):
    try:
        restore()
        sign=1 if scenario%2==0 else -1
        rig.pose.bones["root"].matrix_basis=saved["root"] @ Matrix.Rotation(math.radians(sign*20),4,"Z") @ Matrix.Scale((.75,1,1.25)[scenario//2],4)
        for i,l in selected:
            rig.pose.bones[l["prop_bone"]]["ik_fk"]=0.0
            joint=rig.pose.bones[l["fk"][1]]
            axis="XYZ"[scenario//2] if l["type"]=="arm" else "X"
            angle=sign*30 if l["type"]=="arm" else -30
            joint.matrix_basis=saved[joint.name] @ Matrix.Rotation(math.radians(angle),4,axis)
            if l["type"]=="arm":
                upper=rig.pose.bones[l["fk"][0]]
                upper.matrix_basis=saved[upper.name] @ Matrix.Rotation(math.radians(sign*15),4,"Z")
        before=snapshot()
        passed=True
        for direction in (True,False):
            for i,l in selected:
                if rig.pose.bones[l["prop_bone"]]["ik_fk"] != float(not direction):
                    passed=False
                    continue
                prior=snapshot()
                result=safe_snap(bpy.context,rig,human,i,direction,.001)
                after=snapshot()
                results.append((scenario,l["prop_bone"],direction,result))
                print("BODY SWITCH",results[-1],flush=True)
                if result["accepted"]:
                    assert rig.pose.bones[l["prop_bone"]]["ik_fk"]==float(direction)
                    assert error(prior,after)<.001
                else:
                    passed=False
                    assert error(prior,after)<=1e-5
        drift=error(before,snapshot())
        print("BODY SCENARIO",scenario,passed,drift,flush=True)
        if passed:
            assert drift<=.008
    finally:
        restore()
        assert error(baseline,snapshot())<=1e-5
assert bpy.ops.figden.pro_visibility(preset="Native")=={"FINISHED"}
assert VIS_KEY not in rig and visibility_state()==original_visibility
print("NATIVE VISIBILITY RESTORED")
assert sorted((f.data_path,f.array_index,f.driver.expression) for f in rig.animation_data.drivers)==native_drivers
assert error(baseline,snapshot())<=1e-5
assert hashlib.sha256(path.read_bytes()).hexdigest()==digest
count=sum(r[-1]["accepted"] for r in results)
print("BODY SWITCH COUNT",count,"/ 48")
print("CHARACTER FILE UNCHANGED")
assert count==48 and len(results)==48
print("MAX SWITCH ERROR",max(r[-1]["max_error"] for r in results))
print("NATIVE DRIVERS PRESERVED",len(native_drivers))
print("FIGDEN CONSOLIDATED SNAP VISIBILITY REGRESSION PASSED")
