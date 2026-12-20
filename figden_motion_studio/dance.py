"""Continuous procedural dance and soundtrack playback for MPFB."""
import bpy
import math
import json
import os
import wave
from mathutils import Vector, Quaternion, Euler
from .advanced import rig_for
from .universal_rig import resolve, require, require_fk, BODY_REQUIRED, DANCE_ROLES, travel_bone
from .audio import envelope, estimate_bpm
from .director_core import sections as music_sections, section_gain, Motifs

STYLES={
 'AFROBEATS':(1,.9,1,1), 'HIP_HOP':(.8,1.2,.8,1.2),
 'AMAPIANO':(.8,.65,1.25,1.1), 'DANCEHALL':(1.2,.8,.8,1),
 'POP':(.65,1.2,.85,.8), 'SLOW_GROOVE':(.65,.55,.45,.5),
 'FREESTYLE':(1,1,1,1), 'STAGE':(.5,1.1,.4,.65),
 'BONGO_FLAVA':(.9,1.05,.8,.85), 'SINGELI':(.75,.8,1.35,1.25),
 'GWARA_GWARA':(.9,1.25,.9,1.1)}
TAG='FIGDEN Dance Soundtrack'

def tempo_map(values,dt,bpm):
    """Estimate overlapping local tempos; integrate continuously to avoid phase jumps."""
    hop=2.0
    result=[]
    duration=len(values)*dt
    for k in range(math.ceil(duration/hop)+1):
        t=k*hop
        window=values[max(0,round((t-5)/dt)):min(len(values),round((t+5)/dt))]
        try:
            local=estimate_bpm(window,dt)
            local=min((local/2,local,local*2),key=lambda x:abs(math.log(x/bpm)))
            local=max(60,min(180,local))
        except ValueError:
            local=result[-1] if result else bpm
        result.append(local)
    return result,hop

def dynamics_map(values,dt):
    """Smoothed loudness and positive RMS transients, normalized robustly."""
    radius=max(1,round(.25/dt))
    prefix=[0.0]
    for v in values:
        prefix.append(prefix[-1]+v)
    smooth=[(prefix[min(len(values),i+radius+1)]-prefix[max(0,i-radius)])/(min(len(values),i+radius+1)-max(0,i-radius)) for i in range(len(values))]
    ref=max(.0001,sorted(smooth)[int(.9*(len(smooth)-1))])
    onset=[0.0]+[max(0,b-a) for a,b in zip(values,values[1:])]
    ref_on=max(.0001,sorted(onset)[int(.95*(len(onset)-1))])
    decay=math.exp(-dt/.12)
    accent=[]
    level=0.0
    for v in onset:
        level=max(level*decay,min(1,v/ref_on))
        accent.append(level)
    return [min(1.2,v/ref) for v in smooth],accent

def energy_sections(values,dt,window=4.0):
    """Coarse energy sections, not semantic verse/chorus recognition."""
    size=max(1,round(window/dt))
    levels=[sum(values[i:i+size])/len(values[i:i+size]) for i in range(0,len(values),size)]
    reference=max(.0001,sorted(levels)[len(levels)//2])
    return [('QUIET' if v<.65*reference else 'HIGH' if v>1.3*reference else 'MID') for v in levels]

def style_motion(style,t,sway,pulse,phrase):
    if style=='AMAPIANO': sway*=.65; pulse*=.85
    elif style=='HIP_HOP': sway=.65*sway+.35*math.sin(t/2)
    elif style=='DANCEHALL': sway=.7*sway+.3*math.sin(2*t)
    elif style=='SLOW_GROOVE': sway=math.sin(t/2); pulse=(1-math.cos(t))/2
    elif style=='SINGELI': sway=.55*sway+.45*math.sin(2*t); pulse=.6*pulse+.4*(1-math.cos(4*t))/2
    elif style=='BONGO_FLAVA': sway=.8*sway+.2*math.sin(t/2)
    elif style=='GWARA_GWARA': sway=.65*sway+.35*math.sin(t/2); phrase=.6*phrase+.4*math.sin(t/2)
    return sway,pulse,phrase

def validate_dancer(rig):
    if rig.data.pose_position!='POSE':
        raise ValueError('Use Pose Position')
    ad=rig.animation_data
    if ad and (ad.use_tweak_mode or any(not t.mute for t in ad.nla_tracks)):
        raise ValueError('Exit NLA tweak mode and mute active NLA tracks')
    mapping=resolve(rig)
    require(mapping,BODY_REQUIRED)
    bones={n:rig.pose.bones[mapping[n]] for n in DANCE_ROLES if n in mapping}
    require_fk(rig,bones.values())
    travel=travel_bone(rig,mapping)
    if travel and (travel.bone.use_connect or travel.parent):
        travel=None
    if travel: require_fk(rig,[travel])
    if any(b.rotation_mode=='AXIS_ANGLE' for b in bones.values()):
        raise ValueError('Use Euler or quaternion rotation modes')
    return mapping,bones,travel

def prepare_music(context):
    scene=context.scene
    s=scene.figden_settings
    fps=scene.render.fps/scene.render.fps_base
    bpm,phase,duration=s.bpm,s.beat_phase,s.duration
    local_tempos=dynamics=accents=sections=regions=dt=tempo_hop=None
    strip=None
    if s.dance_music:
        path=bpy.path.abspath(s.audio_path)
        if not os.path.isfile(path):
            raise ValueError('Select a music file')
        if s.beat_analyze_audio:
            try:
                values,dt=envelope(path)
                bpm=estimate_bpm(values,dt)
                local_tempos,tempo_hop=tempo_map(values,dt,bpm)
                dynamics,accents=dynamics_map(values,dt)
                sections=energy_sections(values,dt)
                regions=music_sections(values,dt)
                onset=[0]+[max(0,b-a) for a,b in zip(values,values[1:])]
                bins=max(1,round(60/bpm/dt))
                phase=max(range(bins),key=lambda k:sum(onset[k::bins]))*dt
            except (wave.Error,ValueError) as exc:
                raise ValueError('Automatic tempo requires readable rhythmic audio (FFmpeg for compressed formats): '+str(exc))
        editor=scene.sequence_editor_create()
        used={x.channel for x in editor.strips}
        channel=next((i for i in range(1,129) if i not in used),None)
        if channel is None: raise ValueError('No free sequencer channel')
        strip=editor.strips.new_sound(name=TAG,filepath=path,channel=channel,frame_start=1)
        duration=strip.frame_final_duration/fps
    end=max(2,int(round(strip.frame_final_end))-1 if strip else math.ceil(duration*fps))
    if not 0<duration<=1800:
        if strip: scene.sequence_editor.strips.remove(strip)
        raise ValueError('Dance duration must be between 0 and 1800 seconds')
    return dict(fps=fps,bpm=bpm,phase=phase,duration=duration,end=end,
                local_tempos=local_tempos,tempo_hop=tempo_hop,dynamics=dynamics,
                accents=accents,sections=sections,regions=regions,dt=dt),strip

def bake_dance(context,rig,validated,plan,seed):
    s=context.scene.figden_settings
    mapping,bones,travel=validated
    fps,bpm,phase,end=(plan[k] for k in ('fps','bpm','phase','end'))
    local_tempos,tempo_hop,dynamics,accents,sections,regions,dt=(plan[k] for k in ('local_tempos','tempo_hop','dynamics','accents','sections','regions','dt'))
    motifs=Motifs(seed,s.dance_variety)
    action=None
    try:
        style=s.dance_style
        secondary=s.dance_style_secondary
        mix=s.dance_style_mix if secondary!='NONE' else 0.
        h,a,f,b=STYLES[style]
        if mix:
            h,a,f,b=[x*(1-mix)+y*mix for x,y in zip((h,a,f,b),STYLES[secondary])]
        base_h=h*s.dance_hip; base_a=a*s.dance_arms; base_f=f*s.dance_feet; base_b=b*s.dance_bounce
        energy=s.intensity
        height=max(x.head_local.z for x in rig.data.bones)-min(x.head_local.z for x in rig.data.bones)
        rest={n:bone.bone.matrix_local.to_quaternion() for n,bone in bones.items()}
        samples={}
        previous_rot={}
        def add(n,prop,frame,values):
            for i,v in enumerate(values):
                samples.setdefault((bones[n].path_from_id(prop),i),[]).extend((frame,v))
        def rotate(n,frame,x,y,z,base_y=0,base_x=0):
            if n not in bones: return
            q=rest[n].inverted() @ Euler(tuple(math.radians(v) for v in (x*energy+base_x,y*energy+base_y,z*energy)),'XYZ').to_quaternion() @ rest[n]
            mode=bones[n].rotation_mode
            prev=previous_rot.get(n)
            if mode=='QUATERNION':
                if prev is not None and q.dot(prev)<0: q.negate()
                result=q
            else:
                result=q.to_euler(mode,prev) if prev is not None else q.to_euler(mode)
            previous_rot[n]=result.copy()
            add(n,'rotation_quaternion' if mode=='QUATERNION' else 'rotation_euler',frame,result)
        step=max(1,math.floor(fps*60/max(local_tempos or [bpm])/8))
        frames=list(range(1,end,step))+[end]
        beat=-phase*bpm/60
        previous_time=0.0
        previous_bpm=local_tempos[0] if local_tempos else bpm
        for frame in frames:
            now=(frame-1)/fps
            current_bpm=bpm
            if local_tempos:
                pos=now/tempo_hop
                i=min(int(pos),len(local_tempos)-1)
                j=min(i+1,len(local_tempos)-1)
                current_bpm=local_tempos[i]+(local_tempos[j]-local_tempos[i])*(pos-int(pos))
            beat+=(now-previous_time)*(previous_bpm+current_bpm)/120
            previous_time,previous_bpm=now,current_bpm
            loudness=1.0
            accent=0.0
            if dynamics:
                pos=max(0,now/dt)
                i=min(int(pos),len(dynamics)-1)
                j=min(i+1,len(dynamics)-1)
                mix=pos-int(pos)
                loudness=dynamics[i]*(1-mix)+dynamics[j]*mix
                accent=accents[i]*(1-mix)+accents[j]*mix
            energy=min(1.15,s.intensity*(.08+.92*min(1,loudness))*section_gain(regions,now,s.director_quiet_gain,s.director_high_gain))
            arms,feet,hips,bounce,gesture=motifs.at(beat)
            h,a,f,b=base_h*hips,base_a*arms,base_f*feet,base_b*bounce
            t=math.pi*beat
            sway=math.sin(t)
            pulse=(1-math.cos(2*t))/2
            pulse=min(1.35,pulse*(1+.3*accent))
            phrase=math.sin(t/8)
            primary=style_motion(style,t,sway,pulse,phrase)
            if mix:
                other=style_motion(secondary,t,sway,pulse,phrase)
                sway,pulse,phrase=[x*(1-mix)+y*mix for x,y in zip(primary,other)]
            else: sway,pulse,phrase=primary
            variation=.85+.15*math.cos(t/16)
            fade=min(1,(frame-1)/max(1,fps*.3),(end-frame)/max(1,fps*.3))
            sway*=fade; pulse*=fade
            rotate('root',frame,0,3*h*sway,5*h*sway)
            if travel:
                local=travel.bone.matrix_local.to_quaternion().inverted() @ Vector((height*.025*h*sway*energy,0,-height*.018*b*pulse*energy))
                for i,v in enumerate(local):
                    samples.setdefault((travel.path_from_id('location'),i),[]).extend((frame,v))
            rotate('spine05',frame,4*b*pulse,-5*h*sway,-5*h*sway)
            rotate('spine03',frame,5*b*pulse,6*h*sway,9*h*sway)
            rotate('spine01',frame,-3*b*pulse,3*h*sway,5*h*sway)
            rotate('head',frame,6*b*pulse,-3*h*sway,-5*h*sway)
            for side,sign in (('L',1),('R',-1)):
                lift=max(0,sign*sway)
                rotate('upperleg01.'+side,frame,-12*f*lift-5*b*pulse,sign*(3+6*f*lift),0)
                rotate('lowerleg01.'+side,frame,8*b*pulse+25*f*lift,0,0)
                rotate('foot.'+side,frame,-8*b*pulse-12*f*lift,0,0)
                rotate('clavicle.'+side,frame,0,sign*4*a*pulse,sign*4*a*sway)
                # Lower arms from rest using actual outward bone direction.
                direction=bones['upperarm01.'+side].bone.tail_local-bones['upperarm01.'+side].bone.head_local
                outward=1 if direction.x>=0 else -1
                arm_drop=max(0,45-math.degrees(math.atan2(-direction.z,max(abs(direction.x),1e-6))))
                rotate('upperarm01.'+side,frame,12*a*sign*sway*variation,outward*12*a*pulse,sign*a*(12*phrase+10*gesture*pulse)*fade,base_y=outward*arm_drop)
                rotate('lowerarm01.'+side,frame,-18*a*sign*sway,0,sign*8*a*pulse,base_x=-25*a)
                rotate('wrist.'+side,frame,5*a*sway,0,sign*7*a*pulse)
        action=bpy.data.actions.new('FIGDEN Continuous '+s.dance_style)
        action.use_fake_user=True
        newslot=action.slots.new(id_type='OBJECT',name=rig.name)
        bag=action.layers.new('Dance').strips.new(type='KEYFRAME').channelbag(newslot,ensure=True)
        for (path,index),coords in samples.items():
            curve=bag.fcurves.new(path,index=index)
            curve.keyframe_points.add(len(coords)//2)
            curve.keyframe_points.foreach_set('co',coords)
            for key in curve.keyframe_points:
                key.interpolation='BEZIER'
                key.handle_left_type=key.handle_right_type='AUTO_CLAMPED'
            curve.update()
        action['figden_semantic_mapping']=json.dumps(mapping)
        action['figden_dance_bpm']=bpm
        action['figden_dance_style']=s.dance_style
        action['figden_secondary_style']=secondary
        action['figden_style_mix']=mix
        action['figden_variation_seed']=seed
        action['figden_variation_amount']=s.dance_variety
        if regions: action['figden_music_sections']=json.dumps(regions,separators=(',',':'))
        if dynamics:
            action['figden_music_dynamics']=True
            action['figden_energy_sections']=','.join(sections)
            action['figden_section_seconds']=4.0
        if local_tempos:
            action['figden_local_tempos']=local_tempos
            action['figden_tempo_hop']=tempo_hop
        return action
    except Exception:
        if action: bpy.data.actions.remove(action)
        raise

def dance_many(context,rigs,varied=False):
    """Bake all performers first, then assign actions and one shared soundtrack."""
    scene=context.scene
    s=scene.figden_settings
    if not 1<=len(rigs)<=12 or len(set(r.name for r in rigs))!=len(rigs):
        raise ValueError('Select 1–12 distinct armatures')
    if scene.get('FIGDEN_VERSION')=='4.6' and any(r.name in {scene.get('FIGDEN_CONTROL_RIG'),'Human.rig'} for r in rigs):
        raise ValueError('Anatomical group dance is not validated')
    validated=[validate_dancer(rig) for rig in rigs]
    timeline=(scene.frame_start,scene.frame_end,scene.frame_current,scene.frame_subframe,scene.sync_mode)
    old_settings=(s.motion,s.bpm,s.beat_phase)
    previous=[]
    for rig in rigs:
        ad=rig.animation_data
        previous.append((rig,ad.action if ad else None,ad.action_slot if ad else None,bool(ad)))
    generated=[]
    strip=None
    try:
        plan,strip=prepare_music(context)
        if plan['duration']*len(rigs)>3600: raise ValueError('Group dance exceeds 3600 performer-seconds; split the soundtrack')
        # Section timing and audio decoding are shared by every performer.
        for i,(rig,valid) in enumerate(zip(rigs,validated)):
            seed=s.dance_seed+(i*101 if varied else 0)
            generated.append(bake_dance(context,rig,valid,plan,seed))
        for (rig,old,slot,had),action in zip(previous,generated):
            if old: old.use_fake_user=True
            ad=rig.animation_data_create()
            ad.action=action
            ad.action_slot=action.slots[0]
        scene.frame_start=1
        scene.frame_end=plan['end']
        scene.frame_set(1)
        if strip:
            strip.volume=s.dance_volume
            strip.mute=False
            scene.sync_mode='AUDIO_SYNC'
            strip['figden_dance_audio']=True
            for other in list(scene.sequence_editor.strips):
                if other!=strip and other.get('figden_dance_audio',False):
                    scene.sequence_editor.strips.remove(other)
        s.motion=generated[0].name
        s.bpm=plan['bpm']
        s.beat_phase=plan['phase']
        return generated
    except Exception:
        for rig,old,slot,had in previous:
            if rig.animation_data:
                rig.animation_data.action=old
                if old and slot: rig.animation_data.action_slot=slot
                if not had: rig.animation_data_clear()
        for action in generated: bpy.data.actions.remove(action)
        if strip: scene.sequence_editor.strips.remove(strip)
        scene.frame_start,scene.frame_end=timeline[:2]
        scene.sync_mode=timeline[4]
        scene.frame_set(timeline[2],subframe=timeline[3])
        s.motion,s.bpm,s.beat_phase=old_settings
        raise

def dance(context):
    return dance_many(context,[rig_for(context)])[0]

class FIGDEN_OT_real_dance(bpy.types.Operator):
    bl_idname='figden.real_dance'
    bl_label='Generate Continuous Dance'
    bl_options={'REGISTER','UNDO'}
    def execute(self,context):
        from . import _legacy_anatomical_guard
        from .pro_dance import target, generate
        anatomical = target(context)
        if anatomical is None and _legacy_anatomical_guard(context,self):
            return {'CANCELLED'}
        try:
            action=generate(context,anatomical) if anatomical else dance(context)
            self.report({'INFO'},'Created '+action.name)
            return {'FINISHED'}
        except Exception as exc:
            self.report({'ERROR'},str(exc))
            return {'CANCELLED'}

class FIGDEN_PT_real_dance(bpy.types.Panel):
    bl_label='Real Dance Studio (Experimental)'
    bl_idname='FIGDEN_PT_real_dance'
    bl_space_type='VIEW_3D'
    bl_region_type='UI'
    bl_category='FIGDEN'
    def draw(self,context):
        s=context.scene.figden_settings
        for p in ('dance_style','intensity','dance_hip','dance_arms','dance_feet','dance_bounce','dance_style_secondary','dance_style_mix','dance_variety','dance_seed','bpm','beat_phase','dance_music'):
            self.layout.prop(s,p)
        if s.dance_music:
            for p in ('audio_path','beat_analyze_audio','dance_volume'):
                self.layout.prop(s,p)
        else:
            self.layout.prop(s,'duration')
        self.layout.operator('figden.real_dance')

CLASSES=(FIGDEN_OT_real_dance,FIGDEN_PT_real_dance)


