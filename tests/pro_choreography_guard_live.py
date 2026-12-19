"""Disposable V4.6 arm snap diagnostic; never saves."""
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
settings=scene.figden_settings
settings.character=rig
settings.source_mesh=human
ops=("real_dance","group_formation","bake_walk_path","follow_path_simple","remove_walk_travel","autodance","dynamic_foot_lock","remove_dynamic_foot_lock","bake_calibrated_feet")
def state():
    ad=rig.animation_data
    return (ad.action,ad.action_slot,drivers(),len(bpy.data.actions),len(bpy.data.objects),
            tuple((b.name,tuple(tuple(row) for row in b.matrix_basis)) for b in rig.pose.bones),
            tuple((m.name,m.type,m.object.name if m.type=="ARMATURE" and m.object else "") for m in human.modifiers),
            scene.frame_current,scene.frame_subframe)
before=state()
for name in ops:
    assert getattr(bpy.ops.figden,name)()=={"CANCELLED"},name
    assert state()==before,name
    assert error(baseline,snapshot())<=1e-5,name
    print("LEGACY MUTATION GUARDED",name)
assert bpy.ops.figden.validate_rig()=={"FINISHED"}
assert bpy.ops.figden.refresh_actions()=={"FINISHED"}
assert state()==before
print("READ ONLY OPERATORS PASS 2 / 2")
assert hashlib.sha256(path.read_bytes()).hexdigest()==digest
print("NATIVE DRIVERS PRESERVED",len(native))
print("CHOREOGRAPHY GUARDS PASS 9 / 9")
print("CHARACTER FILE UNCHANGED")
print("FIGDEN CHOREOGRAPHY GUARD REGRESSION PASSED")
