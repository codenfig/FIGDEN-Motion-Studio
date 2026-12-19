"""Mixed-character compatibility regression; never saves."""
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
# Separate disposable legacy mesh in the same protected scene.
settings=scene.figden_settings
bpy.ops.object.mode_set(mode="OBJECT")
bpy.ops.mesh.primitive_uv_sphere_add(segments=32,ring_count=16,radius=1,location=(4,0,1))
mesh=bpy.context.object
mesh.name="FIGDEN_Legacy_Probe"
settings.character=mesh
settings.source_mesh=mesh
assert bpy.ops.figden.detect_character()=={"FINISHED"}
assert bpy.ops.figden.create_rig()=={"FINISHED"}
legacy=settings.character
assert legacy.type=="ARMATURE" and len(legacy.data.bones)==18
print("LEGACY RIG CREATION PASS")
assert bpy.ops.figden.bind_mesh()=={"FINISHED"}
assert mesh.find_armature()==legacy
assert any(g.weight>0 for v in mesh.data.vertices for g in v.groups)
print("LEGACY BIND PASS")
assert bpy.ops.figden.validate_rig()=={"FINISHED"}
assert "modifier=True" in settings.rig_result
assert bpy.ops.figden.pose_mode()=={"FINISHED"}
assert bpy.ops.figden.key_pose()=={"FINISHED"}
assert legacy.animation_data.action is not None
print("LEGACY KEY POSE PASS")
assert bpy.ops.figden.generate_head_turn()=={"FINISHED"}
action=legacy.animation_data.action
assert action is not None and action.name==settings.motion
assert bpy.ops.figden.apply_action()=={"FINISHED"}
assert legacy.animation_data.action==action
print("LEGACY GENERATE ASSIGN PASS")
scene.frame_set(1)
assert drivers()==native and rig.animation_data.action is None
assert error(baseline,snapshot())<=1e-5
assert hashlib.sha256(path.read_bytes()).hexdigest()==digest
print("NATIVE DRIVERS PRESERVED",len(native))
print("ANATOMICAL GEOMETRY PRESERVED")
print("CHARACTER FILE UNCHANGED")
from figden_motion_studio.dance import dance_many
from figden_motion_studio.formation import arrange, selected_rigs
if bpy.context.object.mode!="OBJECT":
    bpy.ops.object.mode_set(mode="OBJECT")
bpy.ops.object.select_all(action="DESELECT")
rig.select_set(True)
legacy.select_set(True)
bpy.context.view_layer.objects.active=legacy
assert set(selected_rigs(bpy.context))=={rig,legacy}
def state():
    return (tuple((o.name,tuple(tuple(row) for row in o.matrix_world),
        o.animation_data.action if o.animation_data else None,
        o.animation_data.action_slot if o.animation_data else None)
        for o in (rig,source,legacy,human,mesh)),
        len(bpy.data.actions),len(bpy.data.objects),
        scene.frame_current,scene.frame_subframe,scene.frame_start,scene.frame_end,
        settings.motion,tuple(drivers()))
before=state()
for targets in ([legacy,rig],[rig,legacy],[legacy,source]):
    try:
        dance_many(bpy.context,targets)
    except ValueError as exc:
        assert "Anatomical group dance" in str(exc),str(exc)
    else:
        raise AssertionError("Mixed dance accepted")
    assert state()==before
    assert error(baseline,snapshot())<=1e-5
print("MIXED DANCE SERVICE REJECTION PASS 3/3")
try:
    arrange(bpy.context,[legacy,rig],"LINE",1.5)
except ValueError as exc:
    assert "independent unlocked rigs" in str(exc),str(exc)
else:
    raise AssertionError("Mixed formation accepted")
assert state()==before
print("MIXED FORMATION SERVICE REJECTION PASS")
bpy.ops.object.select_all(action="DESELECT")
rig.select_set(True)
bpy.context.view_layer.objects.active=rig
settings.character=rig
settings.source_mesh=human
assert bpy.ops.figden.validate_rig()=={"FINISHED"}
assert "Anatomical structure" in settings.rig_result
assert bpy.ops.figden.generate_head_turn()=={"CANCELLED"}
assert rig.animation_data.action is None
bpy.ops.object.select_all(action="DESELECT")
legacy.select_set(True)
bpy.context.view_layer.objects.active=legacy
settings.character=legacy
settings.source_mesh=mesh
assert bpy.ops.figden.validate_rig()=={"FINISHED"}
assert "modifier=True" in settings.rig_result
assert "Anatomical structure" not in settings.rig_result
assert bpy.ops.figden.apply_action()=={"FINISHED"}
assert legacy.animation_data.action==action
print("WORKFLOW SWITCH PASS")
assert drivers()==native
assert error(baseline,snapshot())<=1e-5
assert hashlib.sha256(path.read_bytes()).hexdigest()==digest
print("CHARACTER FILE UNCHANGED")
print("FIGDEN MIXED CHARACTER REGRESSION PASSED")
