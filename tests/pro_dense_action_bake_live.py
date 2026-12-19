"""Disposable dense Action sampling experiment; never saves."""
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
baked_count=0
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
# Experimental explicit influence animation, disposable Actions only.
targets=[(n+"."+side,"Copy Transforms.001","foot_ik."+side) for side in ("L","R") for n in ("MCH-thigh_blend","MCH-shin_blend","MCH-foot_blend","DEF-toe")]
constraints=[(rig.pose.bones[n].constraints[c],prop) for n,c,prop in targets]
assert all(c.type=="COPY_TRANSFORMS" for c,prop in constraints)
original_influences=[c.influence for c,prop in constraints]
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
    baked=None
    try:
        for f,state in zip((1,2,3),states):
            key_pose(state,f)
            for c,prop in constraints:
                c.influence=state[1][prop]
                assert c.keyframe_insert(data_path="influence",frame=f)
        action=rig.animation_data.action
        # Discrete switches must not interpolate between modes.
        slot=rig.animation_data.action_slot
        paths={rig.pose.bones[n].path_from_id()+'["ik_fk"]' for n in modes}
        paths.update(c.path_from_id("influence") for c,prop in constraints)
        found=set()
        for layer in action.layers:
            for strip in layer.strips:
                bag=strip.channelbag(slot)
                if bag is None:
                    continue
                for fc in bag.fcurves:
                    if fc.data_path in paths:
                        found.add(fc.data_path)
                        for k in fc.keyframe_points:
                            k.interpolation="CONSTANT"
                        fc.update()
        assert found==paths,(found,paths)
        for t in (1,1.25,1.5,1.75,2,2.25,2.5,2.75,3,2.99,1.01,3,1,2):
            f=int(t)
            mode=states[f-1][1][l["prop_bone"]]
            scene.frame_set(f,subframe=t-f)
            assert rig.pose.bones[l["prop_bone"]]["ik_fk"]==mode
            displacement=error(before,snapshot())
            dg=bpy.context.evaluated_depsgraph_get()
            ev=rig.evaluated_get(dg)
            for n,c,prop in targets:
                actual=ev.pose.bones[n].constraints[c].influence
                expected=states[f-1][1][prop]
                print("INFLUENCE CHECK",n,f,expected,actual,flush=True)
                assert abs(actual-expected)<=1e-6
            print("LEG TIMELINE SAMPLE",l["side"],angle,t,mode,displacement,flush=True)
            assert displacement<=.002,displacement
            count+=1
        # Sample the evaluated animation channels before changing the Action.
        samples=[]
        for t in (1,1.25,1.5,1.75,2,2.25,2.5,2.75,3):
            scene.frame_set(int(t),subframe=t-int(t))
            pts=snapshot()
            samples.append((t,capture(),pts,[c.influence for c,prop in constraints]))
        # Create a separate dense Action, preserving the original.
        rig.animation_data.action=None
        for t,state,pts,values in samples:
            key_pose(state,t)
            baked=rig.animation_data.action
            assert baked != action
            for (c,prop),v in zip(constraints,values):
                c.influence=v
                assert c.keyframe_insert(data_path="influence",frame=t)
        for layer in baked.layers:
            for strip in layer.strips:
                bag=strip.channelbag(rig.animation_data.action_slot)
                if bag is None:
                    continue
                for fc in bag.fcurves:
                    for k in fc.keyframe_points:
                        k.interpolation="CONSTANT" if fc.data_path in paths else "LINEAR"
                    fc.update()
        baked_slot=rig.animation_data.action_slot
        for candidate,selected_slot in ((action,slot),(baked,baked_slot)):
            rig.animation_data.action=candidate
            rig.animation_data.action_slot=selected_slot
            for t,state,pts,values in reversed(samples):
                scene.frame_set(int(t),subframe=t-int(t))
                displacement=error(pts,snapshot())
                assert displacement<=.002,displacement
                assert all(abs(c.influence-v)<=1e-6 for (c,prop),v in zip(constraints,values))
                assert all(rig.pose.bones[n]["ik_fk"]==v for n,v in state[1].items())
                print("BAKE REPLAY",l["side"],angle,candidate==baked,t,displacement,flush=True)
                baked_count+=1
    finally:
        rig.animation_data_clear()
        for (c,prop),v in zip(constraints,original_influences):
            c.influence=v
        scene.frame_set(frame)
        restore()
        assert error(baseline,snapshot())<=1e-5
        if baked is not None and baked.users==0:
            bpy.data.actions.remove(baked)
        if action is not None and action.users==0:
            bpy.data.actions.remove(action)
assert count==84
assert baked_count==108
print("BAKE REPLAY COUNT",baked_count,"/ 108")
assert hashlib.sha256(path.read_bytes()).hexdigest()==digest
print("LEG TIMELINE COUNT",count,"/ 84")
print("CHARACTER FILE UNCHANGED")
print("FIGDEN DENSE ACTION BAKE EXPERIMENT PASSED")
