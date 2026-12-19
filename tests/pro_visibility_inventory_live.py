"""Read-only inventory of native Rigger bone collections and controls."""
import bpy, hashlib, json
from pathlib import Path
scene=bpy.context.scene
assert scene["FIGDEN_VERSION"]=="4.6"
rig=bpy.data.objects[scene["FIGDEN_CONTROL_RIG"]]
path=Path(bpy.data.filepath)
digest=hashlib.sha256(path.read_bytes()).hexdigest()
assert len(rig.data.bones)==594
assert len(rig.animation_data.drivers)==74
for c in rig.data.collections_all:
    print("COLLECTION",json.dumps({"name":c.name,"parent":c.parent.name if c.parent else None,"visible":c.is_visible,"solo":c.is_solo,"bones":[b.name for b in c.bones]}),flush=True)
for b in rig.pose.bones:
    if b.custom_shape:
        print("CONTROL",json.dumps({"name":b.name,"shape":b.custom_shape.name,"hidden":b.bone.hide,"collections":[c.name for c in b.bone.collections]}),flush=True)
print("COLLECTION COUNT",len(rig.data.collections_all))
print("CONTROL SHAPE COUNT",sum(bool(b.custom_shape) for b in rig.pose.bones))
assert len(rig.animation_data.drivers)==74
assert hashlib.sha256(path.read_bytes()).hexdigest()==digest
print("CHARACTER FILE UNCHANGED")
print("FIGDEN VISIBILITY INVENTORY COMPLETED")
