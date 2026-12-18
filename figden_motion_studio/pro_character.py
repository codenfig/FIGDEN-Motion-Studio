"""Adopt a selected existing character without changing its rig or animation."""
import bpy
from .rigging import find_armature

class FIGDEN_OT_pro_adopt(bpy.types.Operator):
    bl_idname = "figden.pro_adopt_character"
    bl_label = "Adopt Selected Character"
    bl_options = {"REGISTER", "UNDO"}

    def execute(self, context):
        obj = context.active_object
        rig = find_armature(obj) if obj else None
        if not rig or rig.type != "ARMATURE":
            self.report({"ERROR"}, "Select an existing rig or its bound mesh")
            return {"CANCELLED"}
        s = context.scene.figden_settings
        s.character = rig
        s.source_mesh = obj if obj.type == "MESH" else None
        s.rig_result = f"Adopted {rig.name}; validate semantic mapping before animation"
        self.report({"INFO"}, s.rig_result)
        return {"FINISHED"}

class FIGDEN_PT_pro_character(bpy.types.Panel):
    bl_idname = "FIGDEN_PT_pro_character"
    bl_label = "Character Studio"
    bl_space_type = "VIEW_3D"
    bl_region_type = "UI"
    bl_category = "FIGDEN Pro"

    def draw(self, context):
        self.layout.label(text="Create human in MPFB2 or rig in Rigger")
        self.layout.label(text="Then select the resulting rig or mesh")
        self.layout.operator("figden.pro_adopt_character")
        self.layout.operator("figden.validate_rig")
        self.layout.label(text="External generation is not automated")

CLASSES = (FIGDEN_OT_pro_adopt, FIGDEN_PT_pro_character)
