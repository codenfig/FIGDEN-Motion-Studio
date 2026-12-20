"""One-click soundtrack choreography with learned or procedural sources."""
import bpy
import os
from .library import entries
from .advanced import rig_for
from .audio import envelope, estimate_bpm
from .portable_motion import compatible

def suggest_style(bpm,energy):
    # Tempo/energy heuristic, not a trained genre classifier.
    if bpm<85: return 'SLOW_GROOVE'
    if bpm>=140 and energy>=.5: return 'DANCEHALL'
    if bpm>=115: return 'AFROBEATS'
    return 'HIP_HOP'

class FIGDEN_OT_autodance(bpy.types.Operator):
    bl_idname='figden.autodance'
    bl_label='Generate AutoDance'
    bl_options={'REGISTER','UNDO'}
    def execute(self,context):
        from . import _legacy_anatomical_guard
        from .pro_dance import target, generate
        anatomical = target(context)
        if anatomical is None and _legacy_anatomical_guard(context,self):
            return {'CANCELLED'}
        s=context.scene.figden_settings
        old=(s.dance_music,s.beat_analyze_audio,s.library_category,s.dance_style)
        try:
            rig=anatomical or rig_for(context)
            if anatomical and s.autodance_source=='LEARNED':
                raise ValueError('Anatomical learned choreography is not validated; select Procedural or Auto')
            if not os.path.isfile(bpy.path.abspath(s.audio_path)):
                raise ValueError('Select an existing soundtrack')
            candidates=[] if anatomical else [m for m in entries() if m['category'].casefold()==s.library_category.casefold() and m['seconds']>=.5 and 30<=m['bpm']<=300 and compatible(rig,m)]
            learned=s.autodance_source=='LEARNED' or (s.autodance_source=='AUTO' and bool(candidates))
            if learned and not candidates:
                raise ValueError('No learned motions in selected category')
            if s.autodance_auto_style and not learned:
                values,dt=envelope(bpy.path.abspath(s.audio_path))
                bpm=estimate_bpm(values,dt)
                peak=max(values) or 1
                s.dance_style=suggest_style(bpm,sum(values)/len(values)/peak)
            s.dance_music=True
            s.beat_analyze_audio=True
            op=bpy.ops.figden.library_choreography if learned else bpy.ops.figden.real_dance
            if anatomical:
                generate(context,anatomical)
            elif 'FINISHED' not in op():
                raise ValueError('AutoDance generation failed; inspect preceding error')
            if anatomical and s.autodance_foot_lock:
                self.report({'WARNING'},'Native dance generated; anatomical foot locking is not yet validated')
            elif s.autodance_foot_lock:
                try:
                    if 'FINISHED' not in bpy.ops.figden.dynamic_foot_lock():
                        self.report({'WARNING'},'Dance generated; foot correction unavailable')
                except RuntimeError:
                    self.report({'WARNING'},'Dance generated; calibrate IK before foot correction')
            self.report({'INFO'},'AutoDance generated using '+('learned motion matching' if learned else 'procedural choreography'))
            return {'FINISHED'}
        except Exception as exc:
            s.dance_music,s.beat_analyze_audio,s.library_category,s.dance_style=old
            self.report({'ERROR'},str(exc))
            return {'CANCELLED'}

class FIGDEN_PT_autodance(bpy.types.Panel):
    bl_idname='FIGDEN_PT_autodance'
    bl_label='AutoDance — Music Choreography'
    bl_space_type='VIEW_3D'
    bl_region_type='UI'
    bl_category='FIGDEN'
    def draw(self,context):
        s=context.scene.figden_settings
        l=self.layout
        for p in ('character','audio_path','autodance_source','library_category','autodance_auto_style','dance_style','intensity','dance_volume','autodance_foot_lock'):
            l.prop(s,p)
        l.prop(s,'dance_style_secondary')
        if s.dance_style_secondary!='NONE': l.prop(s,'dance_style_mix')
        l.prop(s,'dance_variety')
        l.prop(s,'dance_seed')
        l.operator('figden.autodance',icon='PLAY')
        l.operator('figden.fast_preview')
CLASSES=(FIGDEN_OT_autodance,FIGDEN_PT_autodance)


