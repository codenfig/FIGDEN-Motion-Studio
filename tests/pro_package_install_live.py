"""Run with factory startup and isolated user scripts; never saves."""
import bpy, addon_utils, os, sys, shutil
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
# Blender 4.5 addon_remove calls context.area.tag_redraw in background.
installed=profile/"addons"/"figden_motion_studio"
assert installed.resolve()==Path(addon.__file__).resolve().parent
assert installed.is_dir() and not installed.is_symlink()
shutil.rmtree(installed)
addon_utils.modules(refresh=True)
assert not any(m.__name__=="figden_motion_studio" for m in addon_utils.modules())
assert not (profile/"addons"/"figden_motion_studio").exists()
print("ISOLATED PACKAGE FILESYSTEM REMOVE PASS (headless)")
