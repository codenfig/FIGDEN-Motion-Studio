"""Disposable rollback test; real transaction with stubbed music and baking."""
import bpy, hashlib, importlib, sys
from pathlib import Path
from unittest.mock import patch
repo=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(repo))
import figden_motion_studio as addon
assert Path(addon.__file__).resolve()==repo/"figden_motion_studio/__init__.py"
dance=importlib.import_module("figden_motion_studio.dance")
scene=bpy.context.scene
rig=bpy.data.objects[scene["FIGDEN_CONTROL_RIG"]]
path=Path(bpy.data.filepath)
digest=hashlib.sha256(path.read_bytes()).hexdigest()
def signature():
    return sorted((f.data_path,f.array_index,f.driver.type,f.driver.expression,
        [(v.name,v.type,[(t.id.name if t.id else "",t.data_path,t.bone_target)
        for t in v.targets]) for v in f.driver.variables])
        for f in rig.animation_data.drivers)
native=signature()
assert len(native)==74
assert rig.animation_data.action is None
assert not rig.animation_data.nla_tracks
settings=scene.figden_settings
timeline=lambda:(scene.frame_start,scene.frame_end,scene.frame_current,scene.frame_subframe,scene.sync_mode)
values=lambda:(settings.motion,settings.bpm,settings.beat_phase)
before=timeline(),values()
# A second disposable performer forces failure after first generated Action.
data=bpy.data.armatures.new("FIGDEN rollback probe")
probe=bpy.data.objects.new("FIGDEN rollback probe",data)
scene.collection.objects.link(probe)
assert probe.animation_data is None
class InjectedFailure(Exception): pass
created=[]
def bake(context,obj,valid,plan,seed):
    if obj==probe:
        probe.animation_data_create()
        raise InjectedFailure("second performer")
    action=bpy.data.actions.new("FIGDEN rollback candidate")
    action.slots.new("OBJECT",rig.name)
    created.append(action.name)
    return action
try:
    for with_action in (False,True):
        original=None
        if with_action:
            original=bpy.data.actions.new("FIGDEN rollback original")
            slot=original.slots.new("OBJECT",rig.name)
            rig.animation_data.action=original
            rig.animation_data.action_slot=slot
        try:
            with patch.object(dance,"validate_dancer",return_value={}), patch.object(dance,"prepare_music",return_value=({"duration":1,"end":24},None)), patch.object(dance,"bake_dance",side_effect=bake):
                try:
                    dance.dance_many(bpy.context,[rig,probe])
                except InjectedFailure:
                    pass
                else:
                    raise AssertionError("Expected injected failure")
            assert signature()==native
            assert rig.animation_data.action==original
            if original:
                assert rig.animation_data.action_slot==slot
            assert probe.animation_data is None
            assert (timeline(),values())==before
            assert all(bpy.data.actions.get(n) is None for n in created)
            print("ROLLBACK CASE PASSED",with_action,flush=True)
        finally:
            rig.animation_data.action=None
            if original:
                bpy.data.actions.remove(original)
finally:
    bpy.data.objects.remove(probe,do_unlink=True)
    bpy.data.armatures.remove(data)
assert signature()==native
assert hashlib.sha256(path.read_bytes()).hexdigest()==digest
print("NATIVE DRIVERS PRESERVED",len(native))
print("CHARACTER FILE UNCHANGED")
print("FIGDEN DANCE ROLLBACK REGRESSION PASSED")
