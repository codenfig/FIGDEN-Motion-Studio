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
    assert "FINISHED" in bpy.ops.figden.pro_adopt_character()
    assert s.character == rig
    assert rig.animation_data.action == action
    bpy.ops.mesh.primitive_cube_add()
    mesh = bpy.context.object
    modifier = mesh.modifiers.new("Armature", "ARMATURE")
    modifier.object = rig
    assert "FINISHED" in bpy.ops.figden.pro_adopt_character()
    assert s.character == rig and s.source_mesh == mesh
    assert rig.animation_data.action == action
    print("PRO CHARACTER SMOKE PASSED")
finally:
    addon.unregister()
