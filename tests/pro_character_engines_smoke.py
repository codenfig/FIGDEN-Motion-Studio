"""Optional adapters must fail safely without installed dependencies."""
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import bpy
import figden_motion_studio as addon
from figden_motion_studio.pro_character import available

addon.register()
try:
    bpy.ops.object.armature_add()
    rig = bpy.context.object
    rig.pose.bones[0].keyframe_insert(data_path="location", frame=1)
    action = rig.animation_data.action
    before = set(bpy.context.scene.objects)
    assert available("mpfb", "create_human") is None
    assert available("rigger", "quick_rig_guess") is None
    assert "CANCELLED" in bpy.ops.figden.pro_create_human()
    assert "CANCELLED" in bpy.ops.figden.pro_prepare_rigger()
    assert set(bpy.context.scene.objects) == before
    assert rig.animation_data.action == action
    assert "FINISHED" in bpy.ops.figden.pro_adopt_character()
finally:
    addon.unregister()
print("PRO CHARACTER ENGINES ABSENCE SMOKE PASSED")
