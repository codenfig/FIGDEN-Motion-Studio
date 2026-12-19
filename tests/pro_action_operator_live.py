"""Disposable V4.6 arm snap diagnostic; never saves."""
import bpy, sys, math, hashlib, importlib
from pathlib import Path
from mathutils import Matrix
repo = Path(__file__).resolve().parents[1]
sys.path.insert(0,str(repo))
import figden_motion_studio
figden_motion_studio.__path__.insert(0,str(repo/"figden_motion_studio"))
from figden_motion_studio import pro_actions as actions
assert Path(figden_motion_studio.__file__).resolve()==repo/"figden_motion_studio/__init__.py"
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
def drivers():
    return sorted((f.data_path,f.array_index,f.driver.expression) for f in rig.animation_data.drivers)
native=drivers()
assert len(native)==74
# Disposable action-copy experiment, no production animation edits.
assert rig.animation_data is None or (rig.animation_data.action is None and not rig.animation_data.nla_tracks)
frame=scene.frame_current
root=rig.pose.bones["root"]
original=None
working=None
try:
    for f,x in ((1,0.0),(10,.05),(20,.1)):
        root.location.x=x
        assert root.keyframe_insert(data_path="location",frame=f)
    original=rig.animation_data.action
    original.name="FIGDEN_Disposable_Original"
    slot_handle=rig.animation_data.action_slot.handle
    def samples():
        out=[]
        for f in (1,5,10,15,20):
            scene.frame_set(f)
            out.append(snapshot())
        return out
    reference=samples()
    assert bpy.ops.figden.pro_action_manage(operation="DUPLICATE")=={"FINISHED"}
    working=rig.animation_data.action
    assert working!=original and drivers()==native
    assert all(error(a,b)<=1e-5 for a,b in zip(reference,samples()))
    print("ACTION COPY PASS")
    scene.frame_set(10)
    root.location.x+=.025
    assert root.keyframe_insert(data_path="location",frame=10)
    modified=samples()
    assert error(reference[2],modified[2])>1e-3
    print("ACTION EDIT PASS")
    scene.figden_settings.motion=original.name
    assert bpy.ops.figden.pro_action_manage(operation="ASSIGN")=={"FINISHED"}
    assert drivers()==native
    assert all(error(a,b)<=1e-5 for a,b in zip(reference,samples()))
    print("ACTION ROLLBACK PASS")
    scene.figden_settings.motion=working.name
    assert bpy.ops.figden.pro_action_manage(operation="ASSIGN")=={"FINISHED"}
    assert drivers()==native
    assert all(error(a,b)<=1e-5 for a,b in zip(modified,samples()))
    print("ACTION COMMIT PASS")
finally:
    assert bpy.ops.figden.pro_action_manage(operation="DETACH")=={"FINISHED"}
    assert rig.animation_data.action is None and drivers()==native
    scene.frame_set(frame)
    restore()
    assert error(baseline,snapshot())<=1e-5
    for action in (working,original):
        if action is not None:
            action.use_fake_user=False
            if action.users==0: bpy.data.actions.remove(action)
assert hashlib.sha256(path.read_bytes()).hexdigest()==digest
print("CHARACTER FILE UNCHANGED")
print("FIGDEN ACTION OPERATOR REGRESSION PASSED")
