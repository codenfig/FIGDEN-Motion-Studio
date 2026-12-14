"""Heuristic music matching over user-owned motion examples."""
import bpy
import math
from .audio import envelope,estimate_bpm
from .dance import tempo_map,dynamics_map
from .library import entries
from .editor import rows,replace_rows,validated
from .advanced import rig_for
from .mocap import clips_for

class FIGDEN_OT_library_choreography(bpy.types.Operator):
    bl_idname='figden.library_choreography'
    bl_label='Match Learned Dance to Song'
    def execute(self,context):
        s=context.scene.figden_settings
        previous=rows(s)
        old_repeat=s.editor_repeat
        old_music=s.dance_music
        old_motion=s.motion
        loaded=[]
        try:
            rig=rig_for(context)
            values,dt=envelope(bpy.path.abspath(s.audio_path))
            bpm=estimate_bpm(values,dt)
            tempos,hop=tempo_map(values,dt,bpm)
            dynamics,_=dynamics_map(values,dt)
            candidates=[m for m in entries() if m['category'].casefold()==s.library_category.casefold() and m['seconds']>=.5 and 30<=m['bpm']<=300]
            if not candidates: raise ValueError('Save motions in the selected category first')
            fps=context.scene.render.fps/context.scene.render.fps_base
            duration=len(values)*dt
            plan=[]
            cache={}
            cursor=0.
            last=None
            while cursor<duration:
                if len(plan)>=1000: raise ValueError('Song exceeds clip limit')
                tempo=tempos[min(len(tempos)-1,int(cursor/hop))]
                energy=dynamics[min(len(dynamics)-1,int(cursor/dt))]
                def score(m):
                    speed=tempo/m['bpm']
                    return abs(math.log(speed))+.25*(m['asset']==last)+.2*abs(m.get('energy',.5)-min(1,energy))-.04*max(-10,min(10,m.get('preference',0)))
                chosen=min(candidates,key=score)
                key=chosen['asset']
                if key not in cache:
                    if 'FINISHED' not in bpy.ops.figden.library_load(asset=key):
                        raise ValueError('Incompatible learned asset: '+chosen['name'])
                    cache[key]=s.motion
                    loaded.append(bpy.data.actions[s.motion])
                action,_,lo,hi=clips_for(rig,[cache[key]])[0]
                speed=max(.25,min(4,tempo/chosen['bpm']*chosen['fps']/fps))
                length=min(8.,(hi-lo)/fps/speed)
                if length<2/fps: raise ValueError('Learned clip too short')
                blend=min(.2,length*.2) if plan else 0.
                plan.append(dict(action=action.name,seconds=length*speed,speed=speed,blend=blend))
                cursor+=length-blend
                last=key
            replace_rows(s,validated(context,plan))
            s.editor_repeat=False
            s.dance_music=True
            if 'FINISHED' not in bpy.ops.figden.editor_generate():
                raise ValueError('Choreography generation failed')
            self.report({'INFO'},f'Matched {len(plan)} learned clips to soundtrack')
            return {'FINISHED'}
        except Exception as exc:
            replace_rows(s,previous)
            s.editor_repeat=old_repeat
            s.dance_music=old_music
            s.motion=old_motion
            for a in loaded:
                if a.users<=1: bpy.data.actions.remove(a)
            self.report({'ERROR'},str(exc))
            return {'CANCELLED'}

CLASSES=(FIGDEN_OT_library_choreography,)
