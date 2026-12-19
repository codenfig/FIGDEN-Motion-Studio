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
        for f,mode in ((1,0.0),(2,1.0),(3,0.0)):
            scene.frame_set(f)
            assert rig.pose.bones[l["prop_bone"]]["ik_fk"]==mode
            displacement=error(before,snapshot())
            print("COMBINED LEG KEYFRAME",l["side"],angle,f,mode,displacement,flush=True)
            expected, switches=states[f-1]
            differences=sorted(((max(abs(b.matrix_basis[x][y]-expected[b.name][x][y]) for x in range(4) for y in range(4)),b.name) for b in rig.pose.bones),reverse=True)
            print("BASIS DIFFERENCES",differences[:12],flush=True)
            print("SWITCH VALUES",[(n,v,rig.pose.bones[n]["ik_fk"]) for n,v in switches.items()],flush=True)
            if displacement>.002:
                rig.update_tag()
                source.update_tag()
                bpy.context.view_layer.update()
                print("REUPDATE ERROR",error(before,snapshot()),flush=True)
                scene.frame_set(f)
                print("REFRAME ERROR",error(before,snapshot()),flush=True)
                for n,m in expected.items():
                    rig.pose.bones[n].matrix_basis=m
                for n,v in switches.items():
                    rig.pose.bones[n]["ik_fk"]=v
                print("DIRECT RESTORE ERROR",error(before,snapshot()),flush=True)
            else:
                count+=1
    finally:
        rig.animation_data_clear()
        scene.frame_set(frame)
        restore()
        assert error(baseline,snapshot())<=1e-5
        if action is not None and action.users==0:
            bpy.data.actions.remove(action)
print("REPLAY ACCEPTED",count,"/ 18")
assert hashlib.sha256(path.read_bytes()).hexdigest()==digest
print("COMBINED LEG COUNT",count,"/ 18")
print("CHARACTER FILE UNCHANGED")
print("FIGDEN LEG REPLAY DIAGNOSTIC COMPLETED")
