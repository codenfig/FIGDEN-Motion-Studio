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



class FIGDEN_OT_pro_create_rigged_human(bpy.types.Operator):
    bl_idname = "figden.pro_create_rigged_human"
    bl_label = "Create Rigged Human (Experimental)"
    bl_options = {"REGISTER", "UNDO"}

    def execute(self, context):
        from .pro_rigger_adapter import inspect_rig
        settings = getattr(context.scene, "rigger_quick", None)
        ops = [available(ns, name) for ns, name in (
            ("mpfb", "create_human"), ("mpfb", "add_standard_rig"),
            ("rigger", "quick_rig_guess"), ("rigger", "quick_rig"))]
        if context.mode != "OBJECT" or settings is None or any(op is None for op in ops):
            self.report({"WARNING"}, "Enable MPFB2 and Rigger; use Object Mode")
            return {"CANCELLED"}
        if len(settings.limbs) or settings.armature is not None:
            self.report({"WARNING"}, "Use a fresh scene with empty Rigger mapping")
            return {"CANCELLED"}
        if any(o.type in {"MESH", "ARMATURE"} for o in context.scene.objects):
            self.report({"WARNING"}, "Experimental workflow requires a scene without meshes or armatures")
            return {"CANCELLED"}
        flags = dict(mode="PRESERVE", delete_source=False, bake=False, hide_base=False)
        if any(not hasattr(settings, k) for k in flags):
            self.report({"WARNING"}, "Unsupported Rigger settings")
            return {"CANCELLED"}
        before = {o.as_pointer() for o in bpy.data.objects}
        previous = {k: getattr(settings, k) for k in flags}
        stage = "human creation"
        try:
            def run(op):
                if not op.poll() or "FINISHED" not in op("EXEC_DEFAULT"):
                    raise RuntimeError("External operator did not finish")
            run(ops[0])
            human = context.active_object
            if not human or human.type != "MESH" or human.as_pointer() in before:
                raise RuntimeError("Expected a new human mesh")
            stage = "standard skeleton"
            run(ops[1])
            source = find_armature(human)
            if not source or source.as_pointer() in before:
                raise RuntimeError("Expected a newly bound skeleton")
            stage = "limb mapping"
            settings.armature = source
            run(ops[2])
            if len(settings.limbs) != 6:
                raise RuntimeError("Expected six mapped limbs")
            for k, v in flags.items():
                setattr(settings, k, v)
            stage = "control rig generation"
            run(ops[3])
            stage = "control rig validation"
            candidates = [o for o in context.scene.objects
                          if o.as_pointer() not in before and o != source
                          and inspect_rig(o) is not None]
            if len(candidates) != 1 or find_armature(human) != source:
                raise RuntimeError("Ambiguous control rig or changed mesh binding")
            rig = candidates[0]
            if not any(c.target == rig for b in source.pose.bones
                       for c in b.constraints if hasattr(c, "target")):
                raise RuntimeError("No source-to-control constraint link")
            context.view_layer.objects.active = rig
            rig.select_set(True)
            # Do not enable generic FIGDEN animation against an unverified adapter.
            self.report({"INFO"}, "Control rig created; review before animation")
            return {"FINISHED"}
        except Exception as exc:
            self.report({"ERROR"}, f"{stage}: {exc}. Partial objects may remain; inspect or undo.")
            # External operators may have changed data; preserve it for inspection/undo.
            return {"FINISHED"} if any(o.as_pointer() not in before for o in bpy.data.objects) else {"CANCELLED"}
        finally:
            for k, v in previous.items():
                setattr(settings, k, v)



class FIGDEN_OT_pro_create_anatomical(bpy.types.Operator):
    """Create an independent project from the validated local anatomical template."""
    bl_idname = "figden.pro_create_anatomical"
    bl_label = "Create Professional Anatomical Human"
    filepath: bpy.props.StringProperty(name="Validated template", subtype="FILE_PATH")

    def invoke(self, context, event):
        from pathlib import Path
        self.filepath = str(Path.home() / "Documents/Blenders/FIGDEN-Pro-Human-V4.6-Absolute-Advanced.blend")
        return context.window_manager.invoke_props_dialog(self, width=560)

    def draw(self, context):
        self.layout.prop(self, "filepath")
        self.layout.label(text="Creates a separate project copy and opens it.")
        self.layout.label(text="Save your current work before continuing.")

    def execute(self, context):
        import hashlib
        import tempfile
        from pathlib import Path
        if bpy.data.is_dirty:
            self.report({"WARNING"}, "Save your current project before creating a new character project")
            return {"CANCELLED"}
        source = Path(bpy.path.abspath(self.filepath)).expanduser()
        try:
            data = source.read_bytes()
            if hashlib.sha256(data).hexdigest() != "1142d6a5bee5649c308221ddb52d444c70e88435a05e346b0636275cabb6e89e":
                raise ValueError("Template does not match the validated V4.6 fixture")
            folder = Path.home() / "Documents" / "Blenders" / "FIGDEN-Characters"
            folder.mkdir(parents=True, exist_ok=True)
            with tempfile.NamedTemporaryFile(dir=folder, prefix="FIGDEN-Human-", suffix=".blend", delete=False) as target:
                target.write(data)
                destination = target.name
            return bpy.ops.wm.open_mainfile(filepath=destination, load_ui=False, use_scripts=False)
        except (OSError, ValueError, RuntimeError) as exc:
            self.report({"ERROR"}, str(exc))
            return {"CANCELLED"}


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
        self.layout.operator("figden.pro_create_anatomical")
        self.layout.operator("figden.pro_create_rigged_human")
        self.layout.label(text="Use a fresh scene without meshes")
        self.layout.operator("figden.pro_create_human")
        self.layout.operator("figden.pro_prepare_rigger")
        self.layout.label(text="Review and run Quick Rig in Rigger")

CLASSES = (FIGDEN_OT_pro_adopt, FIGDEN_OT_pro_create_human, FIGDEN_OT_pro_prepare_rigger, FIGDEN_OT_pro_create_rigged_human, FIGDEN_OT_pro_create_anatomical, FIGDEN_PT_pro_character)
