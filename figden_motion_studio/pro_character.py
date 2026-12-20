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



class FIGDEN_OT_pro_create_external_rigged_human(bpy.types.Operator):
    bl_idname = "figden.pro_create_external_rigged_human"
    bl_label = "Create Rigged Human with MPFB2 and Rigger"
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
    """Append the pinned anatomical character into the current project."""
    bl_idname = "figden.pro_create_anatomical"
    bl_label = "Create Professional Anatomical Human"
    bl_options = {"REGISTER", "UNDO"}

    def execute(self, context):
        return append_anatomical(self, context)


def present_anatomical(context, rig, human, native):
    """Presentation only: do not modify rest transforms, weights or drivers."""
    from mathutils import Vector, Quaternion
    import math
    skin = (0.32, 0.15, 0.075, 1.0)
    human.color = skin
    # The pinned asset may have empty material slots; fill only empty slots.
    if not human.data.materials or any(m is None for m in human.data.materials):
        material = bpy.data.materials.new("FIGDEN Skin")
        material.diffuse_color = skin
        material.use_nodes = True
        shader = material.node_tree.nodes.get("Principled BSDF")
        shader.inputs["Base Color"].default_value = skin
        shader.inputs["Roughness"].default_value = 0.55
        if not human.data.materials:
            human.data.materials.append(material)
        else:
            for i, existing in enumerate(human.data.materials):
                if existing is None:
                    human.data.materials[i] = material
    native.hide_set(True)
    rig.show_in_front = True
    rig.hide_set(False)
    from .pro_visibility import BODY
    for collection in rig.data.collections:
        collection.is_visible = collection.name in BODY
    for bone in rig.data.bones:
        name = bone.name.lower()
        rgb = ((0.15, 0.45, 0.95) if name.endswith(".l") else
               (0.9, 0.12, 0.12) if name.endswith(".r") else
               (0.95, 0.65, 0.12))
        bone.color.palette = "CUSTOM"
        bone.color.custom.normal = rgb
        bone.color.custom.select = tuple(min(1.0, c * 0.6 + 0.4) for c in rgb)
        bone.color.custom.active = (1.0, 0.9, 0.5)
        bone.select = False
    context.view_layer.update()
    # Background creation remains in Object Mode for scripting.
    if context.area is None or context.area.type != "VIEW_3D":
        return
    space = context.space_data
    region = space.region_3d
    points = [human.matrix_world @ Vector(p) for p in human.bound_box]
    low = Vector(tuple(min(p[i] for p in points) for i in range(3)))
    high = Vector(tuple(max(p[i] for p in points) for i in range(3)))
    space.shading.type = "SOLID"
    space.shading.color_type = "OBJECT"
    region.view_rotation = Quaternion((1, 0, 0), math.pi / 2)
    region.view_perspective = "ORTHO"
    region.view_location = (low + high) / 2
    region.view_distance = max((high - low).length * 1.4, 0.1)
    if bpy.ops.object.mode_set.poll():
        bpy.ops.object.mode_set(mode="POSE")


def append_anatomical(self, context):
    import hashlib
    from pathlib import Path
    from .pro_validation import validate_anatomical
    scene = context.scene
    if context.mode != "OBJECT" or any(k.startswith("FIGDEN_") for k in scene.keys()):
        self.report({"WARNING"}, "Use Object Mode in a scene without existing anatomical metadata")
        return {"CANCELLED"}
    source = Path(__file__).resolve().parent / "assets/characters/Professional_Human.blend"
    before = set(bpy.data.objects)
    before_scenes = set(bpy.data.scenes)
    before_collections = set(bpy.data.collections)
    selected = list(context.selected_objects)
    active = context.view_layer.objects.active
    settings = scene.figden_settings
    old_settings = (settings.character, settings.source_mesh, settings.rig_result)
    added_keys = []
    try:
        if hashlib.sha256(source.read_bytes()).hexdigest() != "1142d6a5bee5649c308221ddb52d444c70e88435a05e346b0636275cabb6e89e":
            raise ValueError("Bundled anatomical asset checksum mismatch")
        with bpy.data.libraries.load(str(source), link=False) as (src, dst):
            if len(src.scenes) != 1:
                raise ValueError("Expected one template scene")
            collisions = set(src.objects).intersection(bpy.data.objects.keys())
            if collisions:
                raise ValueError("Template object name collision: " + ", ".join(sorted(collisions)))
            dst.scenes = list(src.scenes)
        template = dst.scenes[0]
        if template is None:
            raise ValueError("Template scene failed to load")
        rig = template.objects.get(template.get("FIGDEN_CONTROL_RIG", ""))
        human = template.objects.get("Human")
        validate_anatomical(template, rig, human)
        for child in list(template.collection.children):
            scene.collection.children.link(child)
        for obj in list(template.collection.objects):
            scene.collection.objects.link(obj)
        for key in template.keys():
            if key.startswith("FIGDEN_"):
                scene[key] = template[key]
                added_keys.append(key)
        result = validate_anatomical(scene, rig, human)
        settings.character = rig
        settings.source_mesh = human
        settings.rig_result = result
        context.view_layer.update()
        for obj in context.selected_objects:
            obj.select_set(False)
        rig.hide_set(False)
        rig.select_set(True)
        context.view_layer.objects.active = rig
        bpy.data.scenes.remove(template)
        try:
            present_anatomical(context, rig, human, scene.objects["Human.rig"])
        except Exception as exc:
            self.report({"WARNING"}, "Character created; presentation incomplete: " + str(exc))
        self.report({"INFO"}, result)
        return {"FINISHED"}
    except Exception as exc:
        settings.character, settings.source_mesh, settings.rig_result = old_settings
        for key in added_keys:
            del scene[key]
        for item in list(set(bpy.data.scenes) - before_scenes):
            bpy.data.scenes.remove(item)
        for obj in list(set(bpy.data.objects) - before):
            bpy.data.objects.remove(obj, do_unlink=True)
        for item in list(set(bpy.data.collections) - before_collections):
            bpy.data.collections.remove(item)
        context.view_layer.update()
        for obj in selected:
            obj.select_set(True)
        context.view_layer.objects.active = active
        self.report({"ERROR"}, str(exc))
        return {"CANCELLED"}


class FIGDEN_OT_pro_create_rigged_human(bpy.types.Operator):
    """Use the validated built-in rig as the experimental starting point."""
    bl_idname = "figden.pro_create_rigged_human"
    bl_label = "Create Rigged Human (Experimental)"
    bl_description = "Create the same built-in anatomical base; procedural customization is not yet implemented"
    bl_options = {"REGISTER", "UNDO"}

    def execute(self, context):
        return append_anatomical(self, context)


class FIGDEN_PT_pro_character(bpy.types.Panel):
    bl_idname = "FIGDEN_PT_pro_character"
    bl_label = "Character Studio"
    bl_space_type = "VIEW_3D"
    bl_region_type = "UI"
    bl_category = "FIGDEN Pro"

    def draw(self, context):
        layout = self.layout
        layout.label(text="Built-in character (no external add-ons)")
        layout.operator("figden.pro_create_anatomical")
        layout.operator("figden.pro_create_rigged_human")
        layout.label(text="Experimental uses the same anatomical base")
        layout.operator("figden.validate_rig")
        layout.operator("figden.pro_adopt_character")
        box = layout.box()
        box.label(text="Optional external integrations")
        row = box.row()
        row.enabled = available("mpfb", "create_human") is not None
        row.operator("figden.pro_create_human")
        row = box.row()
        row.enabled = available("rigger", "quick_rig_guess") is not None
        row.operator("figden.pro_prepare_rigger")
        row = box.row()
        row.enabled = all(available(ns, name) is not None for ns, name in (
            ("mpfb", "create_human"), ("mpfb", "add_standard_rig"),
            ("rigger", "quick_rig_guess"), ("rigger", "quick_rig")))
        row.operator("figden.pro_create_external_rigged_human")


CLASSES = (FIGDEN_OT_pro_adopt, FIGDEN_OT_pro_create_human, FIGDEN_OT_pro_prepare_rigger, FIGDEN_OT_pro_create_rigged_human, FIGDEN_OT_pro_create_anatomical, FIGDEN_OT_pro_create_external_rigged_human, FIGDEN_PT_pro_character)
