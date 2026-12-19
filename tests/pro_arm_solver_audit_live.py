"""Disposable V4.6 arm snap diagnostic; never saves."""
import bpy, sys, math, hashlib, importlib
from pathlib import Path
from mathutils import Matrix
repo = Path(__file__).resolve().parents[1]
sys.path.insert(0,str(repo))
import figden_motion_studio
figden_motion_studio.__path__.insert(0,str(repo/"figden_motion_studio"))
from figden_motion_studio.pro_safe_snap import safe_snap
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
for i,l in enumerate(limbs):
    if l["type"] != "arm":
        continue
    print("LIMB",l)
    for name in l["fk"]+l["ik"]+l["blend"]+[l["pole"],l["ik_ctrl"],l["ik_target"]]:
        b=rig.pose.bones[name]
        print("BONE",name,"parent",b.parent.name if b.parent else None,"length",b.length,"locks",tuple(b.lock_rotation),"IK locks",b.lock_ik_x,b.lock_ik_y,b.lock_ik_z,"IK limits",b.use_ik_limit_x,b.use_ik_limit_y,b.use_ik_limit_z,"limits",[(getattr(b,"ik_min_"+a),getattr(b,"ik_max_"+a)) for a in "xyz"])
        for c in b.constraints:
            print("CONSTRAINT",name,c.name,c.type, {k:str(getattr(c,k)) for k in ("target","subtarget","pole_target","pole_subtarget","pole_angle","chain_count","use_tail","use_stretch","influence","mute","owner_space","target_space") if hasattr(c,k)})
    prop=rig.pose.bones[l["prop_bone"]]
    def geometry():
        return {n:(tuple(rig.pose.bones[n].head),tuple(rig.pose.bones[n].tail)) for n in l["fk"]+l["ik"]+l["blend"]+[l["pole"],l["ik_ctrl"],l["ik_target"]]}
    for axis,angle in (("X",0),("X",30),("X",-30),("Y",30),("Z",30),("Z",-30)):
        try:
            restore()
            prop["ik_fk"]=0.0
            joint=rig.pose.bones[l["fk"][1]]
            joint.matrix_basis=saved[joint.name] @ Matrix.Rotation(math.radians(angle),4,axis)
            before=snapshot()
            print("CASE",l["side"],axis,angle,"BEFORE",geometry())
            result=bpy.ops.rigger.snap_ik_to_fk(limb=i)
            after=snapshot()
            print("CASE",l["side"],axis,angle,"AFTER",geometry(),"RESULT",result,"MODE",prop["ik_fk"],"ERROR",error(before,after))
        finally:
            restore()
            assert error(baseline,snapshot()) <= 1e-5
assert hashlib.sha256(path.read_bytes()).hexdigest()==digest
print("CHARACTER FILE UNCHANGED")
print("FIGDEN ARM SOLVER AUDIT COMPLETED")
