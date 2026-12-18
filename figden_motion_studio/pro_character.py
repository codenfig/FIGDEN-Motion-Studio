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


def available(namespace, name):
    try:
        op = getattr(getattr(bpy.ops, namespace), name)
        op.get_rna_type()
        return op
    except (AttributeError, RuntimeError, KeyError):
        return None


class FIGDEN_OT_pro_create_human(bpy.types.Operator):
    bl_idname = "figden.pro_create_human"
    bl_label = "Create Human with MPFB2"
    bl_options = {"REGISTER", "UNDO"}

    def execute(self, context):
        op = available("mpfb", "create_human")
        if op is None or context.mode != "OBJECT" or not op.poll():
            self.report({"WARNING"}, "Enable MPFB2 and use Object Mode")
            return {"CANCELLED"}
        before = {o.as_pointer() for o in context.scene.objects}
        try:
            result = op("EXEC_DEFAULT")
        except RuntimeError as exc:
            self.report({"ERROR"}, str(exc))
            return {"CANCELLED"}
        obj = context.active_object
        if "FINISHED" not in result or not obj or obj.type != "MESH" or obj.as_pointer() in before:
            self.report({"WARNING"}, "MPFB did not return a new active mesh; inspect scene")
            return {"CANCELLED"}
        self.report({"INFO"}, "Human created; rig it before adopting into FIGDEN")
        return {"FINISHED"}


class FIGDEN_OT_pro_prepare_rigger(bpy.types.Operator):
    bl_idname = "figden.pro_prepare_rigger"
    bl_label = "Prepare Rigger Limb Mapping"
    bl_options = {"REGISTER", "UNDO"}

    def execute(self, context):
        op = available("rigger", "quick_rig_guess")
        settings = getattr(context.scene, "rigger_quick", None)
        rig = find_armature(context.active_object) if context.active_object else None
        if op is None or settings is None or rig is None or rig.type != "ARMATURE" or context.mode != "OBJECT":
            self.report({"WARNING"}, "Enable Rigger and select a skeleton in Object Mode")
            return {"CANCELLED"}
        if len(settings.limbs):
            self.report({"WARNING"}, "Review or clear existing limb mapping in Rigger first")
            return {"CANCELLED"}
        settings.armature = rig
        if not op.poll():
            return {"CANCELLED"}
        try:
            result = op("EXEC_DEFAULT")
        except RuntimeError as exc:
            self.report({"ERROR"}, str(exc))
            return {"CANCELLED"}
        if "FINISHED" not in result or not len(settings.limbs):
            self.report({"WARNING"}, "No usable limb mapping; inspect Rigger")
            return {"CANCELLED"}
        self.report({"INFO"}, "Review limb mapping and save a copy before Quick Rig")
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
        self.layout.operator("figden.pro_create_human")
        self.layout.operator("figden.pro_prepare_rigger")
        self.layout.label(text="Review and run Quick Rig in Rigger")

CLASSES = (FIGDEN_OT_pro_adopt, FIGDEN_OT_pro_create_human, FIGDEN_OT_pro_prepare_rigger, FIGDEN_PT_pro_character)
