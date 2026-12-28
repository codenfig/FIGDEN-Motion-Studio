"""Explicit, undoable production utilities; no external dependencies."""
import bpy
from mathutils import Vector
from .rigging import find_armature
from .sequence import generate_sequence

def rig_for(context):
    rig = find_armature(context.scene.figden_settings.character or context.active_object)
    if not rig:
        raise ValueError('Select an armature')
    return rig

class FIGDEN_OT_travel(bpy.types.Operator):
    bl_idname = 'figden.travel'
    bl_label = 'Animate Character Travel'
    bl_options = {'REGISTER','UNDO'}
    def execute(self, context):
        try:
            rig = rig_for(context)
            s = context.scene.figden_settings
            scene = context.scene
            if rig.parent or rig.constraints:
                raise ValueError('Travel requires an unparented, unconstrained rig')
            if rig.animation_data and (rig.animation_data.action or rig.animation_data.nla_tracks):
                raise ValueError('Use a separate parent empty or an unanimated rig for travel')
            start = scene.frame_current
            end = start + max(1,round(s.duration*scene.render.fps/scene.render.fps_base))
            base = rig.location.copy()
            rig.keyframe_insert(data_path='location',frame=start)
            rig.location = base + Vector((0,s.travel_distance,0))
            rig.keyframe_insert(data_path='location',frame=end)
            scene.frame_end = max(scene.frame_end,end)
            scene.frame_set(start)
        except Exception as exc:
            self.report({'ERROR'},str(exc))
            return {'CANCELLED'}
        return {'FINISHED'}

class FIGDEN_OT_camera(bpy.types.Operator):
    bl_idname = 'figden.stage_camera'
    bl_label = 'Create Stage Camera'
    bl_options = {'REGISTER','UNDO'}
    def execute(self, context):
        try:
            rig = rig_for(context)
            center = rig.matrix_world.translation + Vector((0,0,rig.dimensions.z*.5))
            distance = max(2,rig.dimensions.length*2)
            data = bpy.data.cameras.new('FIGDEN Stage Camera')
            cam = bpy.data.objects.new('FIGDEN Stage Camera',data)
            context.collection.objects.link(cam)
            cam.location = center + Vector((distance,-distance,distance*.35))
            cam.rotation_euler = (center-cam.location).to_track_quat('-Z','Y').to_euler()
            context.scene.camera = cam
        except Exception as exc:
            self.report({'ERROR'},str(exc))
            return {'CANCELLED'}
        return {'FINISHED'}

class FIGDEN_OT_multi(bpy.types.Operator):
    bl_idname = 'figden.multi_sequence'
    bl_label = 'Choreograph Selected Rigs'
    bl_options = {'REGISTER','UNDO'}
    def execute(self, context):
        s = context.scene.figden_settings
        rigs = [o for o in context.selected_objects if o.type=='ARMATURE']
        if not rigs:
            self.report({'ERROR'},'Select armatures')
            return {'CANCELLED'}
        completed = []
        try:
            for rig in rigs:
                generate_sequence(context.scene,rig,[(s.preset,s.duration)],s.intensity,s.transition)
                completed.append(rig.name)
        except Exception as exc:
            self.report({'WARNING'},f'Completed {len(completed)} rigs before error: {exc}')
            return {'FINISHED'} if completed else {'CANCELLED'}
        self.report({'INFO'},f'Animated {len(completed)} rigs')
        return {'FINISHED'}

class FIGDEN_OT_export(bpy.types.Operator):
    bl_idname = 'figden.export_scene'
    bl_label = 'Export Animation Scene'
    filepath: bpy.props.StringProperty(subtype='FILE_PATH')
    format: bpy.props.EnumProperty(items=[('FBX','FBX',''),('GLB','glTF Binary','')])
    def invoke(self,context,event):
        context.window_manager.fileselect_add(self)
        return {'RUNNING_MODAL'}
    def execute(self,context):
        try:
            if self.format=='FBX':
                return bpy.ops.export_scene.fbx(filepath=bpy.path.ensure_ext(self.filepath,'.fbx'),bake_anim=True)
            return bpy.ops.export_scene.gltf(filepath=bpy.path.ensure_ext(self.filepath,'.glb'),export_format='GLB',export_animations=True)
        except Exception as exc:
            self.report({'ERROR'},str(exc))
            return {'CANCELLED'}

class FIGDEN_PT_stage(bpy.types.Panel):
    bl_label = 'Stage and Export'
    bl_idname = 'FIGDEN_PT_stage'
    bl_space_type = 'VIEW_3D'
    bl_region_type = 'UI'
    bl_category = 'FIGDEN'
    def draw(self,context):
        col = self.layout.column()
        col.prop(context.scene.figden_settings,'travel_distance')
        col.operator('figden.travel')
        col.operator('figden.stage_camera')
        col.operator('figden.multi_sequence')
        col.operator('figden.export_scene',text='Export FBX').format='FBX'
        col.operator('figden.export_scene',text='Export GLB').format='GLB'

CLASSES = (FIGDEN_OT_travel,FIGDEN_OT_camera,FIGDEN_OT_multi,FIGDEN_OT_export,FIGDEN_PT_stage)
