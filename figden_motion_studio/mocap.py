"""Beat-scaled motion capture sequencing using non-destructive NLA crossfades."""
import bpy
import math
import os
from .advanced import rig_for
from .audio import envelope, estimate_bpm
from bpy_extras.anim_utils import action_get_channelbag_for_slot

PREFIX='FIGDEN Mocap / '

def clips_for(rig, names):
    clips=[]
    cache={}
    for name in names:
        if name in cache:
            clips.append(cache[name]); continue
        action=bpy.data.actions.get(name)
        if not action or len(action.slots)!=1 or action.slots[0].target_id_type!='OBJECT':
            raise ValueError('Expected single OBJECT-slot action: '+name)
        slot=action.slots[0]
        bag=action_get_channelbag_for_slot(action,slot)
        if not bag or not len(bag.fcurves):
            raise ValueError('No animation curves: '+name)
        for curve in bag.fcurves:
            if not curve.data_path.startswith('pose.bones[') or curve.data_path.rsplit('.',1)[-1] not in ('rotation_euler','rotation_quaternion','location','scale'):
                raise ValueError('Use retargeted bone actions only: '+name)
            try:
                value=rig.path_resolve(curve.data_path)
                if curve.array_index>=len(value): raise ValueError('Invalid channel index')
                bone=rig.path_resolve(curve.data_path.rsplit('.',1)[0])
                if curve.data_path.endswith('rotation_quaternion') and bone.rotation_mode!='QUATERNION': raise ValueError('Quaternion mode mismatch')
                if curve.data_path.endswith('rotation_euler') and bone.rotation_mode in ('QUATERNION','AXIS_ANGLE'): raise ValueError('Euler mode mismatch')
            except ValueError:
                raise ValueError('Incompatible bone channel: '+curve.data_path)
        lo,hi=action.frame_range
        if hi-lo<1:
            raise ValueError('Clip too short: '+name)
        cache[name]=(action,slot,float(lo),float(hi))
        clips.append(cache[name])
    return clips

class FIGDEN_OT_mocap_discover(bpy.types.Operator):
    bl_idname='figden.mocap_discover'
    bl_label='Find Compatible Dance Actions'
    def execute(self,context):
        s=context.scene.figden_settings
        try:
            rig=rig_for(context)
            names=[]
            for action in bpy.data.actions:
                try:
                    clips_for(rig,[action.name])
                    names.append(action.name)
                except ValueError:
                    continue
            if not names:
                raise ValueError('No compatible bone Actions found')
            s.mocap_clips='; '.join(names)
            self.report({'INFO'},f'Found {len(names)} compatible actions')
            return {'FINISHED'}
        except Exception as exc:
            self.report({'ERROR'},str(exc))
            return {'CANCELLED'}

class FIGDEN_OT_mocap_sequence(bpy.types.Operator):
    bl_idname='figden.mocap_sequence'
    bl_label='Generate Full Song Mocap Choreography'
    use_editor:bpy.props.BoolProperty(default=False,options={'HIDDEN'})
    bl_options={'REGISTER','UNDO'}
    def execute(self,context):
        from . import _legacy_anatomical_guard
        if _legacy_anatomical_guard(context,self):
            return {'CANCELLED'}
        scene=context.scene
        s=scene.figden_settings
        created=[]
        sound=None
        ad=None
        old=None
        oldslot=None
        oldtracks=[]
        muted_sounds=[]
        timeline=(scene.frame_start,scene.frame_end,scene.frame_current,scene.frame_subframe,scene.sync_mode)
        try:
            rig=rig_for(context)
            if rig.data.pose_position!='POSE':
                raise ValueError('Use Pose Position')
            ad=rig.animation_data_create()
            old,oldslot=ad.action,ad.action_slot
            if ad.use_tweak_mode:
                raise ValueError('Exit NLA tweak mode')
            if any(not t.mute and not t.name.startswith(PREFIX) for t in ad.nla_tracks):
                raise ValueError('Mute unrelated NLA tracks before generating')
            if any(c.type=='IK' and not c.mute and c.influence>0 for b in rig.pose.bones for c in b.constraints):
                raise ValueError('Disable IK and remove dynamic locks first')
            if self.use_editor:
                from .editor import schedule
                edited=schedule(context)
            names=[n.strip() for n in s.mocap_clips.split(';') if n.strip()]
            if self.use_editor: names=[x[0] for x in edited]
            if not names:
                raise ValueError('Discover or enter semicolon-separated action names')
            clips=clips_for(rig,names)
            fps=scene.render.fps/scene.render.fps_base
            bpm=s.bpm
            phase=s.beat_phase
            duration=s.duration
            if s.dance_music:
                path=bpy.path.abspath(s.audio_path)
                if not os.path.isfile(path):
                    raise ValueError('Select a valid soundtrack')
                if s.beat_analyze_audio:
                    values,dt=envelope(path)
                    bpm=estimate_bpm(values,dt)
                    onset=[0]+[max(0,b-a) for a,b in zip(values,values[1:])]
                    bins=max(1,round(60/bpm/dt))
                    phase=max(range(bins),key=lambda k:sum(onset[k::bins]))*dt
                editor=scene.sequence_editor_create()
                for other in editor.strips:
                    if other.type=='SOUND' and not other.mute:
                        if other.name.startswith(('FIGDEN Mocap Soundtrack','FIGDEN Dance Soundtrack')):
                            muted_sounds.append(other)
                            other.mute=True
                        else:
                            raise ValueError('Mute other sound strips before generating: '+other.name)
                channel=max((x.channel for x in editor.strips),default=0)+1
                if channel>128:
                    raise ValueError('No free sequencer channel')
                sound=editor.strips.new_sound(name='FIGDEN Mocap Soundtrack',filepath=path,channel=channel,frame_start=1)
                sound.volume=s.dance_volume
                duration=sound.frame_final_duration/fps
            if self.use_editor and not s.dance_music:
                duration=(edited[-1][2]-1)/fps
            if not 0<duration<=1800 or bpm<=0:
                raise ValueError('Invalid duration or tempo')
            end=1+duration*fps
            period=60/bpm*fps*int(s.beats_per_clip)
            overlap=min(period*.4,s.mocap_blend_beats*60/bpm*fps)
            origin=1+phase*fps
            if not self.use_editor and (origin>=end or period<2):
                raise ValueError('Invalid beat grid')
            count=math.ceil((end-origin)/period)
            if self.use_editor:
                planned=[]
                offset=0.
                cycle=edited[-1][2]-1
                while True:
                    for j,(_,start,finish,blend) in enumerate(edited):
                        start+=offset; finish+=offset
                        if start>=end: break
                        planned.append((j,start,min(end,finish),blend,finish-start))
                        if len(planned)>1000: raise ValueError('Limit choreography to 1000 clips')
                    offset+=cycle
                    if not s.editor_repeat or not s.dance_music or 1+offset>=end: break
                count=len(planned)
            else:
                planned=[(i%len(clips),origin+i*period,min(end,origin+i*period+period+overlap),overlap if i else 0,period+overlap) for i in range(count)] if count<=1000 else []
            if count>1000:
                raise ValueError('Limit choreography to 1000 clips')
            oldtracks=[(t,t.mute) for t in ad.nla_tracks if t.name.startswith(PREFIX)]
            for t,_ in oldtracks:
                t.mute=True
            if old:
                old.use_fake_user=True
            ad.action=None
            # Separate tracks preserve crossfade stacking order.
            for i,(j,start,finish,blend,full_length) in enumerate(planned):
                action,slot,lo,hi=clips[j]
                action.use_fake_user=True
                if self.use_editor:
                    row=s.editor_clips[j]
                    base=lo
                    lo=base+row.source_start
                    hi=base+row.source_end if row.source_end else hi
                track=ad.nla_tracks.new()
                created.append(track)
                track.name=PREFIX+str(i+1).zfill(4)
                strip=track.strips.new(action.name,math.floor(start),action)
                strip.action_slot=slot
                strip.action_frame_start=lo
                strip.action_frame_end=hi
                if self.use_editor:
                    scale=1.0/row.speed
                    source_span=(finish-start)/scale
                    if source_span<hi-lo:
                        strip.action_frame_end=lo+source_span
                    strip.scale=scale
                    strip.repeat=max(1.0,source_span/(strip.action_frame_end-lo))
                else:
                    strip.scale=full_length/(hi-lo)
                strip.frame_start=start
                strip.frame_end=finish
                strip.blend_type='REPLACE'
                strip.extrapolation='NOTHING'
                strip.use_auto_blend=False
                strip.blend_in=min(blend,(finish-start)*.5)
                strip.blend_out=0
            scene.frame_start=1
            scene.frame_end=max(1,math.ceil(end)-1)
            if sound:
                scene.sync_mode='AUDIO_SYNC'
            scene.frame_set(1)
            s.bpm=bpm
            s.beat_phase=phase
            for t,_ in oldtracks:
                ad.nla_tracks.remove(t)
            if sound:
                for other in list(editor.strips):
                    if other!=sound and other.name.startswith(('FIGDEN Mocap Soundtrack','FIGDEN Dance Soundtrack')):
                        editor.strips.remove(other)
            self.report({'INFO'},f'{count} clips, {bpm:.2f} BPM, {scene.frame_end} frames')
            return {'FINISHED'}
        except Exception as exc:
            if ad:
                for t in created:
                    ad.nla_tracks.remove(t)
                for t,mute in oldtracks:
                    t.mute=mute
                ad.action=old
                if old and oldslot: ad.action_slot=oldslot
            if sound:
                editor.strips.remove(sound)
            for other in muted_sounds:
                other.mute=False
            scene.frame_start,scene.frame_end=timeline[:2]
            scene.sync_mode=timeline[4]
            scene.frame_set(timeline[2],subframe=timeline[3])
            self.report({'ERROR'},str(exc))
            return {'CANCELLED'}

class FIGDEN_OT_mocap_clear(bpy.types.Operator):
    bl_idname='figden.mocap_clear'
    bl_label='Remove Generated Mocap Tracks'
    bl_options={'REGISTER','UNDO'}
    def execute(self,context):
        from . import _legacy_anatomical_guard
        if _legacy_anatomical_guard(context,self):
            return {'CANCELLED'}
        try:
            rig=rig_for(context)
            ad=rig.animation_data
            if ad:
                for t in list(ad.nla_tracks):
                    if t.name.startswith(PREFIX):
                        ad.nla_tracks.remove(t)
            return {'FINISHED'}
        except Exception as exc:
            self.report({'ERROR'},str(exc))
            return {'CANCELLED'}

class FIGDEN_PT_mocap(bpy.types.Panel):
    bl_label='Motion Capture Choreography'
    bl_idname='FIGDEN_PT_mocap'
    bl_space_type='VIEW_3D'
    bl_region_type='UI'
    bl_category='FIGDEN'
    def draw(self,context):
        s=context.scene.figden_settings
        self.layout.operator('figden.mocap_discover')
        for p in ('mocap_clips','bpm','beat_phase','beats_per_clip','mocap_blend_beats','dance_music'):
            self.layout.prop(s,p)
        for p in (('audio_path','beat_analyze_audio','dance_volume') if s.dance_music else ('duration',)):
            self.layout.prop(s,p)
        self.layout.operator('figden.mocap_sequence')
        self.layout.operator('figden.mocap_clear')

CLASSES=(FIGDEN_OT_mocap_discover,FIGDEN_OT_mocap_sequence,FIGDEN_OT_mocap_clear,FIGDEN_PT_mocap)
