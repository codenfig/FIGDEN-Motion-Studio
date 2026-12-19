"""Run in Blender with V4.3 native character loaded; never saves."""
import bpy
import math
import sys
import hashlib
from pathlib import Path
from mathutils import Matrix

repo = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(repo))
import figden_motion_studio
figden_motion_studio.__path__.insert(0, str(repo / "figden_motion_studio"))
from figden_motion_studio.pro_anatomical_adapter import apply_anatomical_adapter

path = Path(bpy.data.filepath)
digest = hashlib.sha256(path.read_bytes()).hexdigest()
source = bpy.data.objects["Human.rig"]
human = bpy.data.objects["Human"]
assert len(source.data.bones) == 163
assert not any(b.constraints for b in source.pose.bones)
def snapshot():
    bpy.context.view_layer.update()
    obj = human.evaluated_get(bpy.context.evaluated_depsgraph_get())
    mesh = obj.to_mesh()
    try:
        points = [obj.matrix_world @ v.co for v in mesh.vertices]
        assert all(math.isfinite(x) for p in points for x in p)
        return points
    finally:
        obj.to_mesh_clear()
def error(a, b):
    assert len(a) == len(b)
    return max((x-y).length for x,y in zip(a,b))
baseline = snapshot()
assert len(baseline) == 13380
if bpy.context.object and bpy.context.object.mode != "OBJECT":
    bpy.ops.object.mode_set(mode="OBJECT")
bpy.ops.object.select_all(action="DESELECT")
source.select_set(True)
bpy.context.view_layer.objects.active = source
settings = bpy.context.scene.rigger_quick
settings.armature = source
settings.mode = "PRESERVE"
settings.delete_source = False
settings.bake = False
settings.hide_base = False
bpy.context.scene.tool_settings.use_keyframe_insert_auto = False
before = {o.as_pointer() for o in bpy.data.objects}
assert bpy.ops.rigger.quick_rig_guess() == {"FINISHED"}
settings.mode = "PRESERVE"
settings.delete_source = False
settings.bake = False
settings.hide_base = False
assert bpy.ops.rigger.quick_rig() == {"FINISHED"}
candidates = [o for o in bpy.data.objects if o.as_pointer() not in before and o.type == "ARMATURE" and len(o.data.bones) == 594]
assert len(candidates) == 1
control = candidates[0]
result = apply_anatomical_adapter(bpy.context, source, control)
assert result["mapped_bones"] == 162
from figden_motion_studio.pro_absolute_adapter import apply_absolute_adapter
assert len(apply_absolute_adapter(bpy.context, source, control)) == 2
assert error(baseline, snapshot()) <= 1e-5
rest = snapshot()
saved = {b.name:b.matrix_basis.copy() for b in control.pose.bones}
def world(rig, name):
    return rig.matrix_world @ rig.pose.bones[name].matrix
initial = {n:(world(control,"QR-"+n),world(source,n)) for n in ("eye.L","eye.R")}
scenarios = [[("head",axis,20)] for axis in "XYZ"]
scenarios += [[("eye.L","X",10),("eye.R","X",10)],
              [("head","Y",20),("eye.L","X",10),("eye.R","X",10)],
              [("chest","X",15),("eye.L","Z",10),("eye.R","Z",10)]]
scenarios += [[("root","Z",30),("head","Y",20),("eye.L","X",10),("eye.R","X",10)]]
from mathutils import Vector
for axis in "XYZ":
    for motion in (Matrix.Rotation(math.radians(30),4,axis), Matrix.Translation(Vector(tuple(.05 if a == axis else 0 for a in "XYZ")))):
        root0 = world(control,"root").copy()
        bones0 = {b.name:world(source,b.name).copy() for b in source.pose.bones}
        try:
            control.pose.bones["root"].matrix_basis = saved["root"] @ motion
            control.update_tag()
            source.update_tag()
            current = snapshot()
            transform = world(control,"root") @ root0.inverted()
            assert error([transform @ p for p in rest],current) <= 1e-4
            for n,m in bones0.items():
                expected = transform @ m
                actual = world(source,n)
                assert (expected.translation-actual.translation).length <= 1e-4
                angle = math.degrees(expected.to_quaternion().rotation_difference(actual.to_quaternion()).angle)
                assert min(angle,abs(360-angle)) <= .05
            print("PASS ROOT",axis,motion)
        finally:
            for n,m in saved.items():
                control.pose.bones[n].matrix_basis = m
            control.update_tag()
            source.update_tag()
            assert error(rest,snapshot()) <= 1e-5
for scenario in scenarios:
    try:
        for n,axis,angle in scenario:
            control.pose.bones[n].matrix_basis = saved[n] @ Matrix.Rotation(math.radians(angle),4,axis)
        control.update_tag()
        source.update_tag()
        current = snapshot()
        assert error(rest,current) > 1e-5
        for n,(qr0,eye0) in initial.items():
            expected = world(control,"QR-"+n) @ qr0.inverted() @ eye0
            actual = world(source,n)
            assert (expected.translation-actual.translation).length <= 1e-5
            angle = math.degrees(expected.to_quaternion().rotation_difference(actual.to_quaternion()).angle)
            assert min(angle,abs(360-angle)) <= .05
        print("PASS:", scenario)
    finally:
        for n,m in saved.items():
            control.pose.bones[n].matrix_basis = m
        control.update_tag()
        source.update_tag()
        assert error(rest,snapshot()) <= 1e-5
assert hashlib.sha256(path.read_bytes()).hexdigest() == digest
print("FIGDEN ABSOLUTE MODULE 20 CHECKS PASSED")
