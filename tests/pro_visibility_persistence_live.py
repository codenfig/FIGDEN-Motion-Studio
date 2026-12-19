"""Save/reopen visibility regression using a disposable copy."""
import bpy, os, json, hashlib
from pathlib import Path
import figden_motion_studio as addon
from figden_motion_studio import pro_visibility as service
from figden_motion_studio.pro_physics import VIS_KEY
repo=Path(__file__).resolve().parents[1]
assert Path(addon.__file__).resolve()==repo/"figden_motion_studio/__init__.py"
target=Path(os.environ["FIGDEN_VIS_TARGET"]).resolve()
source=Path(os.environ["FIGDEN_VIS_SOURCE"]).resolve()
manifest=target.with_suffix(".json")
assert target!=source
phase=os.environ["FIGDEN_VIS_PHASE"]
assert phase in ("save","verify")
assert Path(bpy.data.filepath).resolve()==(source if phase=="save" else target)
digest=hashlib.sha256(source.read_bytes()).hexdigest()
scene=bpy.context.scene
rig=bpy.data.objects[scene["FIGDEN_CONTROL_RIG"]]
human=bpy.data.objects["Human"]
if bpy.context.object and bpy.context.object.mode!="OBJECT":
    bpy.ops.object.mode_set(mode="OBJECT")
rig.hide_set(False)
rig.select_set(True)
bpy.context.view_layer.objects.active=rig
def state():
    return {"collections":{c.name:[c.is_visible,c.is_solo,sorted(b.name for b in c.bones)] for c in rig.data.collections_all},
            "hidden":{b.name:b.hide for b in rig.data.bones},
            "drivers":sorted([f.data_path,f.array_index,f.driver.type,f.driver.expression,[[v.name,v.type,[[t.id.name if t.id else "",t.data_path,t.bone_target] for t in v.targets]] for v in f.driver.variables]] for f in rig.animation_data.drivers)}
def snapshot():
    bpy.context.view_layer.update()
    obj=human.evaluated_get(bpy.context.evaluated_depsgraph_get())
    mesh=obj.to_mesh()
    try: return [list(obj.matrix_world @ v.co) for v in mesh.vertices]
    finally: obj.to_mesh_clear()
def check(points):
    current=snapshot()
    assert len(current)==len(points)==13380
    err=max(sum((x-y)**2 for x,y in zip(a,b))**.5 for a,b in zip(current,points))
    assert err<=1e-5,err
    return err
assert len(rig.data.bones)==594 and len(rig.animation_data.drivers)==74
if phase=="save":
    assert not target.exists() and not manifest.exists()
    assert VIS_KEY not in rig
    native=state()
    points=snapshot()
    assert bpy.ops.figden.pro_visibility(preset="Face")=={"FINISHED"}
    assert VIS_KEY in rig
    check(points)
    data={"source_sha":digest,"native":native,"partition":state(),"metadata":rig[VIS_KEY],"points":points}
    assert bpy.ops.wm.save_as_mainfile(filepath=str(target),copy=True)=={"FINISHED"}
    manifest.write_text(json.dumps(data))
    print("VISIBILITY COPY SAVED",target,flush=True)
else:
    data=json.loads(manifest.read_text())
    assert digest==data["source_sha"]
    assert state()==data["partition"]
    assert rig[VIS_KEY]==data["metadata"]
    print("PERSISTED FACE VERIFIED",check(data["points"]),flush=True)
    for preset in service.PRESETS:
        assert bpy.ops.figden.pro_visibility(preset=preset)=={"FINISHED"}
        assert {c.name for c in rig.data.collections if c.is_visible}==service.PRESETS[preset]
        assert state()["drivers"]==data["native"]["drivers"]
        assert state()["hidden"]==data["native"]["hidden"]
        print("REOPEN PRESET",preset,check(data["points"]),flush=True)
    assert bpy.ops.figden.pro_visibility(preset="Native")=={"FINISHED"}
    assert VIS_KEY not in rig and state()==data["native"]
    print("REOPEN NATIVE RESTORATION",check(data["points"]),flush=True)
assert hashlib.sha256(source.read_bytes()).hexdigest()==digest
print("CHARACTER FILE UNCHANGED")
print("FIGDEN VISIBILITY PERSISTENCE "+phase.upper()+" PASSED")
