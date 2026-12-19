"""Prompt-driven motion composition and non-destructive timed performance overlays."""
import bpy
import math
import json
from pathlib import Path
from bisect import bisect_right
from mathutils import Quaternion, Euler
from bpy_extras.anim_utils import action_get_channelbag_for_slot
from .advanced import rig_for
from .procedural import PRESETS, MOTION_ITEMS
from .sequence import generate_sequence
from .mocap import clips_for
from .universal_rig import resolve,preset_tracks,rotation_offset,family,require_fk
from .expressive_core import (motion_plan,lyric_cues,expression_cues,interpolate_angles,
                             EMOTION_FACE,EMOTION_WEIGHT)
from .facial import facial_action,shape_action,mapping as face_mapping
from .director import report_text

def active_clip(rig):
    ad=rig.animation_data
    if not ad or not ad.action: raise ValueError('Apply a body Action first')
    if ad.use_tweak_mode or any(not track.mute for track in ad.nla_tracks):
        raise ValueError('Exit NLA tweak mode and mute active NLA tracks')
    action,slot,lo,hi=clips_for(rig,[ad.action.name])[0]
    if ad.action_slot!=slot or len(action.layers)!=1 or len(action.layers[0].strips)!=1:
        raise ValueError('Use a single-slot, single-layer body Action')
    return ad,action,slot,lo,hi

def sample_frames(lo,hi,extra=(),limit=6000):
    step=max(1,math.ceil((hi-lo)/limit))
    return sorted({lo,hi,*range(math.ceil(lo),math.floor(hi)+1,step),*(f for f in extra if lo<=f<=hi)})

def replace_vector(bag,path,frames,values):
    for curve in list(bag.fcurves):
        if curve.data_path==path: bag.fcurves.remove(curve)
    for axis in range(len(values[0])):
        curve=bag.fcurves.new(path,index=axis)
        curve.keyframe_points.add(len(frames))
        curve.keyframe_points.foreach_set('co',[v for f,x in zip(frames,values) for v in (f,float(x[axis]))])
        for key in curve.keyframe_points: key.interpolation='LINEAR'
        curve.update()

def assign_copy(context,rig,ad,source,output):
    slot=ad.action_slot
    old_motion=context.scene.figden_settings.motion
    scene=context.scene
    frame,sub=scene.frame_current,scene.frame_subframe
    try:
        source.use_fake_user=True
        output.use_fake_user=True
        ad.action=output
        ad.action_slot=output.slots[0]
        context.scene.figden_settings.motion=output.name
        scene.frame_set(frame,subframe=sub)
    except Exception:
        ad.action=source; ad.action_slot=slot
        context.scene.figden_settings.motion=old_motion
        scene.frame_set(frame,subframe=sub)
        raise

def cues_for(context,lyrics):
    scene=context.scene
    s=scene.figden_settings
    fps=scene.render.fps/scene.render.fps_base
    if lyrics:
        path=Path(bpy.path.abspath(s.lyric_file))
        if not path.is_file(): raise ValueError('Select a timestamped .lrc lyric file')
        if path.stat().st_size>1024*1024: raise ValueError('Lyric file exceeds 1 MB')
        cues=lyric_cues(path.read_text(encoding='utf-8-sig'))
        origin=scene.frame_start
    else:
        cues=expression_cues(s.performance_emotion,0,s.duration)
        origin=scene.frame_current
    return [dict(c,start=origin+c['start']*fps,end=origin+c['end']*fps) for c in cues]

def compose_prompt(context):
    scene=context.scene; s=scene.figden_settings
    rig=rig_for(context)
    cues=motion_plan(s.motion_prompt,{item[0] for item in MOTION_ITEMS},s.duration)
    fps=scene.render.fps/scene.render.fps_base
    clips=[(c['preset'],c['end']-c['start']) for c in cues]
    if any(seconds*fps<4 for _,seconds in clips): raise ValueError('Use at least four frames per motion')
    grid=[1]+[1+c['end']*fps for c in cues]
    action=generate_sequence(scene,rig,clips,s.intensity,0,exact_grid=grid,clip_weights=[c['weight'] for c in cues])
    action.name='FIGDEN Prompt Motion'
    action['figden_prompt_cues']=json.dumps(cues,separators=(',',':'))
    s.motion=action.name
    return action,cues

def overlay_gestures(context,rig,cues):
    """Copy a single body Action and bake additive, bounded upper-body offsets."""
    s=context.scene.figden_settings
    ad,source,slot,lo,hi=active_clip(rig)
    source_bag=action_get_channelbag_for_slot(source,slot)
    mapping=resolve(rig); native=family(rig,mapping)=='MPFB'
    plans=[]
    touched={}
    for cue in cues:
        a,b=max(lo,cue['start']),min(hi,cue['end'])
        if b-a<1: continue
        raw=[]
        for role,axis,angles in PRESETS[cue['preset']][1]:
            if role.startswith(('upperleg','lowerleg','foot','toe')) or role in ('root','jaw'): continue
            if role=='spine03' and role not in mapping: role='spine05'
            raw.append((role,axis,angles))
        mapped,_=preset_tracks(rig,raw,mapping)
        tracks={}
        for role,name,axis,angles in mapped:
            bone=rig.pose.bones[name]
            if bone.rotation_mode=='AXIS_ANGLE': raise ValueError('Use Euler/quaternion upper-body bones')
            prop='rotation_quaternion' if bone.rotation_mode=='QUATERNION' else 'rotation_euler'
            path=bone.path_from_id(prop)
            tracks[path]=(role,axis,angles)
            touched[path]=bone
        plans.append((a,b,tracks,cue['emotion']))
    if not plans or not touched: raise ValueError('No emotion cues overlap this Action')
    require_fk(rig,touched.values())
    extra=[a+(b-a)*i/4 for a,b,_,_ in plans for i in range(5)]
    frames=sample_frames(lo,hi,extra)
    if len(frames)>12000: raise ValueError('Reduce cue count or clip length')
    # Cues are sorted and non-overlapping. Evaluate lookup without scanning all cues per sample.
    starts=[p[0] for p in plans]
    lookup={}
    for curve in source_bag.fcurves:
        if curve.data_path in touched: lookup.setdefault(curve.data_path,{})[curve.array_index]=curve
    out=source.copy()
    try:
        out.name=source.name+' / Expressive'
        bag=action_get_channelbag_for_slot(out,out.slots[0])
        for path,bone in touched.items():
            quat=bone.rotation_mode=='QUATERNION'
            mode=bone.rotation_mode
            rest=list(bone.rotation_quaternion if quat else bone.rotation_euler)
            fc=lookup.get(path,{})
            values=[]; previous=None
            for frame in frames:
                original=[fc[i].evaluate(frame) if i in fc else rest[i] for i in range(len(rest))]
                q=Quaternion(original) if quat else Euler(original,mode).to_quaternion()
                if q.magnitude<1e-8: q=Quaternion()
                q.normalize()
                k=bisect_right(starts,frame)-1
                if k>=0:
                    a,b,tracks,label=plans[k]
                    if a<=frame<=b and path in tracks:
                        role,axis,angles=tracks[path]
                        angle=interpolate_angles(angles,(frame-a)/(b-a))
                        degrees=max(-35.,min(35.,angle*s.expression_strength*EMOTION_WEIGHT[label]))
                        q=q @ rotation_offset(bone,role,axis,math.radians(degrees),native)
                if quat:
                    if previous is not None and q.dot(previous)<0: q.negate()
                    result=q
                else: result=q.to_euler(mode,previous) if previous is not None else q.to_euler(mode)
                previous=result.copy(); values.append(tuple(result))
            replace_vector(bag,path,frames,values)
        out['figden_emotion_cues']=json.dumps([{'start_frame':c['start'],'end_frame':c['end'],'emotion':c['emotion']} for c in cues],separators=(',',':'))
        out['figden_emotion_overlay']='Lexical / procedural'
        assign_copy(context,rig,ad,source,out)
        return out,len(plans)
    except Exception:
        bpy.data.actions.remove(out)
        raise

def emotion_face(context,cues):
    scene=context.scene; s=scene.figden_settings
    channels={EMOTION_FACE[c['emotion']] for c in cues if EMOTION_FACE[c['emotion']]}
    if not channels: raise ValueError('No recognized facial expression cues')
    available=set(channels)
    mesh=s.face_mesh
    if s.face_backend!='BONES' and mesh and mesh.type=='MESH' and mesh.data.shape_keys:
        keys=mesh.data.shape_keys; mapped=face_mapping(s)
        available={c for c in channels if mapped.get(c) and keys.key_blocks.get(mapped[c]) and keys.key_blocks.get(mapped[c])!=keys.reference_key}
        if not available: raise ValueError('Map compatible expression shape keys; no facial rig was invented')
    missing=sorted(channels-available)
    fps=scene.render.fps/scene.render.fps_base
    events={}
    for cue in cues:
        a,b=cue['start'],cue['end']
        ch=EMOTION_FACE[cue['emotion']]
        if ch not in available or b-a<1: continue
        edge=min((b-a)*.3,.18*fps)
        events[a]={}
        events[a+edge]={ch:s.expression_strength}
        events[b-edge]={ch:s.expression_strength}
        events[b]={}
    if not events: raise ValueError('No compatible facial expression cues')
    if s.face_backend!='BONES' and mesh and mesh.type=='MESH' and mesh.data.shape_keys:
        act=shape_action(context,'FIGDEN Emotion Face',events,sorted(available))
    else:
        act=facial_action(context,'FIGDEN Emotion Face',events,sorted(available))
    act['figden_emotion_face']=True
    return act,missing

class FIGDEN_OT_motion_prompt(bpy.types.Operator):
    bl_idname='figden.motion_prompt'
    bl_label='Compose Motion from Prompt'
    bl_options={'REGISTER','UNDO'}
    def execute(self,context):
        from . import _legacy_anatomical_guard
        if _legacy_anatomical_guard(context,self):
            return {'CANCELLED'}
        try:
            action,cues=compose_prompt(context)
            report_text(context.scene,'Motion Prompt Plan',[f"{c['start']:.2f}–{c['end']:.2f}s: {c['preset']} (weight {c['weight']:.2f})" for c in cues])
            self.report({'INFO'},f'Created {action.name}: {len(cues)} timed motions')
            return {'FINISHED'}
        except Exception as exc:
            self.report({'ERROR'},str(exc)); return {'CANCELLED'}

class FIGDEN_OT_lyric_analysis(bpy.types.Operator):
    bl_idname='figden.lyric_analysis'
    bl_label='Analyze Timed Lyrics'
    def execute(self,context):
        try:
            cues=cues_for(context,True)
            name=report_text(context.scene,'Lyric Cue Plan',
                ['Lexical emotion inference; timing from LRC, not transcribed audio. No lyric text retained.']+
                [f"{c['start']:.1f}–{c['end']:.1f} frames: {c['emotion']} / {c['preset']}" for c in cues])
            self.report({'INFO'},f'{len(cues)} timed cues; see {name}')
            return {'FINISHED'}
        except Exception as exc:
            self.report({'ERROR'},str(exc)); return {'CANCELLED'}

class FIGDEN_OT_emotion_gestures(bpy.types.Operator):
    bl_idname='figden.emotion_gestures'
    bl_label='Add Expressive Gestures (Copy Action)'
    bl_options={'REGISTER','UNDO'}
    def execute(self,context):
        from . import _legacy_anatomical_guard
        if _legacy_anatomical_guard(context,self):
            return {'CANCELLED'}
        try:
            action,n=overlay_gestures(context,rig_for(context),cues_for(context,context.scene.figden_settings.emotion_use_lyrics))
            self.report({'INFO'},f'{n} cue intervals baked; original Action retained')
            return {'FINISHED'}
        except Exception as exc:
            self.report({'ERROR'},str(exc)); return {'CANCELLED'}

class FIGDEN_OT_emotion_face(bpy.types.Operator):
    bl_idname='figden.emotion_face'
    bl_label='Create Facial Emotion Action'
    bl_options={'REGISTER','UNDO'}
    def execute(self,context):
        from . import _legacy_anatomical_guard
        if _legacy_anatomical_guard(context,self):
            return {'CANCELLED'}
        try:
            act,missing=emotion_face(context,cues_for(context,context.scene.figden_settings.emotion_use_lyrics))
            self.report({'WARNING'} if missing else {'INFO'},'Created '+act.name+'; layer separately'+('; missing: '+', '.join(missing) if missing else ''))
            return {'FINISHED'}
        except Exception as exc:
            self.report({'ERROR'},str(exc)); return {'CANCELLED'}

class FIGDEN_PT_expressive(bpy.types.Panel):
    bl_label='Expressive Motion Studio'
    bl_idname='FIGDEN_PT_expressive'
    bl_space_type='VIEW_3D'
    bl_region_type='UI'
    bl_category='FIGDEN'
    def draw(self,context):
        s=context.scene.figden_settings; l=self.layout
        l.prop(s,'character')
        l.prop(s,'motion_prompt')
        l.prop(s,'duration',text='Default motion seconds')
        l.prop(s,'intensity')
        l.operator('figden.motion_prompt')
        l.separator()
        l.prop(s,'emotion_use_lyrics')
        if s.emotion_use_lyrics:
            l.prop(s,'lyric_file'); l.operator('figden.lyric_analysis')
        else: l.prop(s,'performance_emotion')
        l.prop(s,'expression_strength')
        l.operator('figden.emotion_gestures')
        l.prop(s,'face_mesh')
        l.operator('figden.emotion_face')
        l.operator('figden.layer_face')
        l.separator()
        for p in ('foot_assist_strength','foot_assist_max','foot_assist_tolerance','foot_assist_speed'): l.prop(s,p)
        l.operator('figden.stabilize_contacts')
        l.operator('figden.motion_review')

CLASSES=(FIGDEN_OT_motion_prompt,FIGDEN_OT_lyric_analysis,FIGDEN_OT_emotion_gestures,FIGDEN_OT_emotion_face,FIGDEN_PT_expressive)
