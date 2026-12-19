"""Run against saved V4.6 in background Blender. Never saves."""
import bpy
import hashlib
import math
from pathlib import Path
from mathutils import Matrix

path = Path(bpy.data.filepath)
digest = hashlib.sha256(path.read_bytes()).hexdigest()
scene = bpy.context.scene
assert scene["FIGDEN_VERSION"] == "4.6"
source = bpy.data.objects["Human.rig"]
control = bpy.data.objects[scene["FIGDEN_CONTROL_RIG"]]
human = bpy.data.objects["Human"]
root = control.pose.bones["root"]
saved = root.matrix_basis.copy()

def update():
    control.update_tag()
    source.update_tag()
    bpy.context.view_layer.update()

def snapshot():
    update()
    obj = human.evaluated_get(bpy.context.evaluated_depsgraph_get())
    mesh = obj.to_mesh()
    try:
        pts = [obj.matrix_world @ v.co for v in mesh.vertices]
        assert len(pts) == 13380
        assert all(math.isfinite(x) for p in pts for x in p)
        return pts
    finally:
        obj.to_mesh_clear()

def world(rig, bone):
    return (rig.matrix_world @ bone.matrix).copy()

baseline = snapshot()
initial = world(control, root)
bones = {b.name: world(source,b) for b in source.pose.bones}
qr = {b.name: world(control,b) for b in control.pose.bones if b.name.startswith("QR-")}
failures = []
for factor in (.75, 1.25, 1.5):
    try:
        root.matrix_basis = saved @ Matrix.Scale(factor,4)
        current = snapshot()
        transform = world(control,root) @ initial.inverted()
        assert max(abs(s-factor) for s in transform.to_scale()) <= 1e-4
        mesh_error = max((transform @ a-b).length for a,b in zip(baseline,current))
        print("SCALE",factor,"MESH ERROR",mesh_error)
        for rig, mapping in ((control,qr),(source,bones)):
            errors = []
            for name, old in mapping.items():
                expected = transform @ old
                actual = world(rig,rig.pose.bones[name])
                e = max(abs(expected[r][c]-actual[r][c]) for r in range(4) for c in range(4))
                errors.append((e,name))
            print(rig.name,"TOP MATRIX ERRORS",sorted(errors,reverse=True)[:10])
            if max(e for e,n in errors) > 1e-4:
                failures.append((factor,rig.name))
        if mesh_error > 1e-4:
            failures.append((factor,"mesh"))
    finally:
        root.matrix_basis = saved
        restored = snapshot()
        assert max((a-b).length for a,b in zip(baseline,restored)) <= 1e-5
assert hashlib.sha256(path.read_bytes()).hexdigest() == digest
print("CHARACTER FILE UNCHANGED")
print("SCALE FAILURES",failures)
assert not failures, "Uniform root scale regression failed"
print("FIGDEN V4.6 UNIFORM SCALE PASSED")
