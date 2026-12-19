import bpy, sys, hashlib, importlib.util
from pathlib import Path
repo=Path(__file__).resolve().parents[1]
spec=importlib.util.spec_from_file_location("visibility_service",repo/"figden_motion_studio/pro_visibility.py")
service=importlib.util.module_from_spec(spec)
spec.loader.exec_module(service)
scene=bpy.context.scene
rig=bpy.data.objects[scene["FIGDEN_CONTROL_RIG"]]
human=bpy.data.objects["Human"]
path=Path(bpy.data.filepath)
digest=hashlib.sha256(path.read_bytes()).hexdigest()
def state():
    return ({c.name:(c.is_visible,c.is_solo,sorted(b.name for b in c.bones)) for c in rig.data.collections_all},
            {b.name:b.hide for b in rig.data.bones},
            sorted((f.data_path,f.array_index,f.driver.expression) for f in rig.animation_data.drivers))
def snapshot():
    bpy.context.view_layer.update()
    obj=human.evaluated_get(bpy.context.evaluated_depsgraph_get())
    mesh=obj.to_mesh()
    try: return [obj.matrix_world @ v.co for v in mesh.vertices]
    finally: obj.to_mesh_clear()
baseline=state()
points=snapshot()
assert len(baseline[1])==594 and len(baseline[2])==74 and len(points)==13380
for repeat in range(2):
    for preset,allowed in service.PRESETS.items():
        saved=service.apply_preset(scene,rig,preset)
        try:
            assert {c.name for c in rig.data.collections if c.is_visible}==allowed
            assert state()[1:]==baseline[1:]
            current=snapshot()
            assert len(current)==len(points)
            err=max((a-b).length for a,b in zip(points,current))
            assert err<=1e-5
            print("SERVICE PRESET",repeat,preset,err,flush=True)
        finally:
            service.restore_native(scene,rig,saved)
        assert state()==baseline
try:
    service.apply_preset(scene,rig,"INVALID")
except ValueError:
    assert state()==baseline
else:
    raise AssertionError("Invalid preset accepted")
assert hashlib.sha256(path.read_bytes()).hexdigest()==digest
print("NATIVE RESTORATION PASSED 12/12")
print("CHARACTER FILE UNCHANGED")
print("FIGDEN VISIBILITY SERVICE REGRESSION PASSED")
