"""Guided production dashboard. Made by Michael Baltazar Chambi."""
import bpy
import os
from .delivery import inspect
from .studio import quality

def run(op):
    if 'FINISHED' not in op():
        raise RuntimeError('Step failed; inspect Blender reports')

class FIGDEN_OT_prepare_video(bpy.types.Operator):
    bl_idname='figden.prepare_video'
    bl_label='Prepare Complete Music Video'
    bl_options={'REGISTER','UNDO'}
    def invoke(self,context,event):
        return context.window_manager.invoke_confirm(self,event)
    def execute(self,context):
        s=context.scene.figden_settings
        try:
            if context.mode!='OBJECT': raise ValueError('Switch to Object Mode')
            if not s.character or s.character.type!='ARMATURE': raise ValueError('Select a compatible rig')
            if s.creative_source!='EXISTING' and s.dance_music and not os.path.isfile(bpy.path.abspath(s.audio_path)): raise ValueError('Choose a soundtrack')
            if not s.video_output or not bpy.data.filepath and s.video_output.startswith('//'): raise ValueError('Save project or choose absolute output path')
            path=bpy.path.abspath(s.video_output)
            if not os.path.isdir(os.path.dirname(path)) or os.path.exists(path) or os.path.exists(path+'.mp4'): raise ValueError('Choose a new output file in an existing directory')
            if s.creative_source=='DANCE': run(bpy.ops.figden.real_dance)
            elif s.creative_source=='CLIPS': run(bpy.ops.figden.editor_generate)
            run(bpy.ops.figden.studio_build)
            run(bpy.ops.figden.render_setup)
            quality(context)
            run(bpy.ops.figden.export_preflight)
            _,_,report=inspect(context)
            if report['errors']: raise ValueError('; '.join(report['errors']))
            self.report({'INFO'},'Prepared scene; review validation and camera before rendering')
            return {'FINISHED'}
        except Exception as exc:
            self.report({'ERROR'},str(exc)+'; earlier successful steps may remain. Undo or reopen backup.')
            return {'CANCELLED'}

class FIGDEN_OT_render_video(bpy.types.Operator):
    bl_idname='figden.render_video'
    bl_label='Render Final MP4'
    def invoke(self,context,event):
        return context.window_manager.invoke_confirm(self,event)
    def execute(self,context):
        try:
            scene=context.scene
            if not bpy.data.filepath: raise ValueError('Save the Blender project first')
            _,_,report=inspect(context)
            if report['errors']: raise ValueError('; '.join(report['errors']))
            if not scene.camera: raise ValueError('Build a studio or choose a camera')
            if any(w.startswith('Missing soundtrack') for w in report['warnings']): raise ValueError('Fix missing soundtrack')
            run(bpy.ops.figden.render_setup)
            quality(context)
            return bpy.ops.render.render('INVOKE_DEFAULT',animation=True)
        except Exception as exc:
            self.report({'ERROR'},str(exc))
            return {'CANCELLED'}

class FIGDEN_PT_creative(bpy.types.Panel):
    bl_label='FIGDEN Creative Studio'
    bl_idname='FIGDEN_PT_creative'
    bl_space_type='VIEW_3D'
    bl_region_type='UI'
    bl_category='FIGDEN Create'
    def draw(self,context):
        s=context.scene.figden_settings
        l=self.layout
        l.label(text='Professional Production Studio')
        b=l.box(); b.label(text='01  Character',icon='ARMATURE_DATA')
        b.prop(s,'character'); b.operator('figden.detect_character',icon='VIEWZOOM')
        b.operator('figden.validate_rig')
        b=l.box(); b.label(text='02  Animation & music',icon='ACTION')
        b.prop(s,'creative_source',expand=True)
        if s.creative_source=='DANCE':
            b.prop(s,'dance_style'); b.prop(s,'dance_hip'); b.prop(s,'dance_arms'); b.prop(s,'dance_feet'); b.prop(s,'dance_bounce')
        elif s.creative_source=='CLIPS':
            b.label(text=str(len(s.editor_clips))+' clips in advanced editor')
        if s.creative_source!='EXISTING':
            b.prop(s,'dance_music')
            if s.dance_music:
                b.prop(s,'audio_path'); b.prop(s,'dance_volume'); b.prop(s,'beat_analyze_audio')
            else: b.prop(s,'duration')
            b.prop(s,'bpm')
            b.operator('figden.real_dance' if s.creative_source=='DANCE' else 'figden.editor_generate',text='Generate animation')
        else: b.label(text='Keeps existing animation and soundtrack')
        b=l.box(); b.label(text='03  Stage & camera',icon='CAMERA_DATA')
        for p in ('studio_style','studio_motion','studio_switch','studio_reactive','studio_fog'): b.prop(s,p)
        if s.studio_reactive=='AUDIO': b.prop(s,'audio_path')
        if s.studio_reactive=='BEAT': b.prop(s,'bpm')
        if s.studio_switch: b.prop(s,'studio_shot_seconds')
        b.operator('figden.studio_build')
        b=l.box(); b.label(text='04  Preview & deliver',icon='RENDER_ANIMATION')
        for p in ('video_layout','studio_quality','studio_intel','video_output'): b.prop(s,p)
        row=b.row(align=True); row.operator('figden.fast_preview',text='Fast preview'); row.operator('figden.export_preflight',text='Validate')
        row=b.row(); row.scale_y=1.5; row.operator('figden.prepare_video',icon='PLAY')
        row=b.row(); row.scale_y=1.6; row.operator('figden.render_video',icon='RENDER_ANIMATION')
        l.label(text='Advanced tools: FIGDEN tab')

CLASSES=(FIGDEN_OT_prepare_video,FIGDEN_OT_render_video,FIGDEN_PT_creative)
