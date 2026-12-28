"""Full-length music-aware performances from persistent local phase models."""
import bpy
import math
import json
import numpy as np
from .advanced import rig_for
from .neural import validate_model,rig_basis,normalize_quaternions,load_model
from .universal_rig import require_fk,resolve,BODY_REQUIRED
from .dance import prepare_music
from .director_core import section_gain
from .neural_performance_core import parse_neural_prompt,Controls,integrate_beats

def predict(phases,styles,weights,mean,scale,minimum,maximum):
    w,b,v,c=weights
    x=np.column_stack([np.sin(phases*2*np.pi),np.cos(phases*2*np.pi),np.sin(phases*4*np.pi),np.cos(phases*4*np.pi),styles])
    out=(np.tanh(x@w+b)@v+c)*scale+mean
    out=np.clip(out,minimum,maximum)
    if not np.isfinite(out).all(): raise ValueError('Nonfinite model prediction')
    return out

def validate_rig(rig,model,full_body):
    data=validate_model(model); paths,groups=data[:2]
    if rig.data.pose_position!='POSE' or model['basis']!=rig_basis(rig,paths):
        raise ValueError('Use the original compatible rest rig and rotation modes in Pose Position')
    bones=[rig.path_resolve(p.rsplit('.',1)[0]) for p in groups]
    require_fk(rig,bones)
    if full_body:
        mapping=resolve(rig); names={b.name for b in bones}
        missing=[role for role in BODY_REQUIRED if mapping.get(role) not in names]
        if missing: raise ValueError('AutoDance neural mode requires a full-body model; missing '+', '.join(missing))
    ad=rig.animation_data
    if ad and (ad.use_tweak_mode or ad.drivers or any(not t.mute for t in ad.nla_tracks)):
        raise ValueError('Exit NLA tweak mode, mute active NLA tracks and remove drivers')
    return data

def bake(context,rig,model,data,plan,phrases):
    s=context.scene.figden_settings
    paths,groups,weights,mean,scale,minimum,maximum,references=data
    fps,bpm,end=plan['fps'],plan['bpm'],plan['end']
    cycle=int(s.neural_cycle_beats)
    # Limit keyframe count; keep at least eight samples per fastest modeled cycle.
    cap=min(12000,max(2,600000//len(paths)))
    step=max(1,math.ceil((end-1)/(cap-1)))
    fastest=max(plan['local_tempos'] or [bpm])
    if step>max(1,math.floor(fps*60/fastest*cycle/8)):
        raise ValueError('Performance too long for the model channel count; split the song or increase beats per cycle')
    frames=list(range(1,end,step))+[end]
    times=[(f-1)/fps for f in frames]
    beats=integrate_beats(times,bpm,plan['phase'],plan['local_tempos'],plan['tempo_hop'])
    ctrl=Controls(phrases,s.neural_blend,s.dance_variety,s.dance_seed,cycle)
    params=np.array([ctrl.at(beat) for beat in beats])
    phases=params[:,0]; styles=params[:,1]
    gains=[]
    for t,gain in zip(times,params[:,2]):
        loud=1.
        if plan['dynamics']:
            q=t/plan['dt']; i=min(int(q),len(plan['dynamics'])-1); j=min(i+1,len(plan['dynamics'])-1)
            loud=plan['dynamics'][i]+(plan['dynamics'][j]-plan['dynamics'][i])*(q-int(q))
        gains.append(max(0.,min(1.,s.intensity*gain*(.18+.82*min(1.,loud))*
            section_gain(plan['regions'],t,s.director_quiet_gain,s.director_high_gain))))
    gains=np.asarray(gains)[:,None]
    output=predict(phases,styles,weights,mean,scale,minimum,maximum)
    # Use a phase-averaged center at each style instead of pulling quiet poses toward T-pose.
    bins=np.linspace(0,1,33)
    center_samples=predict(np.tile(np.arange(16)/16,len(bins)),np.repeat(bins,16),weights,mean,scale,minimum,maximum).reshape(len(bins),16,len(paths))
    centers=np.zeros((len(frames),len(paths)))
    for path,indices in groups.items():
        if path.endswith('rotation_quaternion'):
            for j in range(len(bins)):
                q=normalize_quaternions(center_samples[j,:,indices].T,references[path])
                # Re-align to one reference across this bin before averaging.
                q=np.where((q@references[path])[:,None]<0,-q,q)
                center_samples[j,:,indices]=q.T
    for k in range(len(paths)):
        centers[:,k]=np.interp(styles,bins,center_samples[:,:,k].mean(axis=1))
    for path,indices in groups.items():
        if path.endswith('rotation_quaternion'):
            q=normalize_quaternions(output[:,indices],references[path])
            center=normalize_quaternions(centers[:,indices],references[path])
            q=np.where(np.sum(q*center,axis=1)[:,None]<0,-q,q)
            output[:,indices]=normalize_quaternions(center*(1-gains)+q*gains,references[path])
        else:
            output[:,indices]=np.clip(centers[:,indices]*(1-gains)+output[:,indices]*gains,minimum[indices],maximum[indices])
    if not np.isfinite(output).all(): raise ValueError('Invalid model performance')
    action=bpy.data.actions.new('FIGDEN Neural Performance / '+model['name'])
    try:
        action.use_fake_user=True
        slot=action.slots.new(id_type='OBJECT',name=rig.name)
        bag=action.layers.new('Neural Performance').strips.new(type='KEYFRAME').channelbag(slot,ensure=True)
        coords=np.empty((len(frames),2),dtype=np.float64); coords[:,0]=frames
        for k,(path,index) in enumerate(paths):
            c=bag.fcurves.new(path,index=index)
            c.keyframe_points.add(len(frames)); coords[:,1]=output[:,k]
            c.keyframe_points.foreach_set('co',coords.ravel())
            for point in c.keyframe_points: point.interpolation='LINEAR'
            c.update()
        action['figden_dance_bpm']=bpm
        action['figden_neural_model']=s.neural_model_id
        action['figden_neural_performance']=True
        action['figden_neural_cycle_beats']=cycle
        action['figden_variation_seed']=s.dance_seed
        action['figden_neural_phrase_controls']=json.dumps(phrases,separators=(',',':'))
        if plan['regions']: action['figden_music_sections']=json.dumps(plan['regions'],separators=(',',':'))
        if plan['dynamics']: action['figden_music_dynamics']=True
        if plan['local_tempos']: action['figden_local_tempos']=plan['local_tempos']
        return action
    except Exception:
        bpy.data.actions.remove(action); raise

def generate(context,full_body=False):
    scene=context.scene; s=scene.figden_settings; rig=rig_for(context)
    from .library import directory
    model=load_model(directory(),s.neural_model_id)
    data=validate_rig(rig,model,full_body)
    phrases=parse_neural_prompt(s.neural_performance_prompt)
    # Don't silently introduce a second unrelated active soundtrack.
    def owned(st): return bool(st.get('figden_dance_audio',False)) or st.name.startswith('FIGDEN Mocap Soundtrack')
    if s.dance_music and scene.sequence_editor:
        if any(st.type=='SOUND' and not st.mute and not owned(st) for st in scene.sequence_editor.strips):
            raise ValueError('Mute unrelated sound strips before neural AutoDance')
    ad=rig.animation_data; had=bool(ad)
    old=ad.action if ad else None; oldslot=ad.action_slot if ad else None
    old_time=(scene.frame_start,scene.frame_end,scene.frame_current,scene.frame_subframe,scene.sync_mode)
    old_settings=(s.motion,s.bpm,s.beat_phase); old_fake=old.use_fake_user if old else None
    strip=None; action=None
    try:
        plan,strip=prepare_music(context)
        action=bake(context,rig,model,data,plan,phrases)
        ad=rig.animation_data_create()
        if old: old.use_fake_user=True
        ad.action=action; ad.action_slot=action.slots[0]
        scene.frame_start=1; scene.frame_end=plan['end']; scene.frame_set(1)
        s.motion=action.name; s.bpm=plan['bpm']; s.beat_phase=plan['phase']
        if strip:
            strip.volume=s.dance_volume; strip.mute=False; strip['figden_dance_audio']=True
            scene.sync_mode='AUDIO_SYNC'
            for st in list(scene.sequence_editor.strips):
                if st!=strip and st.type=='SOUND' and owned(st): scene.sequence_editor.strips.remove(st)
        return action
    except Exception:
        if rig.animation_data:
            rig.animation_data.action=old
            if old and oldslot: rig.animation_data.action_slot=oldslot
            if not had: rig.animation_data_clear()
        if old: old.use_fake_user=old_fake
        if action: bpy.data.actions.remove(action)
        if strip: scene.sequence_editor.strips.remove(strip)
        scene.frame_start,scene.frame_end=old_time[:2]; scene.sync_mode=old_time[4]
        scene.frame_set(old_time[2],subframe=old_time[3])
        s.motion,s.bpm,s.beat_phase=old_settings
        raise

class FIGDEN_OT_neural_performance(bpy.types.Operator):
    bl_idname='figden.neural_performance'
    bl_label='Generate Neural Style Performance'
    bl_options={'REGISTER','UNDO'}
    def execute(self,context):
        try:
            action=generate(context,full_body=self.full_body)
            self.report({'INFO'},'Created '+action.name+'; inspect learned poses and contacts')
            return {'FINISHED'}
        except Exception as exc:
            self.report({'ERROR'},str(exc)); return {'CANCELLED'}
    full_body:bpy.props.BoolProperty(default=False,options={'HIDDEN'})

CLASSES=(FIGDEN_OT_neural_performance,)
