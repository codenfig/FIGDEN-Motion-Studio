"""Character-only export and render preflight for Blender 4.5."""
import bpy
import os
import json
import math
import tempfile
from .advanced import rig_for

def inspect(context):
    rig=rig_for(context)
    scene=context.scene
    meshes=[o for o in context.view_layer.objects if o.type=='MESH' and any(m.type=='ARMATURE' and m.object==rig for m in o.modifiers)]
    errors=[]
    warnings=[]
    if not meshes: errors.append('No bound meshes in view layer')
    if rig.data.pose_position!='POSE': errors.append('Rig is in Rest Position')
    if scene.frame_end<=scene.frame_start: errors.append('Invalid animation range')
    ad=rig.animation_data
    if not ad or not (ad.action or any(not t.mute and len(t.strips) for t in ad.nla_tracks)):
        errors.append('No active animation')
    if ad and ad.use_tweak_mode: errors.append('Exit NLA tweak mode')
    for obj in [rig]+meshes:
        if not obj.visible_get(): errors.append('Object not visible: '+obj.name)
        if obj.parent and obj.parent not in [rig]+meshes:
            errors.append('External parent: '+obj.name)
        if any(not math.isfinite(v) or abs(v)<1e-8 for v in obj.scale):
            errors.append('Invalid object scale: '+obj.name)
    if any(not c.mute and c.influence>0 for bone in rig.pose.bones for c in bone.constraints):
        warnings.append('Active bone constraints require evaluated animation baking')
    if not scene.camera: warnings.append('No render camera')
    if not any(o.type=='LIGHT' for o in scene.objects): warnings.append('No light objects; check world lighting')
    sounds=[s for s in scene.sequence_editor.strips if s.type=='SOUND' and not s.mute] if scene.sequence_editor else []
    for s in sounds:
        if s.sound and not s.sound.packed_file and not os.path.isfile(bpy.path.abspath(s.sound.filepath)):
            warnings.append('Missing soundtrack: '+s.name)
    return rig,meshes,dict(rig=rig.name,meshes=[m.name for m in meshes],frames=[scene.frame_start,scene.frame_end],fps=scene.render.fps/scene.render.fps_base,errors=errors,warnings=warnings,soundtracks=[s.name for s in sounds])

class FIGDEN_OT_export_preflight(bpy.types.Operator):
    bl_idname='figden.export_preflight'
    bl_label='Validate Production Scene'
    def execute(self,context):
        try:
            _,_,report=inspect(context)
            text=bpy.data.texts.get('FIGDEN Production Report') or bpy.data.texts.new('FIGDEN Production Report')
            text.clear()
            text.write(json.dumps(report,indent=2))
            print(json.dumps(report,indent=2))
            self.report({'WARNING'} if report['errors'] else {'INFO'},f"{len(report['errors'])} errors, {len(report['warnings'])} warnings; see FIGDEN Production Report")
            return {'FINISHED'}
        except Exception as exc:
            self.report({'ERROR'},str(exc))
            return {'CANCELLED'}

class FIGDEN_OT_export_character(bpy.types.Operator):
    bl_idname='figden.export_character'
    bl_label='Export Animated Character'
    filepath:bpy.props.StringProperty(subtype='FILE_PATH')
    format:bpy.props.EnumProperty(items=[('FBX','FBX',''),('GLB','GLB','')])
    def invoke(self,context,event):
        context.window_manager.fileselect_add(self)
        return {'RUNNING_MODAL'}
    def execute(self,context):
        selected=list(context.selected_objects)
        active=context.view_layer.objects.active
        try:
            if context.mode!='OBJECT': raise ValueError('Switch to Object Mode')
            rig,meshes,report=inspect(context)
            if report['errors']: raise ValueError('; '.join(report['errors']))
            if not self.filepath: raise ValueError('Choose output file')
            path=bpy.path.ensure_ext(bpy.path.abspath(self.filepath),'.'+self.format.lower())
            if os.path.exists(path): raise ValueError('Output exists; choose a new filename')
            directory=os.path.dirname(path)
            if not os.path.isdir(directory): raise ValueError('Output directory missing')
            for obj in selected: obj.select_set(False)
            for obj in [rig]+meshes: obj.select_set(True)
            context.view_layer.objects.active=rig
            with tempfile.TemporaryDirectory(dir=directory) as tmp:
                output=os.path.join(tmp,os.path.basename(path))
                if self.format=='FBX':
                    result=bpy.ops.export_scene.fbx(filepath=output,use_selection=True,object_types={'ARMATURE','MESH'},add_leaf_bones=False,bake_anim=True,bake_anim_use_all_actions=False,bake_anim_use_nla_strips=False,bake_anim_simplify_factor=0)
                else:
                    result=bpy.ops.export_scene.gltf(filepath=output,export_format='GLB',use_selection=True,export_animations=True,export_animation_mode='SCENE',export_frame_range=True,export_force_sampling=True)
                if 'FINISHED' not in result or not os.path.isfile(output) or os.path.getsize(output)==0:
                    raise RuntimeError('Exporter did not produce a file')
                # Exclusive destination creation prevents overwriting an existing export.
                os.link(output,path)
            self.report({'INFO'},f'Exported {os.path.getsize(path)} bytes; audio not embedded')
            return {'FINISHED'}
        except Exception as exc:
            self.report({'ERROR'},str(exc))
            return {'CANCELLED'}
        finally:
            if context.mode=='OBJECT':
                for obj in list(context.selected_objects): obj.select_set(False)
                for obj in selected: obj.select_set(True)
                context.view_layer.objects.active=active

class FIGDEN_OT_render_setup(bpy.types.Operator):
    bl_idname='figden.render_setup'
    bl_label='Configure Music Video Output'
    bl_options={'REGISTER','UNDO'}
    def execute(self,context):
        scene=context.scene
        s=scene.figden_settings
        try:
            if not scene.camera: raise ValueError('Create or select a camera first')
            if not s.video_output: raise ValueError('Choose video output path')
            path=bpy.path.abspath(s.video_output)
            if not os.path.isdir(os.path.dirname(path)): raise ValueError('Output directory missing')
            if os.path.exists(path) or os.path.exists(path+'.mp4'): raise ValueError('Choose a new output filename')
            r=scene.render
            r.resolution_x,r.resolution_y=(1920,1080) if s.video_layout=='LANDSCAPE' else (1080,1920)
            r.resolution_percentage=100
            r.image_settings.file_format='FFMPEG'
            r.ffmpeg.format='MPEG4'
            r.ffmpeg.codec='H264'
            r.ffmpeg.audio_codec='AAC'
            r.ffmpeg.constant_rate_factor='HIGH'
            r.filepath=path
            self.report({'INFO'},'Configured MP4 H.264/AAC; render manually after preview')
            return {'FINISHED'}
        except Exception as exc:
            self.report({'ERROR'},str(exc))
            return {'CANCELLED'}

class FIGDEN_PT_delivery(bpy.types.Panel):
    bl_label='Production Delivery'
    bl_idname='FIGDEN_PT_delivery'
    bl_space_type='VIEW_3D'
    bl_region_type='UI'
    bl_category='FIGDEN'
    def draw(self,context):
        s=context.scene.figden_settings
        self.layout.operator('figden.export_preflight')
        self.layout.operator('figden.export_character',text='Export Character FBX').format='FBX'
        self.layout.operator('figden.export_character',text='Export Character GLB').format='GLB'
        self.layout.prop(s,'video_layout')
        self.layout.prop(s,'video_output')
        self.layout.operator('figden.render_setup')

CLASSES=(FIGDEN_OT_export_preflight,FIGDEN_OT_export_character,FIGDEN_OT_render_setup,FIGDEN_PT_delivery)
