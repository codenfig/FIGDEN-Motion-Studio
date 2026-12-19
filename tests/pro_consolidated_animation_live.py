"""Consolidated professional animation regression; never saves."""
import bpy, sys, math, hashlib, importlib
from pathlib import Path
from mathutils import Matrix
repo = Path(__file__).resolve().parents[1]
sys.path.insert(0,str(repo))
import figden_motion_studio
figden_motion_studio.__path__.insert(0,str(repo/"figden_motion_studio"))
from figden_motion_studio import pro_actions as actions
from figden_motion_studio.pro_bake import bake_action
from bpy_extras.anim_utils import action_get_channelbag_for_slot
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
edited=None
try:
    for f,x in ((1,0.0),(10,.05),(20,.1)):
        root.location.x=x
        assert root.keyframe_insert(data_path="location",frame=f)
    original=rig.animation_data.action
    original.name="FIGDEN_Disposable_Original"
    slot_handle=rig.animation_data.action_slot.handle
    frames=[1+i*.25 for i in range(77)]
    def samples(order):
        out={}
        for f in order:
            scene.frame_set(math.floor(f),subframe=f-math.floor(f))
            out[f]=snapshot()
        return out
    reference=samples(frames)
    bag=action_get_channelbag_for_slot(original,rig.animation_data.action_slot)
    def signature():
        return [(fc.data_path,fc.array_index,[(tuple(k.co),k.interpolation) for k in fc.keyframe_points]) for fc in bag.fcurves]
    before=signature()
    assert bpy.ops.figden.pro_action_manage(operation="DUPLICATE")=={"FINISHED"}
    edited=rig.animation_data.action
    assert edited!=original
    copied=samples(frames)
    assert all(error(reference[f],copied[f])<=1e-5 for f in frames)
    scene.frame_set(10)
    root.location.x+=.025
    assert root.keyframe_insert(data_path="location",frame=10)
    modified=samples(frames)
    assert error(reference[10],modified[10])>1e-3
    for candidate,expected in ((original,reference),(edited,modified),(original,reference)):
        scene.figden_settings.motion=candidate.name
        assert bpy.ops.figden.pro_action_manage(operation="ASSIGN")=={"FINISHED"}
        assert rig.animation_data.action==candidate
        replay=samples(frames)
        assert all(error(expected[f],replay[f])<=1e-5 for f in frames)
        assert drivers()==native and signature()==before
    print("ACTION COPY EDIT ROLLBACK COMMIT PASS")
    timeline=(scene.frame_current,scene.frame_subframe)
    assert bpy.ops.figden.pro_animation(operation="BAKE",start=1,end=20,precision="0.25")=={"FINISHED"}
    working=bpy.data.actions[scene.figden_settings.motion]
    assert working!=original and working.use_fake_user
    assert bpy.ops.figden.pro_animation(operation="CARRIER",start=1,end=20,precision="0.25")=={"FINISHED"}
    carriers=[o for o in scene.objects if o.get("figden_root_owner")==rig.name]
    assert len(carriers)==1 and not carriers[0].children
    name=carriers[0].name
    from figden_motion_studio.pro_root_motion import sample_root_motion
    extracted=sample_root_motion(bpy.context,rig,frames)
    for f,delta in extracted:
        scene.frame_set(math.floor(f),subframe=f-math.floor(f))
        bpy.context.view_layer.update()
        actual=carriers[0].evaluated_get(bpy.context.evaluated_depsgraph_get()).matrix_world
        assert max(abs(actual[i][j]-delta[i][j]) for i in range(4) for j in range(4))<=1e-5
        assert error(reference[f],[actual @ p for p in reference[1]])<=.002
    scene.frame_set(timeline[0],subframe=timeline[1])
    print("ROOT CARRIER RECONSTRUCTION PASS 77/77")
    assert bpy.ops.figden.pro_animation(operation="CARRIER",start=1,end=20)=={"CANCELLED"}
    assert bpy.ops.figden.pro_animation(operation="REMOVE")=={"FINISHED"}
    assert bpy.data.objects.get(name) is None
    print("CARRIER OPERATOR CREATE REMOVE PASS")
    assert rig.animation_data.action==original and signature()==before
    assert (scene.frame_current,scene.frame_subframe)==timeline
    assert drivers()==native
    actions.assign_action(scene,rig,working,working.slots[0].handle)
    replay=samples(reversed(frames))
    maximum=max(error(reference[f],replay[f]) for f in frames)
    print("BAKED MAX ERROR",maximum)
    assert maximum<=1e-5
    print("BAKED REPLAY",len(frames),"/",len(frames))
    actions.assign_action(scene,rig,original,slot_handle)
    replay=samples(frames)
    assert all(error(reference[f],replay[f])<=1e-5 for f in frames)
    assert signature()==before and drivers()==native
    print("ORIGINAL REPLAY",len(frames),"/",len(frames))
    for invalid in ([],[1,1],[2,1],[1,float("nan")]):
        try: bake_action(scene,rig,invalid)
        except ValueError: pass
        else: raise AssertionError("Invalid frames accepted")
    print("INVALID RANGES REJECTED 4 / 4")
finally:
    assert bpy.ops.figden.pro_action_manage(operation="DETACH")=={"FINISHED"}
    assert rig.animation_data.action is None and drivers()==native
    scene.frame_set(frame)
    restore()
    assert error(baseline,snapshot())<=1e-5
    for action in (working,edited,original):
        if action is not None:
            action.use_fake_user=False
            if action.users==0: bpy.data.actions.remove(action)
assert hashlib.sha256(path.read_bytes()).hexdigest()==digest
print("NATIVE DRIVERS PRESERVED",len(native))
print("CHARACTER FILE UNCHANGED")
print("FIGDEN CONSOLIDATED PROFESSIONAL ANIMATION REGRESSION PASSED")
