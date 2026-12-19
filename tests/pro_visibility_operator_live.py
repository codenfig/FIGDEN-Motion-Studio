import bpy, hashlib
from pathlib import Path
import figden_motion_studio as addon
from figden_motion_studio import pro_visibility as service
from figden_motion_studio.pro_physics import VIS_KEY
repo=Path(__file__).resolve().parents[1]
assert Path(addon.__file__).resolve()==repo/"figden_motion_studio/__init__.py"
scene=bpy.context.scene
rig=bpy.data.objects[scene["FIGDEN_CONTROL_RIG"]]
human=bpy.data.objects["Human"]
path=Path(bpy.data.filepath)
digest=hashlib.sha256(path.read_bytes()).hexdigest()
if bpy.context.object and bpy.context.object.mode!="OBJECT":
    bpy.ops.object.mode_set(mode="OBJECT")
rig.hide_set(False)
rig.select_set(True)
bpy.context.view_layer.objects.active=rig
assert VIS_KEY not in rig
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
count=0
try:
    for preset in list(service.PRESETS)+list(reversed(service.PRESETS)):
        assert bpy.ops.figden.pro_visibility(preset=preset)=={"FINISHED"}
        assert VIS_KEY in rig
        assert {c.name for c in rig.data.collections if c.is_visible}==service.PRESETS[preset]
        assert state()[1:]==baseline[1:]
        current=snapshot()
        assert len(current)==len(points)
        err=max((a-b).length for a,b in zip(points,current))
        assert err<=1e-5
        count+=1
        print("OPERATOR PRESET",preset,err,flush=True)
finally:
    if VIS_KEY in rig:
        assert bpy.ops.figden.pro_visibility(preset="Native")=={"FINISHED"}
assert VIS_KEY not in rig and state()==baseline
assert count==12
panels=[c for c in addon.CLASSES if issubclass(c,bpy.types.Panel)]
operators=[c for c in addon.CLASSES if issubclass(c,bpy.types.Operator)]
assert len(panels)==31 and len({c.bl_category for c in panels})==8 and len(operators)==115
assert hashlib.sha256(path.read_bytes()).hexdigest()==digest
print("OPERATOR SWITCH COUNT",count)
print("NATIVE RESTORATION PASSED")
print("CHARACTER FILE UNCHANGED")
print("FIGDEN VISIBILITY OPERATOR REGRESSION PASSED")
