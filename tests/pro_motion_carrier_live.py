"""Validate sampled root motion service and rigid reconstruction; never saves."""
import bpy, sys, math, hashlib, importlib
from pathlib import Path
from mathutils import Matrix
repo = Path(__file__).resolve().parents[1]
sys.path.insert(0,str(repo))
import figden_motion_studio
figden_motion_studio.__path__.insert(0,str(repo/"figden_motion_studio"))
from figden_motion_studio.pro_root_motion import sample_root_motion
from figden_motion_studio.pro_motion_carrier import create_carrier, remove_carrier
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
# Root-only rigid motion factorization, without modifying the source Action.
assert rig.animation_data is None or (rig.animation_data.action is None and not rig.animation_data.nla_tracks)
frame,subframe=scene.frame_current,scene.frame_subframe
root=rig.pose.bones["root"]
original=None
working=None
carrier=None
def root_world():
    ev=rig.evaluated_get(bpy.context.evaluated_depsgraph_get())
    return ev.matrix_world @ ev.pose.bones["root"].matrix
try:
    for f,x,y,z,yaw in ((1,0,0,0,0),(10,.2,.4,.05,20),(20,.4,.8,.1,40)):
        root.matrix_basis=Matrix.Translation((x,y,z)) @ Matrix.Rotation(math.radians(yaw),4,"Z") @ saved[root.name]
        for channel in ("location","scale","rotation_quaternion" if root.rotation_mode=="QUATERNION" else "rotation_axis_angle" if root.rotation_mode=="AXIS_ANGLE" else "rotation_euler"):
            assert root.keyframe_insert(data_path=channel,frame=f)
    original=rig.animation_data.action
    slot=rig.animation_data.action_slot.handle
    scene.frame_set(1)
    snapshot()
    origin=root_world()
    samples=[]
    for f in (1,5,10,15,20):
        scene.frame_set(f)
        pts=snapshot()
        delta=root_world() @ origin.inverted()
        samples.append((f,delta,pts))
    before=(scene.frame_current,scene.frame_subframe)
    extracted=sample_root_motion(bpy.context,rig,[f for f,_,_ in samples])
    assert (scene.frame_current,scene.frame_subframe)==before
    assert rig.animation_data.action==original and rig.animation_data.action_slot.handle==slot
    assert drivers()==native
    for (f,delta,pts),(sf,actual) in zip(samples,extracted):
        assert f==sf
        assert max(abs(delta[i][j]-actual[i][j]) for i in range(4) for j in range(4))<=1e-6
    for invalid in ([],[1,1],[2,1],[float("nan")]):
        try: sample_root_motion(bpy.context,rig,invalid)
        except ValueError: pass
        else: raise AssertionError("Invalid sample range accepted")
    print("ROOT SERVICE SAMPLES 5 / 5")
    print("ROOT INVALID RANGES REJECTED 4 / 4")
    samples=[(f,actual,pts) for (f,_,pts),(_,actual) in zip(samples,extracted)]
    assert error(samples[0][2],samples[-1][2])>.1
    carrier=create_carrier(bpy.context,extracted)
    assert carrier.parent is None and not carrier.children
    working=original.copy()
    rig.animation_data.action=working
    rig.animation_data.action_slot=next(s for s in working.slots if s.handle==slot)
    # Remove root animation only from the disposable copy.
    paths={root.path_from_id(c) for c in ("location","scale","rotation_quaternion","rotation_axis_angle","rotation_euler")}
    for layer in working.layers:
        for strip in layer.strips:
            bag=strip.channelbag(rig.animation_data.action_slot)
            if bag:
                for fc in list(bag.fcurves):
                    if fc.data_path in paths:
                        bag.fcurves.remove(fc)
    for f,delta,pts in samples:
        scene.frame_set(f)
        root.matrix_basis=saved[root.name]
        local=snapshot()
        assert error(baseline,local)<=1e-5
        actual=carrier.evaluated_get(bpy.context.evaluated_depsgraph_get()).matrix_world.copy()
        assert max(abs(actual[i][j]-delta[i][j]) for i in range(4) for j in range(4))<=1e-5
        displacement=error(pts,[actual @ v for v in local])
        print("ROOT RECONSTRUCTION",f,displacement,flush=True)
        assert displacement<=.002,displacement
    rig.animation_data.action=original
    rig.animation_data.action_slot=next(s for s in original.slots if s.handle==slot)
    for f,delta,pts in reversed(samples):
        scene.frame_set(f)
        assert error(pts,snapshot())<=1e-5
        print("ROOT ORIGINAL REPLAY",f,flush=True)
finally:
    if carrier is not None:
        name=carrier.name
        remove_carrier(carrier)
        assert bpy.data.objects.get(name) is None
        print("CARRIER REMOVAL PASS")
    if rig.animation_data:
        rig.animation_data.action=None
    scene.frame_set(frame,subframe=subframe)
    restore()
    assert error(baseline,snapshot())<=1e-5
    for action in (working,original):
        if action is not None and action.users==0:
            bpy.data.actions.remove(action)
assert drivers()==native
print("NATIVE DRIVERS PRESERVED",len(native))
assert hashlib.sha256(path.read_bytes()).hexdigest()==digest
print("ROOT RECONSTRUCTION COUNT 5 / 5")
print("ROOT ORIGINAL REPLAY COUNT 5 / 5")
print("CHARACTER FILE UNCHANGED")
print("FIGDEN ROOT CARRIER REGRESSION PASSED")
