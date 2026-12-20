"""Disposable anatomical dance calibration; no external add-ons or file writes."""
import bpy
import hashlib
import math
from pathlib import Path
from figden_motion_studio.pro_motion_roles import resolve_anatomical_fk
from figden_motion_studio.pro_actions import assign_action
from figden_motion_studio.pro_validation import validate_anatomical
from figden_motion_studio.dance import bake_dance, prepare_music

context = bpy.context
scene = context.scene
path = Path(bpy.data.filepath)
digest = hashlib.sha256(path.read_bytes()).hexdigest()
rig = scene.objects[scene["FIGDEN_CONTROL_RIG"]]
human = scene.objects["Human"]
source = scene.objects["Human.rig"]
print(validate_anatomical(scene, rig, human))
if context.object and context.object.mode != "OBJECT":
    bpy.ops.object.mode_set(mode="OBJECT")
mapping = resolve_anatomical_fk(scene, rig)
bones = {role: rig.pose.bones[name] for role, name in mapping.items()}
ad = rig.animation_data
assert ad.action is None, "Use untouched anatomical template"
def signature():
    return sorted((f.data_path, f.array_index, f.driver.expression,
        tuple((v.name, v.type, tuple((t.id.name if t.id else None, t.data_path,
            t.bone_target) for t in v.targets)) for v in f.driver.variables))
        for f in ad.drivers)
drivers = signature()
assert len(drivers) == 74
def snapshot():
    rig.update_tag()
    source.update_tag()
    context.view_layer.update()
    obj = human.evaluated_get(context.evaluated_depsgraph_get())
    mesh = obj.to_mesh()
    try:
        points = [obj.matrix_world @ v.co for v in mesh.vertices]
        assert len(points) == 13380
        assert all(math.isfinite(x) for p in points for x in p)
        return points
    finally:
        obj.to_mesh_clear()
def error(a,b):
    return max((x-y).length for x,y in zip(a,b))
saved = {b.name:b.matrix_basis.copy() for b in rig.pose.bones}
switches = [rig.pose.bones[n] for n in
    ("hand_ik.L","hand_ik.R","foot_ik.L","foot_ik.R")]
modes = [b["ik_fk"] for b in switches]
baseline = snapshot()
frame = (scene.frame_current, scene.frame_subframe)
action = None
s = scene.figden_settings
try:
    for b in switches:
        b["ik_fk"] = 0.0
    drift = error(baseline, snapshot())
    print("FK SWITCH REST DRIFT", drift, flush=True)
    assert drift <= .001, "Direct FK switch changes initial geometry; calibration required"
    for role,b in bones.items():
        print("ROLE", role, b.name, b.rotation_mode,
              "constraints", len(b.constraints), "deform", b.bone.use_deform)
        assert not b.bone.use_deform
        assert b.rotation_mode != "AXIS_ANGLE"
    s.dance_music = False
    s.duration = 4
    s.bpm = 120
    s.dance_style = "AFROBEATS"
    plan, strip = prepare_music(context)
    assert strip is None
    action = bake_dance(context, rig, (mapping,bones,None), plan, s.dance_seed)
    assign_action(scene,rig,action,action.slots[0].handle)
    first = None
    maximum = 0
    for f in range(1,plan["end"]+1):
        scene.frame_set(f)
        pts = snapshot()
        if first is None: first = pts
        maximum = max(maximum,error(first,pts))
        assert signature() == drivers
    print("DANCE FRAMES",plan["end"],"MAX MOVEMENT",maximum)
    assert maximum > .001, "No visible dance deformation"
finally:
    ad.action = None
    if action is not None:
        bpy.data.actions.remove(action)
    for b,v in zip(switches,modes):
        b["ik_fk"] = v
    scene.frame_set(frame[0],subframe=frame[1])
    for n,m in saved.items():
        rig.pose.bones[n].matrix_basis = m
    assert error(baseline,snapshot()) <= 1e-5
    assert signature() == drivers
    assert hashlib.sha256(path.read_bytes()).hexdigest() == digest
print("ANATOMICAL DANCE CALIBRATION PASSED")
