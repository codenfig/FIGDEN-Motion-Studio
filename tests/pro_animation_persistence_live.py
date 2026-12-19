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
# Save/reopen regression: separate candidate, never overwrite input.
import os, json
target=Path(os.environ["FIGDEN_PERSIST_TARGET"]).resolve()
manifest=target.with_suffix(".json")
def drivers():
    return sorted((o.name,f.data_path,f.array_index,f.driver.type,f.driver.expression,[(v.name,v.type,[(t.id.name if t.id else "",t.data_path,t.bone_target) for t in v.targets]) for v in f.driver.variables]) for o in (rig,source) if o.animation_data for f in o.animation_data.drivers)
def signature():
    a=rig.animation_data.action
    s=rig.animation_data.action_slot
    return [a.name,s.identifier,sorted((f.data_path,f.array_index,[(list(k.co),k.interpolation) for k in f.keyframe_points]) for l in a.layers for st in l.strips for bag in [st.channelbag(s)] if bag for f in bag.fcurves)]
def samples():
    out=[]
    for t in (1,5.5,10,15.5,20):
        scene.frame_set(int(t),subframe=t-int(t))
        out.append([list(v) for v in snapshot()])
    return out
def canonical(v):
    return json.loads(json.dumps(v))
if os.environ.get("FIGDEN_PERSIST_PHASE")=="verify":
    assert path.resolve()==target
    data=json.loads(manifest.read_text())
    assert hashlib.sha256(Path(data["source"]).read_bytes()).hexdigest()==data["digest"]
    assert canonical(drivers())==data["drivers"]
    assert canonical(signature())==data["action"]
    from mathutils import Vector
    for i,(a,b) in enumerate(zip(data["samples"],samples())):
        e=error([Vector(v) for v in a],[Vector(v) for v in b])
        print("PERSIST REPLAY",i,e,flush=True)
        assert e<=1e-5
    print("PERSIST REPLAY COUNT 5 / 5")
    print("NATIVE DRIVERS PRESERVED",len(drivers()))
    print("CHARACTER FILE UNCHANGED")
    print("FIGDEN PERSISTENCE EXPERIMENT PASSED")
else:
    assert target!=path.resolve() and not target.exists() and not manifest.exists()
    assert rig.animation_data is None or (rig.animation_data.action is None and not rig.animation_data.nla_tracks)
    before=canonical(drivers())
    root=rig.pose.bones["root"]
    for f,x,y,z in ((1,0,0,0),(10,.2,.4,.05),(20,.4,.8,.1)):
        root.matrix_basis=Matrix.Translation((x,y,z)) @ saved[root.name]
        assert root.keyframe_insert(data_path="location",frame=f)
    assert canonical(drivers())==before
    data={"source":str(path.resolve()),"digest":digest,"drivers":before,"action":signature(),"samples":samples()}
    assert error([__import__("mathutils").Vector(v) for v in data["samples"][0]],[__import__("mathutils").Vector(v) for v in data["samples"][-1]])>.1
    assert bpy.ops.wm.save_as_mainfile(filepath=str(target),copy=True)=={"FINISHED"}
    manifest.write_text(json.dumps(data))
    assert hashlib.sha256(path.read_bytes()).hexdigest()==digest
    print("PERSIST CANDIDATE SAVED",target)
    print("NATIVE DRIVERS PRESERVED",len(before))
    print("CHARACTER FILE UNCHANGED")
