"""Non-destructive Pro workflow entry point; existing FIGDEN panels remain."""
import bpy
from .pro_dependencies import discover

class FIGDEN_PT_pro_home(bpy.types.Panel):
    bl_idname = "FIGDEN_PT_pro_home"
    bl_label = "FIGDEN Pro | Workflow"
    bl_space_type = "VIEW_3D"
    bl_region_type = "UI"
    bl_category = "FIGDEN Pro"

    def draw(self, context):
        s = context.scene.figden_settings
        layout = self.layout
        layout.label(text="Development preview")
        layout.prop(s, "character")
        for title, operators in (
            ("Character", ("figden.detect_character", "figden.create_rig", "figden.bind_mesh", "figden.validate_rig")),
            ("Animation", ("figden.generate_motion", "figden.fast_preview")),
            ("Navigation", ("figden.follow_path_simple",)),
        ):
            box = layout.box()
            box.label(text=title)
            for operator in operators:
                box.operator(operator)
        layout.label(text="Full tools remain in FIGDEN tab")

class FIGDEN_PT_pro_dependencies(bpy.types.Panel):
    bl_idname = "FIGDEN_PT_pro_dependencies"
    bl_label = "Integration status"
    bl_space_type = "VIEW_3D"
    bl_region_type = "UI"
    bl_category = "FIGDEN Pro"
    bl_options = {"DEFAULT_CLOSED"}

    def draw(self, context):
        s = context.scene.figden_settings
        self.layout.prop(s, "rhubarb_path")
        for name, status in discover(context.preferences.addons.keys(), bpy.path.abspath(s.rhubarb_path) if s.rhubarb_path else ""):
            box = self.layout.box()
            box.label(text=name)
            box.label(text=status)
        self.layout.label(text="Detection is not compatibility testing")

CLASSES = (FIGDEN_PT_pro_home, FIGDEN_PT_pro_dependencies)
