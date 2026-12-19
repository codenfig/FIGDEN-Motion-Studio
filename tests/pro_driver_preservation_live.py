"""Driver-preserving bilateral leg replay regression; never saves."""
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
# Capture static poses first; replay through a disposable Action.
# Never bypass the animated-scene guard.
frame=scene.frame_current
count=0
assert rig.animation_data is None or (rig.animation_data.action is None and not rig.animation_data.nla_tracks)
def capture():
    return {b.name:b.matrix_basis.copy() for b in rig.pose.bones}, {l["prop_bone"]:rig.pose.bones[l["prop_bone"]]["ik_fk"] for l in limbs}
def key_pose(state,f):
    matrices, switches=state
    for n,m in matrices.items():
        b=rig.pose.bones[n]
        b.matrix_basis=m
        for channel in ("location","scale", "rotation_quaternion" if b.rotation_mode=="QUATERNION" else "rotation_axis_angle" if b.rotation_mode=="AXIS_ANGLE" else "rotation_euler"):
            assert b.keyframe_insert(data_path=channel,frame=f)
    for n,v in switches.items():
        b=rig.pose.bones[n]
        b["ik_fk"]=v
        assert b.keyframe_insert(data_path='["ik_fk"]',frame=f)
def driver_signature():
    return sorted((o.name,f.data_path,f.array_index,f.driver.type,f.driver.expression,[(v.name,v.type,[(t.id.name if t.id else "",t.data_path,t.bone_target) for t in v.targets]) for v in f.driver.variables]) for o in (rig,source) if o.animation_data for f in o.animation_data.drivers)
native=driver_signature()
assert len(native)==74,len(native)
print("NATIVE DRIVER BASELINE",len(native),flush=True)
targets=[(n+"."+side,"Copy Transforms.001","foot_ik."+side) for side in ("L","R") for n in ("MCH-thigh_blend","MCH-shin_blend","MCH-foot_blend","DEF-toe")]
cases=[]
for i,l in enumerate(limbs):
    if l["type"]!="leg":
        continue
    for angle in (-15,-30,-60):
        try:
            restore()
            rig.pose.bones[l["prop_bone"]]["ik_fk"]=0.0
            joint=rig.pose.bones[l["fk"][1]]
            joint.matrix_basis=saved[joint.name] @ Matrix.Rotation(math.radians(angle),4,"X")
            before=snapshot()
            states=[capture()]
            for direction in (True,False):
                result=safe_snap(bpy.context,rig,human,i,direction,.001)
                print("COMBINED STATIC",l["side"],angle,direction,result,flush=True)
                assert result["accepted"],result
                states.append(capture())
            cases.append((l,angle,before,states))
        finally:
            restore()
            assert error(baseline,snapshot())<=1e-5
assert len(cases)==6
print("STATIC CAPTURE COUNT",len(cases),"/ 6")
for l,angle,before,states in cases:
    action=None
    try:
        for f,state in zip((1,2,3),states):
            key_pose(state,f)
        action=rig.animation_data.action
        slot=rig.animation_data.action_slot
        paths={rig.pose.bones[n].path_from_id()+'["ik_fk"]' for n in modes}
        found=set()
        for layer in action.layers:
            for strip in layer.strips:
                bag=strip.channelbag(slot)
                if bag:
                    for fc in bag.fcurves:
                        if fc.data_path in paths:
                            found.add(fc.data_path)
                            for k in fc.keyframe_points:
                                k.interpolation="CONSTANT"
                            fc.update()
        assert found==paths
        assert driver_signature()==native
        for t in (1,1.25,1.5,1.75,2,2.25,2.5,2.75,3,2.99,1.01,3,1,2):
            f=int(t)
            mode=states[f-1][1][l["prop_bone"]]
            scene.frame_set(f,subframe=t-f)
            assert rig.pose.bones[l["prop_bone"]]["ik_fk"]==mode
            displacement=error(before,snapshot())
            ev=rig.evaluated_get(bpy.context.evaluated_depsgraph_get())
            for n,c,prop in targets:
                actual=ev.pose.bones[n].constraints[c].influence
                expected=states[f-1][1][prop]
                print("NATIVE INFLUENCE",n,t,expected,actual,flush=True)
                assert abs(actual-expected)<=1e-6,(n,t,expected,actual)
            assert driver_signature()==native
            print("NATIVE LEG REPLAY",l["side"],angle,t,mode,displacement,flush=True)
            assert displacement<=.002,displacement
            count+=1
    finally:
        if rig.animation_data:
            if action is None:
                action=rig.animation_data.action
            rig.animation_data.action=None
        assert driver_signature()==native
        print("NATIVE DRIVERS AFTER DETACH",len(native),flush=True)
        scene.frame_set(frame)
        restore()
        assert error(baseline,snapshot())<=1e-5
        if action is not None and action.users==0:
            bpy.data.actions.remove(action)
assert count==84
assert driver_signature()==native
assert hashlib.sha256(path.read_bytes()).hexdigest()==digest
print("NATIVE LEG REPLAY COUNT",count,"/ 84")
print("NATIVE DRIVERS PRESERVED",len(native))
print("CHARACTER FILE UNCHANGED")
print("FIGDEN DRIVER PRESERVATION REGRESSION PASSED")
