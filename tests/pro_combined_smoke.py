"""Check coexistence of Pro operators on the same animated character."""
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import bpy
import figden_motion_studio as addon

addon.register()
try:
    bpy.ops.object.armature_add()
    rig = bpy.context.object
    rig.pose.bones[0].keyframe_insert(data_path="location", frame=1)
    action = rig.animation_data.action
    assert "FINISHED" in bpy.ops.figden.pro_adopt_character()
    assert "FINISHED" in bpy.ops.figden.pro_create_proxies()
    assert any(o.get("figden_pro_proxy") and o.parent == rig for o in bpy.context.scene.objects)
    assert "FINISHED" in bpy.ops.figden.pro_remove_proxies()
    assert not any(o.get("figden_pro_proxy") for o in bpy.context.scene.objects)
    assert rig.animation_data.action == action
    assert bpy.context.scene.figden_settings.character == rig
finally:
    addon.unregister()
assert not hasattr(bpy.types.Scene, "figden_settings")
addon.register()
addon.unregister()
print("PRO COMBINED SMOKE PASSED")
