"""Verify experimental Character Studio registration and preflight rejection."""
import sys
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import bpy
import figden_motion_studio as addon
from figden_motion_studio import pro_character as studio

addon.register()
try:
    bpy.ops.object.armature_add()
    rig = bpy.context.object
    rig.pose.bones[0].keyframe_insert(data_path="location", frame=1)
    action = rig.animation_data.action
    before = set(bpy.context.scene.objects)
    active = bpy.context.view_layer.objects.active
    settings = bpy.context.scene.figden_settings
    character = settings.character
    source_mesh = settings.source_mesh
    op = bpy.ops.figden.pro_create_rigged_human
    assert op.get_rna_type()
    assert studio.available("mpfb", "create_human") is None
    assert "CANCELLED" in op()
    assert set(bpy.context.scene.objects) == before
    assert rig.animation_data.action == action
    assert bpy.context.view_layer.objects.active == active
    assert settings.character == character and settings.source_mesh == source_mesh

    # Exercise the occupied-scene guard independently of external extensions.
    calls = []
    class FakeOperator:
        def poll(self):
            calls.append("poll")
            return True
        def __call__(self, *args):
            calls.append("execute")
            return {"FINISHED"}
    fake_settings = SimpleNamespace(limbs=[], armature=None)
    fake_context = SimpleNamespace(mode="OBJECT", scene=SimpleNamespace(
        rigger_quick=fake_settings, objects=[rig]))
    messages = []
    receiver = SimpleNamespace(report=lambda level, msg: messages.append(msg))
    with patch.object(studio, "available", return_value=FakeOperator()):
        result = studio.FIGDEN_OT_pro_create_rigged_human.execute(receiver, fake_context)
        assert result == {"CANCELLED"}
        assert not calls
        assert "without meshes or armatures" in messages[-1]
        fake_settings.limbs.append(object())
        result = studio.FIGDEN_OT_pro_create_rigged_human.execute(receiver, fake_context)
        assert result == {"CANCELLED"}
        assert not calls
        assert "empty Rigger mapping" in messages[-1]
    assert set(bpy.context.scene.objects) == before
    assert rig.animation_data.action == action
finally:
    addon.unregister()
print("PRO CHARACTER STUDIO PREFLIGHT SMOKE PASSED")
