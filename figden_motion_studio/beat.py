"""Constant-tempo choreography with absolute fractional-frame boundaries."""
import bpy
import math
import random
from .advanced import rig_for
from .sequence import generate_sequence
from .procedural import MOTION_ITEMS
from .audio import envelope, estimate_bpm

DANCE=('GROOVE','RAP','SWAY','TWO_STEP','SHOULDER','CELEBRATE')

class FIGDEN_OT_exact_beat(bpy.types.Operator):
    bl_idname='figden.exact_beat_sequence'
    bl_label='Generate Exact Beat Choreography'
    bl_options={'REGISTER','UNDO'}
    def execute(self,context):
        try:
            scene=context.scene
            s=scene.figden_settings
            rig=rig_for(context)
            if any(c.name=='FIGDEN Dynamic Foot Lock' for b in rig.pose.bones for c in b.constraints):
                raise ValueError('Remove dynamic foot locks before generating new choreography')
            bpm=s.bpm
            phase=s.beat_phase
            if s.beat_analyze_audio:
                values,dt=envelope(bpy.path.abspath(s.audio_path))
                bpm=estimate_bpm(values,dt)
                period=60/bpm
                onset=[0]+[max(0,b-a) for a,b in zip(values,values[1:])]
                bins=max(1,round(period/dt))
                phase=max(range(bins),key=lambda k:sum(onset[k::bins]))*dt
            fps=scene.render.fps/scene.render.fps_base
            beats=int(s.beats_per_clip)
            duration=60/bpm*beats
            if s.beat_auto_dance:
                rng=random.Random(s.beat_seed)
                ids=[rng.choice(DANCE) for _ in range(s.beat_clip_count)]
            else:
                ids=[x.strip().upper() for x in s.choreography.split(',')]
            valid={item[0] for item in MOTION_ITEMS}
            if not ids or len(ids)>1000 or any(p not in valid for p in ids):
                raise ValueError('Use 1 to 1000 valid comma-separated preset IDs')
            origin=1+phase*fps
            grid=[origin+i*duration*fps for i in range(len(ids)+1)]
            if grid[-1]>1000000 or grid[0]<1:
                raise ValueError('Beat grid outside supported range')
            action=generate_sequence(scene,rig,[(p,duration) for p in ids],s.intensity,0,exact_grid=grid)
            action.name='FIGDEN Exact Beat Choreography'
            action['figden_beat_bpm']=bpm
            action['figden_beat_grid']=grid
            action['figden_beat_presets']=','.join(ids)
            s.motion=action.name
            s.bpm=bpm
            s.beat_phase=phase
            self.report({'INFO'},f'{len(ids)} clips at {bpm:.3f} BPM; exact fractional boundaries')
            return {'FINISHED'}
        except Exception as exc:
            self.report({'ERROR'},str(exc))
            return {'CANCELLED'}

class FIGDEN_PT_exact_beat(bpy.types.Panel):
    bl_label='Exact Beat Choreography'
    bl_idname='FIGDEN_PT_exact_beat'
    bl_space_type='VIEW_3D'
    bl_region_type='UI'
    bl_category='FIGDEN'
    def draw(self,context):
        s=context.scene.figden_settings
        for p in ('bpm','beat_phase','beats_per_clip','beat_analyze_audio','beat_auto_dance'):
            self.layout.prop(s,p)
        if s.beat_analyze_audio:
            self.layout.prop(s,'audio_path')
        if s.beat_auto_dance:
            self.layout.prop(s,'beat_seed')
            self.layout.prop(s,'beat_clip_count')
        else:
            self.layout.prop(s,'choreography')
        self.layout.operator('figden.exact_beat_sequence')

CLASSES=(FIGDEN_OT_exact_beat,FIGDEN_PT_exact_beat)
