"""Save/reopen visibility regression using a disposable copy."""
import bpy, os, json, hashlib, math
from bpy_extras.anim_utils import action_get_channelbag_for_slot
from pathlib import Path
import figden_motion_studio as addon
from figden_motion_studio import pro_visibility as service
from figden_motion_studio.pro_physics import VIS_KEY
repo=Path(__file__).resolve().parents[1]
assert Path(addon.__file__).resolve()==repo/"figden_motion_studio/__init__.py"
target=Path(os.environ["FIGDEN_PERSIST_TARGET"]).resolve()
source=Path(os.environ["FIGDEN_PERSIST_SOURCE"]).resolve()
manifest=target.with_suffix(".json")
assert target!=source
phase=os.environ["FIGDEN_PERSIST_PHASE"]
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
def animation_state():
    ad=rig.animation_data
    action=ad.action
    slot=ad.action_slot
    bag=action_get_channelbag_for_slot(action,slot)
    return {"action":action.name,"slot":slot.handle,"curves":[[f.data_path,f.array_index,[[list(k.co),k.interpolation,list(k.handle_left),list(k.handle_right)] for k in f.keyframe_points]] for f in bag.fcurves]}
frames=[1+i*.25 for i in range(77)]
def at(f):
    scene.frame_set(math.floor(f),subframe=f-math.floor(f))
def snapshot():
    bpy.context.view_layer.update()
    obj=human.evaluated_get(bpy.context.evaluated_depsgraph_get())
    mesh=obj.to_mesh()
    try: return [list(obj.matrix_world @ v.co) for v in mesh.vertices]
    finally: obj.to_mesh_clear()
def check(points):
    current=snapshot()
    assert len(current)==len(points)==13380
    assert all(math.isfinite(x) for p in current for x in p)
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
    assert rig.animation_data.action is None
    root=rig.pose.bones["root"]
    for f,x in ((1,0.0),(10,.05),(20,.1)):
        root.location.x=x
        assert root.keyframe_insert(data_path="location",frame=f)
    rig.animation_data.action.name="FIGDEN_Persistence_Probe"
    replay=[]
    for f in frames:
        at(f)
        replay.append(snapshot())
    at(10)
    points=snapshot()
    assert max(abs(a[0]-b[0]) for a,b in zip(replay[0],replay[-1]))>.001
    print("ANIMATION REFERENCE CAPTURED 77/77")
    data={"source_sha":digest,"native":native,"partition":state(),"metadata":rig[VIS_KEY],"points":points,"animation":animation_state(),"replay":replay,"frame":[scene.frame_current,scene.frame_subframe]}
    assert bpy.ops.wm.save_as_mainfile(filepath=str(target),copy=True)=={"FINISHED"}
    manifest.write_text(json.dumps(data))
    print("VISIBILITY COPY SAVED",target,flush=True)
else:
    data=json.loads(manifest.read_text())
    assert digest==data["source_sha"]
    assert state()==data["partition"]
    assert rig[VIS_KEY]==data["metadata"]
    assert animation_state()==data["animation"]
    assert [scene.frame_current,scene.frame_subframe]==data["frame"]
    print("PERSISTED ACTION SLOT AND CURVES VERIFIED")
    print("PERSISTED FACE VERIFIED",check(data["points"]),flush=True)
    maximum=0.0
    for i in reversed(range(len(frames))):
        at(frames[i])
        maximum=max(maximum,check(data["replay"][i]))
    print("REOPEN ANIMATION REPLAY 77/77 MAX ERROR",maximum)
    at(10)
    for preset in service.PRESETS:
        assert bpy.ops.figden.pro_visibility(preset=preset)=={"FINISHED"}
        assert {c.name for c in rig.data.collections if c.is_visible}==service.PRESETS[preset]
        assert state()["drivers"]==data["native"]["drivers"]
        assert state()["hidden"]==data["native"]["hidden"]
        print("REOPEN PRESET",preset,check(data["points"]),flush=True)
    assert bpy.ops.figden.pro_visibility(preset="Native")=={"FINISHED"}
    assert VIS_KEY not in rig and state()==data["native"]
    print("REOPEN NATIVE RESTORATION",check(data["points"]),flush=True)
    assert animation_state()==data["animation"]
    assert bpy.ops.figden.pro_action_manage(operation="DETACH")=={"FINISHED"}
    assert rig.animation_data.action is None and state()==data["native"]
    print("REOPEN DETACH NATIVE DRIVERS PRESERVED 74")
assert hashlib.sha256(source.read_bytes()).hexdigest()==digest
print("CHARACTER FILE UNCHANGED")
print("FIGDEN CONSOLIDATED PERSISTENCE "+phase.upper()+" PASSED")
