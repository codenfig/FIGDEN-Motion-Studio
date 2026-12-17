"""Run with Blender --background --factory-startup --python-exit-code 1."""
import sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
import bpy
import figden_motion_studio as addon
from figden_motion_studio.motion_path import sample_curve

addon.register()
try:
    scene = bpy.context.scene
    scene.render.fps = 30
    scene.render.fps_base = 1
    scene.unit_settings.scale_length = 1
    scene.frame_start = 1
    scene.frame_end = 250
    bpy.ops.object.armature_add()
    rig = bpy.context.object
    scene.figden_settings.character = rig
    bone = rig.pose.bones[0]
    bone.rotation_mode = 'XYZ'
    for frame,angle in ((1,0),(16,.2),(31,0)):
        bone.rotation_euler.x = angle
        bone.keyframe_insert(data_path='rotation_euler',frame=frame)
    source = rig.animation_data.action
    assert 'FINISHED' in bpy.ops.figden.create_walk_path()
    curve = scene.figden_settings.navigation_curve
    path = sample_curve(curve)
    assert path.closed and 8 < path.length < 12
    assert 'FINISHED' in bpy.ops.figden.bake_walk_path(repeat_walk=True,terrain=False,obstacle=False)
    assert rig.parent and rig.parent.get('figden_navigation')
    assert any(s.action == source for t in rig.animation_data.nla_tracks for s in t.strips)
    scene.frame_set(1)
    bpy.context.view_layer.update()
    a = rig.matrix_world.translation.copy()
    scene.frame_set(31)
    bpy.context.view_layer.update()
    b = rig.matrix_world.translation.copy()
    assert (b-a).length > .8
    print('NAVIGATION SMOKE PASSED')
finally:
    addon.unregister()
