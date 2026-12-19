"""Run with factory startup and isolated user scripts; never saves."""
import bpy, addon_utils, os, sys
from pathlib import Path
archive=Path(os.environ["FIGDEN_PACKAGE"]).resolve()
profile=Path(os.environ["BLENDER_USER_SCRIPTS"]).resolve()
assert bpy.app.version[:2]==(4,5)
assert not addon_utils.check("figden_motion_studio")[1]
assert bpy.ops.preferences.addon_install(filepath=str(archive),overwrite=False)=={"FINISHED"}
addon_utils.modules(refresh=True)
assert bpy.ops.preferences.addon_enable(module="figden_motion_studio")=={"FINISHED"}
import figden_motion_studio as addon
assert Path(addon.__file__).resolve().is_relative_to(profile)
assert addon.RELEASE_VERSION=="4.8.8-rc.1"
for name in ("pro_snap","pro_visibility","pro_action_manage","pro_animation","validate_rig"):
    getattr(bpy.ops.figden,name).get_rna_type()
print("ISOLATED PACKAGE REGISTER PASS")
assert bpy.ops.preferences.addon_disable(module="figden_motion_studio")=={"FINISHED"}
assert not addon_utils.check("figden_motion_studio")[1]
assert bpy.ops.preferences.addon_remove(module="figden_motion_studio")=={"FINISHED"}
assert not (profile/"addons"/"figden_motion_studio").exists()
print("ISOLATED PACKAGE REMOVE PASS")
