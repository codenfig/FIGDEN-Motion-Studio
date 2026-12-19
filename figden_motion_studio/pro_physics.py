"""Non-destructive bone collision proxy visualization (not a physics solver)."""
import bpy
from .rigging import find_armature

from . import pro_visibility as visibility
import json

VIS_KEY = "FIGDEN_NATIVE_VISIBILITY"

class FIGDEN_OT_pro_visibility(bpy.types.Operator):
    bl_idname = "figden.pro_visibility"
    bl_label = "Anatomical Visibility"
    bl_options = {"REGISTER", "UNDO"}
    preset: bpy.props.EnumProperty(items=[(p,p,p) for p in (*visibility.PRESETS,"Native")])

    def execute(self, context):
        scene=context.scene
        rig=scene.objects.get(scene.get("FIGDEN_CONTROL_RIG",""))
        if rig is None or rig != context.active_object:
            self.report({"ERROR"}, "Select the anatomical control rig")
            return {"CANCELLED"}
        try:
            if VIS_KEY in rig:
                saved=json.loads(rig[VIS_KEY])
                if self.preset=="Native":
                    visibility.restore_native(scene,rig,saved)
                    del rig[VIS_KEY]
                else:
                    visibility.switch_preset(scene,rig,self.preset,saved)
            elif self.preset!="Native":
                saved=visibility.apply_preset(scene,rig,self.preset)
                try:
                    rig[VIS_KEY]=json.dumps(saved)
                except Exception:
                    visibility.restore_native(scene,rig,saved)
                    raise
        except Exception as exc:
            self.report({"ERROR"},str(exc))
            return {"CANCELLED"}
        return {"FINISHED"}

class FIGDEN_OT_pro_snap(bpy.types.Operator):
    bl_idname = "figden.pro_snap"
    bl_label = "Safe Static IK/FK Switch"
    bl_options = {"REGISTER", "UNDO"}
    limb: bpy.props.EnumProperty(items=[(n,n,n) for n in ("hand_ik.L","hand_ik.R","foot_ik.L","foot_ik.R")])
    to_ik: bpy.props.BoolProperty(default=True)

    def execute(self, context):
        import importlib
        from .pro_arm_snap import snap_with_arm_fallback
        scene=context.scene
        rig=context.object
        mesh=scene.objects.get("Human")
        try:
            if (scene.get("FIGDEN_VERSION")!="4.6" or rig is None or
                rig.name!=scene.get("FIGDEN_CONTROL_RIG") or rig.type!="ARMATURE" or
                len(rig.data.bones)!=594 or context.mode!="POSE" or mesh is None):
                raise ValueError("Select the V4.6 control rig in Pose Mode")
            limbs=importlib.import_module("bl_ext.user_default.rigger.utils").get_meta(rig)["limbs"]
            indices=[i for i,l in enumerate(limbs) if l["prop_bone"]==self.limb]
            if len(indices)!=1:
                raise ValueError("Unexpected limb mapping")
            result=snap_with_arm_fallback(context,rig,mesh,indices[0],self.to_ik)
            if not result["accepted"]:
                raise ValueError("Switch rejected; pose restored")
        except Exception as exc:
            self.report({"WARNING"},str(exc))
            return {"CANCELLED"}
        self.report({"INFO"},f"Switch accepted; mesh error {result['max_error']:.6g}")
        return {"FINISHED"}

TAG = "figden_pro_proxy"

class FIGDEN_OT_pro_proxies(bpy.types.Operator):
    bl_idname = "figden.pro_create_proxies"
    bl_label = "Create Bone Collision Guides"
    bl_options = {"REGISTER", "UNDO"}

    def execute(self, context):
        rig = find_armature(context.scene.figden_settings.character or context.active_object)
        if not rig or rig.mode != "OBJECT":
            self.report({"ERROR"}, "Select a rig in Object Mode")
            return {"CANCELLED"}
        if any(o.get(TAG) and o.parent == rig for o in context.scene.objects):
            self.report({"WARNING"}, "Remove existing guides first")
            return {"CANCELLED"}
        created = []
        try:
            for bone in rig.data.bones:
                if not bone.use_deform or bone.length <= 0.00001:
                    continue
                obj = bpy.data.objects.new("FIGDEN Guide " + bone.name, None)
                created.append(obj)
                context.scene.collection.objects.link(obj)
                obj[TAG] = True
                obj.parent = rig
                obj.parent_type = "BONE"
                obj.parent_bone = bone.name
                obj.empty_display_type = "CUBE"
                obj.empty_display_size = 1
                obj.location = (0, -bone.length / 2, 0)
                obj.scale = (bone.length * .15, bone.length / 2, bone.length * .15)
                obj.hide_render = True
            if not created:
                raise ValueError("No deform bones found")
        except Exception as exc:
            for obj in created:
                bpy.data.objects.remove(obj, do_unlink=True)
            self.report({"ERROR"}, str(exc))
            return {"CANCELLED"}
        self.report({"INFO"}, f"Created {len(created)} visual guides; no collision simulation")
        return {"FINISHED"}

class FIGDEN_OT_pro_remove_proxies(bpy.types.Operator):
    bl_idname = "figden.pro_remove_proxies"
    bl_label = "Remove Bone Collision Guides"
    bl_options = {"REGISTER", "UNDO"}

    def execute(self, context):
        rig = find_armature(context.scene.figden_settings.character or context.active_object)
        if not rig:
            return {"CANCELLED"}
        for obj in list(context.scene.objects):
            if obj.type == "EMPTY" and obj.get(TAG) and obj.parent == rig and not obj.children:
                bpy.data.objects.remove(obj, do_unlink=True)
        return {"FINISHED"}

class FIGDEN_PT_pro_physics(bpy.types.Panel):
    bl_idname = "FIGDEN_PT_pro_physics"
    bl_label = "Physics Studio (Preview)"
    bl_space_type = "VIEW_3D"
    bl_region_type = "UI"
    bl_category = "FIGDEN Pro"

    def draw(self, context):
        box=self.layout.box()
        box.label(text="Anatomical Control Visibility")
        for pair in (("Body","Face"),("Hands","Feet"),("Root","Full Rig")):
            row=box.row(align=True)
            for preset in pair:
                row.operator("figden.pro_visibility",text=preset).preset=preset
        box.operator("figden.pro_visibility",text="Restore Native Visibility").preset="Native"
        box=self.layout.box()
        box.label(text="Static IK/FK (No animation)")
        for limb,label in (("hand_ik.L","Left Arm"),("hand_ik.R","Right Arm"),("foot_ik.L","Left Leg"),("foot_ik.R","Right Leg")):
            box.label(text=label)
            row=box.row(align=True)
            for direction,label in ((True,"FK to IK"),(False,"IK to FK")):
                op=row.operator("figden.pro_snap",text=label)
                op.limb=limb
                op.to_ik=direction
        self.layout.label(text="Visual guides only")
        self.layout.operator("figden.pro_create_proxies")
        self.layout.operator("figden.pro_remove_proxies")

CLASSES = (FIGDEN_OT_pro_snap, FIGDEN_OT_pro_visibility, FIGDEN_OT_pro_proxies, FIGDEN_OT_pro_remove_proxies, FIGDEN_PT_pro_physics)
