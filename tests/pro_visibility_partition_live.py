"""Disposable visibility partition experiment; never saves the source blend."""
import bpy, hashlib, re
from pathlib import Path
scene=bpy.context.scene
rig=bpy.data.objects[scene["FIGDEN_CONTROL_RIG"]]
assert scene["FIGDEN_VERSION"]=="4.6"
path=Path(bpy.data.filepath)
digest=hashlib.sha256(path.read_bytes()).hexdigest()
cols=rig.data.collections
extra=cols["Extra"]
original=list(extra.bones)
visibility={c.name:c.is_visible for c in cols}
hidden={b.name:b.hide for b in rig.data.bones}
def drivers():
    return sorted((f.data_path,f.array_index,f.driver.expression) for f in rig.animation_data.drivers)
native=drivers()
assert len(native)==74 and len(hidden)==594
human=bpy.data.objects["Human"]
def snapshot():
    bpy.context.view_layer.update()
    obj=human.evaluated_get(bpy.context.evaluated_depsgraph_get())
    mesh=obj.to_mesh()
    try: return [obj.matrix_world @ v.co for v in mesh.vertices]
    finally: obj.to_mesh_clear()
baseline=snapshot()
assert len(baseline)==13380
groups={k:[] for k in ("Face","Hands","Feet","Secondary")}
for b in original:
    n=b.name
    k=("Hands" if n.startswith(("finger","metacarpal")) else
       "Feet" if re.match(r"toe[1-5]-",n) else
       "Face" if n.startswith(("jaw","special","oris","tongue","levator","eye","orbicularis","temporalis","oculi","risorius")) else "Secondary")
    groups[k].append(b)
created=[]
try:
    for k,bones in groups.items():
        name="FIGDEN "+k
        assert cols.get(name) is None
        c=cols.new(name)
        created.append(c)
        for b in bones:
            c.assign(b)
            extra.unassign(b)
        print("PARTITION",k,len(bones),flush=True)
    assert not list(extra.bones)
    presets={"Body":{"Root","Torso","Head","Arm IK","Arm FK","Leg IK","Leg FK"},
             "Face":{"FIGDEN Face"},"Hands":{"FIGDEN Hands","Arm IK","Arm FK"},
             "Feet":{"FIGDEN Feet","Leg IK","Leg FK"},"Root":{"Root"}}
    presets["Full Rig"]=presets["Body"]|{"FIGDEN "+k for k in groups}
    for name,allowed in presets.items():
        for c in cols: c.is_visible=c.name in allowed
        assert {c.name for c in cols if c.is_visible}==allowed
        assert {b.name:b.hide for b in rig.data.bones}==hidden
        assert drivers()==native
        current=snapshot()
        assert len(current)==len(baseline)
        err=max((a-b).length for a,b in zip(baseline,current))
        assert err<=1e-5,err
        print("VISIBILITY PRESET",name,"mesh error",err,flush=True)
finally:
    for b in original: extra.assign(b)
    for c in reversed(created): cols.remove(c)
    for c in cols: c.is_visible=visibility[c.name]
assert {b.name for b in extra.bones}=={b.name for b in original}
assert {c.name:c.is_visible for c in cols}==visibility
assert {b.name:b.hide for b in rig.data.bones}==hidden
assert drivers()==native
assert hashlib.sha256(path.read_bytes()).hexdigest()==digest
print("CHARACTER FILE UNCHANGED")
print("FIGDEN VISIBILITY PARTITION PASSED")
