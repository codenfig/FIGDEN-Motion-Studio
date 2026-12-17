"""Prompt-directed recombination of locally learned dance examples into one Action."""
import bpy
import math
import json
from mathutils import Euler,Quaternion,Vector
from bpy_extras.anim_utils import action_get_channelbag_for_slot
from .advanced import rig_for
from .library import entries
from .portable_motion import compatible
from .mocap import clips_for
from .universal_rig import require_fk,travel_bone
from .facial import curves_action
from .director import report_text
from .remix_core import parse_prompt,asset_choices,smoothstep

def motion_channels(rig,action):
    _,slot,lo,hi=clips_for(rig,[action.name])[0]
    if len(action.layers)!=1 or len(action.layers[0].strips)!=1: raise ValueError('Use single-layer learned Actions')
    bag=action_get_channelbag_for_slot(action,slot)
    groups={}
    root=travel_bone(rig)
    for c in bag.fcurves: groups.setdefault(c.data_path,{})[c.array_index]=c
    rotations={}; travel=None
    for path,curves in groups.items():
        bone=rig.path_resolve(path.rsplit('.',1)[0])
        prop=path.rsplit('.',1)[-1]
        n=4 if prop=='rotation_quaternion' else 3
        if set(curves)!=set(range(n)): raise ValueError('Learned source needs complete transform vectors')
        if prop in ('rotation_euler','rotation_quaternion'):
            rotations[path]=(bone,curves)
        elif prop=='location' and bone==root and not bone.parent and not bone.bone.use_connect and not any(bone.lock_location):
            travel=(bone,curves)
        else: raise ValueError('Remix supports rotations and unlocked top-level root translation only')
    if not rotations: raise ValueError('No rotation samples')
    return lo,hi,rotations,travel

def q_at(source,path,frame):
    item=source[2].get(path)
    if item is None: return Quaternion()
    bone,curves=item
    v=[curves[i].evaluate(frame) for i in range(len(curves))]
    if not all(math.isfinite(x) for x in v): raise ValueError('Nonfinite learned rotation')
    q=Quaternion(v) if path.endswith('rotation_quaternion') else Euler(v,bone.rotation_mode).to_quaternion()
    if q.magnitude<1e-8: raise ValueError('Invalid learned quaternion')
    q.normalize(); return q

def root_at(source,frame):
    if source[3] is None: return Vector((0,0,0))
    curves=source[3][1]
    v=Vector([curves[i].evaluate(frame) for i in range(3)])
    if not all(math.isfinite(x) for x in v): raise ValueError('Nonfinite learned travel')
    return v

def compose(context):
    scene=context.scene; s=scene.figden_settings; rig=rig_for(context)
    if rig.data.pose_position!='POSE': raise ValueError('Use Pose Position')
    ad=rig.animation_data_create()
    if ad.use_tweak_mode or ad.drivers or any(not t.mute for t in ad.nla_tracks):
        raise ValueError('Mute NLA tracks and remove animation drivers before remixing')
    require_fk(rig)
    phrases=parse_prompt(s.remix_prompt)
    bpm=s.bpm; fps=scene.render.fps/scene.render.fps_base
    duration=sum(p['beats'] for p in phrases)*60/bpm
    if duration>600 or duration*fps>12000: raise ValueError('Remix limit: 600 seconds or 12000 frames')
    candidates=[m for m in entries() if compatible(rig,m)]
    old_motion=s.motion; old_action=ad.action; old_slot=ad.action_slot
    old_time=(scene.frame_start,scene.frame_end,scene.frame_current,scene.frame_subframe)
    loaded=[]; cache={}; usage={}; last=None; segments=[]; plan=[]; output=None
    try:
        cursor=0.
        for i,p in enumerate(phrases):
            choices=asset_choices(candidates,p,bpm,usage,last,s.dance_seed+i)
            chosen=None
            for m,cycles in choices:
                key=m['asset']
                if key not in cache:
                    try:
                        if 'FINISHED' not in bpy.ops.figden.library_load(asset=key): continue
                        a=bpy.data.actions[s.motion]; loaded.append(a)
                        cache[key]=motion_channels(rig,a)
                    except (ValueError,KeyError,RuntimeError): cache[key]=None
                if cache[key] is None: continue
                source=cache[key]
                if len(segments)+cycles>256: raise ValueError('Remix exceeds 256 clip cycles')
                chosen=m; break
            if chosen is None: raise ValueError('No compatible learned example for '+(p['label'] or 'auto')+'; save matching motions first')
            length=p['beats']*60/bpm*fps
            for cycle in range(cycles):
                start=cursor+length*cycle/cycles; end=cursor+length*(cycle+1)/cycles
                if end-start<2: raise ValueError('Source cycle too short')
                segments.append((start,end,source))
            plan.append({'asset':chosen['asset'],'name':chosen['name'],'beats':p['beats'],'cycles':cycles,'start':cursor/fps,'end':(cursor+length)/fps})
            cursor+=length
            last=chosen['asset']; usage[last]=usage.get(last,0)+1
        bones={}
        for _,_,src in segments: bones.update({p:b for p,(b,_) in src[2].items()})
        if len(bones)>120: raise ValueError('Remix supports at most 120 rotation channels')
        require_fk(rig,bones.values())
        root=travel_bone(rig)
        has_travel=any(src[3] is not None for _,_,src in segments)
        if has_travel: require_fk(rig,[root])
        tracks={}; previous={}; translation=Vector((0,0,0)); prior={}
        # At a phrase/cycle boundary transition from the exact previous end, without restarting root travel.
        for index,(start,end,src) in enumerate(segments):
            lo,hi=src[:2]; span=end-start
            fade=min(s.remix_transition*fps,span*.35)
            frames=sorted({start,end,*range(math.ceil(start),math.floor(end)+1)})
            start_root=root_at(src,lo)
            for offset in frames:
                frame=1+offset; source_frame=lo+(hi-lo)*(offset-start)/span
                weight=smoothstep((offset-start)/max(fade,1e-6)) if index else 1.
                for path,bone in bones.items():
                    q=q_at(src,path,source_frame)
                    if index: q=prior[path].slerp(q,weight)
                    prev=previous.get(path)
                    if path.endswith('rotation_quaternion'):
                        if prev is not None and q.dot(prev)<0: q.negate()
                        vals=q
                    else: vals=q.to_euler(bone.rotation_mode,prev) if prev is not None else q.to_euler(bone.rotation_mode)
                    previous[path]=vals.copy()
                    for j,v in enumerate(vals): tracks.setdefault((path,j),{})[frame]=float(v)
                if has_travel:
                    local=translation+(root_at(src,source_frame)-start_root)*weight
                    for j,v in enumerate(local): tracks.setdefault((root.path_from_id('location'),j),{})[frame]=float(v)
            prior={path:q_at(src,path,hi) for path in bones}
            translation+=root_at(src,hi)-start_root
        output=curves_action(rig,'FIGDEN Learned Dance Remix',tracks,'OBJECT')
        output['figden_remix_plan']=json.dumps(plan,separators=(',',':'))
        output['figden_remix_bpm']=bpm
        if old_action: old_action.use_fake_user=True
        ad.action=output; ad.action_slot=output.slots[0]
        scene.frame_start=1; scene.frame_end=max(2,round(1+cursor)); scene.frame_set(1)
        s.motion=output.name
        return output,plan
    except Exception:
        if output:
            ad.action=old_action
            if old_action: ad.action_slot=old_slot
            bpy.data.actions.remove(output)
        scene.frame_start,scene.frame_end=old_time[:2]
        scene.frame_set(old_time[2],subframe=old_time[3]); s.motion=old_motion
        raise
    finally:
        for action in loaded:
            if action.users<=1: bpy.data.actions.remove(action)

class FIGDEN_OT_remix_dance(bpy.types.Operator):
    bl_idname='figden.remix_dance'
    bl_label='Compose Learned Dance Remix'
    bl_options={'REGISTER','UNDO'}
    def execute(self,context):
        try:
            action,plan=compose(context)
            report_text(context.scene,'Learned Remix Plan',[f"{p['start']:.2f}–{p['end']:.2f}s: {p['name']} ({p['beats']} beats; {p['cycles']} cycles)" for p in plan])
            self.report({'INFO'},f'Baked {len(plan)} learned phrases into one Action; source library unchanged')
            return {'FINISHED'}
        except Exception as exc:
            self.report({'ERROR'},str(exc)); return {'CANCELLED'}

class FIGDEN_PT_remix(bpy.types.Panel):
    bl_label='Learned Dance Remix'
    bl_idname='FIGDEN_PT_remix'
    bl_space_type='VIEW_3D'
    bl_region_type='UI'
    bl_category='FIGDEN'
    bl_options={'DEFAULT_CLOSED'}
    def draw(self,context):
        s=context.scene.figden_settings; l=self.layout
        l.prop(s,'character'); l.prop(s,'remix_prompt'); l.prop(s,'bpm')
        l.prop(s,'dance_seed'); l.prop(s,'remix_transition')
        l.operator('figden.remix_dance',icon='ACTION')
        l.label(text='Example: gentle hip hop 8 beats; energetic auto 16 beats')

CLASSES=(FIGDEN_OT_remix_dance,FIGDEN_PT_remix)
