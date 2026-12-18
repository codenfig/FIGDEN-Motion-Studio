import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import bpy
import figden_motion_studio as addon

addon.register()
try:
    bpy.ops.object.armature_add()
    rig = bpy.context.object
    bone = rig.pose.bones[0]
    bone.keyframe_insert(data_path="location", frame=1)
    action = rig.animation_data.action
    s = bpy.context.scene.figden_settings
    s.character = rig
    assert "FINISHED" in bpy.ops.figden.pro_create_proxies()
    guides = [o for o in bpy.context.scene.objects if o.get("figden_pro_proxy")]
    assert len(guides) == 1
    assert guides[0].parent == rig and guides[0].parent_type == "BONE"
    assert guides[0].hide_render
    assert "FINISHED" in bpy.ops.figden.pro_remove_proxies()
    assert not any(o.get("figden_pro_proxy") for o in bpy.context.scene.objects)
    assert rig.animation_data.action == action
    print("PRO PHYSICS SMOKE PASSED")
finally:
    addon.unregister()
