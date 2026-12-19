"""Timed phoneme/viseme and facial shape-key actions, plus bone gaze."""
import bpy
import json
import math
import re
from mathutils import Quaternion, Vector
from .rigging import find_armature

GROUPS = {
    'A':'AA AE AH AY AW', 'B':'B M P', 'C':'EH EY IH IY Y',
    'D':'AO OW OY', 'E':'UH UW W', 'F':'F V',
    'G':'L TH DH', 'H':'CH JH SH ZH S Z T D N K G R HH NG',
    'X':'SIL SP PAU REST'
}
PHONEMES = {p:v for v,ps in GROUPS.items() for p in ps.split()}
EXPRESSIONS = ('Smile','Frown','Surprise','Anger','Sadness','Blink')
CHANNELS = tuple(GROUPS) + EXPRESSIONS

def mapping(settings):
    data=json.loads(settings.face_mapping)
    if not isinstance(data,dict):
        raise ValueError('Mapping must be a JSON object')
    if any(k not in CHANNELS or not isinstance(v,str) or not v for k,v in data.items()):
        raise ValueError('Map known channels to shape-key names')
    if len(set(data.values()))!=len(data):
        raise ValueError('Use distinct shape keys for each channel')
    return data

def face(context):
    s=context.scene.figden_settings
    mesh=s.face_mesh
    if not mesh or mesh.type!='MESH' or not mesh.data.shape_keys:
        raise ValueError('Select a facial mesh with expression/viseme shape keys')
    return mesh.data.shape_keys

def curves_action(owner,name,tracks,id_type):
    if not tracks:
        raise ValueError('No animation channels')
    action=bpy.data.actions.new(name)
    try:
        slot=action.slots.new(id_type=id_type,name=owner.name)
        bag=action.layers.new('Face').strips.new(type='KEYFRAME').channelbag(slot,ensure=True)
        for (path,index),samples in tracks.items():
            curve=bag.fcurves.new(path,index=index)
            points=sorted(samples.items())
            curve.keyframe_points.add(len(points))
            curve.keyframe_points.foreach_set('co',[v for pair in points for v in pair])
            for key in curve.keyframe_points:
                key.interpolation='LINEAR'
            curve.update()
        action.use_fake_user=True
        return action
    except Exception:
        bpy.data.actions.remove(action)
        raise

def shape_action(context,name,events,channels):
    s=context.scene.figden_settings
    keys=face(context)
    m=mapping(s)
    tracks={}
    for channel in channels:
        key=keys.key_blocks.get(m.get(channel,''))
        if not key or key==keys.reference_key:
            raise ValueError('Map a non-Basis shape key for '+channel)
        tracks[(key.path_from_id('value'),0)]={frame:values.get(channel,0)*s.intensity for frame,values in events.items()}
    action=curves_action(keys,name,tracks,'KEY')
    s.motion=action.name
    return action


# Prototype offsets in armature rest space, scaled by head length.
def bone_face_action(context,name,events,channels):
    s=context.scene.figden_settings
    rig=find_armature(s.character or context.active_object)
    if not rig or 'head' not in rig.pose.bones:
        raise ValueError('Select a supported facial rig')
    profiles={}
    def pair(channel,stem,x,y,z):
        for side,sign in (('L',1),('R',-1)):
            profiles.setdefault(channel,{})[stem+'.'+side]=(sign*x,y,z)
    pair('Smile','oris03',.025,0,.025)
    pair('Frown','oris03',.008,0,-.025)
    pair('Surprise','oculi01',0,0,.025)
    pair('Anger','oculi01',-.012,0,-.018)
    pair('Sadness','oculi01',-.008,0,.015)
    pair('Blink','orbicularis03',0,0,-.055)
    pair('Blink','orbicularis04',0,0,.025)
    for ch,width,forward in [('A',0,0),('B',0,0),('C',.025,0),('D',-.015,-.018),('E',-.025,-.025),('F',.008,0),('G',0,0),('H',.008,0)]:
        pair(ch,'oris03',width,forward,0)
    # Rest-space offsets: experimental, require visual calibration per mesh.
    for ch,upper,lower,forward in [
        ('A',.012,-.012,0),('B',-.008,.008,0),
        ('C',.006,-.005,0),('D',.006,-.008,-.012),
        ('E',-.004,.005,-.022),('F',0,.018,.004),
        ('G',.004,-.004,0),('H',0,0,0)]:
        profiles.setdefault(ch,{})['oris05']=(0,forward,upper)
        profiles[ch]['oris01']=(0,forward,lower)
    profiles['G']['tongue04']=(0,-.004,.025)
    jaw={'A':18,'B':0,'C':7,'D':12,'E':5,'F':3,'G':7,'H':5,'Surprise':15}
    names={n for c in channels for n in profiles.get(c,{})}
    if any(c in jaw for c in channels):
        names.add('jaw')
    missing=names-set(rig.pose.bones.keys())
    if missing:
        raise ValueError('Missing facial bones: '+', '.join(sorted(missing)))
    tracks={}
    scale=rig.data.bones['head'].length
    for n in sorted(names):
        bone=rig.pose.bones[n]
        if bone.constraints:
            raise ValueError('Calibrate constrained facial bone: '+n)
        inv=bone.bone.matrix_local.to_3x3().inverted()
        for frame,weights in events.items():
            if n=='jaw':
                if bone.rotation_mode=='AXIS_ANGLE':
                    raise ValueError('Use Euler or quaternion jaw rotation')
                angle=sum(jaw.get(c,0)*w for c,w in weights.items())
                q=Quaternion((inv @ Vector((1,0,0))).normalized(),math.radians(angle)*s.intensity*(s.lip_jaw if any(c in GROUPS for c in channels) else 1))
                prop='rotation_quaternion' if bone.rotation_mode=='QUATERNION' else 'rotation_euler'
                values=q if bone.rotation_mode=='QUATERNION' else q.to_euler(bone.rotation_mode)
            else:
                prop='location'
                delta=Vector((0,0,0))
                for c,w in weights.items():
                    delta+=Vector(profiles.get(c,{}).get(n,(0,0,0)))*w
                if any(c in GROUPS for c in channels):
                    gain={'oris05':s.lip_upper,'oris01':s.lip_lower,'tongue04':s.lip_tongue}.get(n,s.lip_width)
                    delta.x*=gain
                    delta.z*=gain
                    delta.y*=s.lip_forward
                    if n=='tongue04':
                        delta.y*=s.lip_tongue
                values=inv @ delta * scale * s.intensity
            path=bone.path_from_id(prop)
            for i,value in enumerate(values):
                tracks.setdefault((path,i),{})[frame]=value
    action=curves_action(rig,name+' Bones',tracks,'OBJECT')
    s.motion=action.name
    return action

def facial_action(context,name,events,channels):
    s=context.scene.figden_settings
    if s.face_backend!='BONES':
        mesh=s.face_mesh
        if mesh and mesh.type=='MESH' and mesh.data.shape_keys:
            keys=mesh.data.shape_keys
            m=mapping(s)
            if all(keys.key_blocks.get(m.get(c,'')) and keys.key_blocks.get(m.get(c,''))!=keys.reference_key for c in channels):
                return shape_action(context,name,events,channels)
        if s.face_backend=='SHAPES':
            raise ValueError('Map all requested shape keys first')
    return bone_face_action(context,name,events,channels)

def timed_cues(path):
    with open(path,encoding='utf-8') as f:
        data=json.load(f)
    raw=data.get('mouthCues',data.get('phonemes',[]))
    cues=[]
    last=0
    for item in raw:
        start,end=float(item['start']),float(item['end'])
        token=str(item.get('phoneme',item.get('value',''))).upper()
        if 'mouthCues' in data:
            viseme={'A':'B','B':'H','C':'C','D':'A','E':'D','F':'E','G':'F','H':'G','X':'X'}.get(token)
        else:
            viseme=PHONEMES.get(re.sub(r'[012]$','',token))
        if not viseme or not math.isfinite(start) or not math.isfinite(end) or start<last or end<=start:
            raise ValueError('Invalid or overlapping timed cue: '+token)
        cues.append((start,end,viseme))
        last=end
    if not cues:
        raise ValueError('No timed cues found')
    return cues

def viseme_events(cues,origin,fps,smoothing=.025):
    # Keep fractional frames and blend across contiguous cue boundaries.
    events={float(origin):{}}
    for i,(start,end,v) in enumerate(cues):
        a=origin+start*fps
        b=origin+end*fps
        edge=min((b-a)*.24,fps*smoothing)
        weights={v:1.0} if v!='X' else {}
        if i==0 or start>cues[i-1][1]+1e-7:
            events[a]={}
        events[a+edge]=weights
        events[b-edge]=weights.copy()
        if i==len(cues)-1 or cues[i+1][0]>end+1e-7:
            events[b]={}
    return events

class FIGDEN_OT_visemes(bpy.types.Operator):
    bl_idname='figden.phoneme_lipsync'
    bl_label='Generate Timed Viseme Action'
    bl_options={'REGISTER','UNDO'}
    def execute(self,context):
        from . import _legacy_anatomical_guard
        if _legacy_anatomical_guard(context,self):
            return {'CANCELLED'}
        s=context.scene.figden_settings
        try:
            cues=timed_cues(bpy.path.abspath(s.phoneme_path))
            fps=context.scene.render.fps/context.scene.render.fps_base
            origin=context.scene.frame_current
            events=viseme_events(cues,origin+s.lip_offset*fps,fps,s.lip_smoothing)
            action=facial_action(context,'FIGDEN Visemes',events,tuple(k for k in GROUPS if k!='X'))
            self.report({'INFO'},'Created '+action.name+'; layer on rig or shape keys according to Action slot')
        except Exception as exc:
            self.report({'ERROR'},str(exc))
            return {'CANCELLED'}
        return {'FINISHED'}

class FIGDEN_OT_expression(bpy.types.Operator):
    bl_idname='figden.facial_expression'
    bl_label='Generate Expression Action'
    bl_options={'REGISTER','UNDO'}
    def execute(self,context):
        from . import _legacy_anatomical_guard
        if _legacy_anatomical_guard(context,self):
            return {'CANCELLED'}
        s=context.scene.figden_settings
        try:
            start=context.scene.frame_current
            span=max(4,round(s.duration*context.scene.render.fps/context.scene.render.fps_base))
            channel=s.expression
            events={start:{},start+span//4:{channel:1},start+3*span//4:{channel:1},start+span:{}}
            action=facial_action(context,'FIGDEN '+channel,events,(channel,))
            self.report({'INFO'},'Created '+action.name)
        except Exception as exc:
            self.report({'ERROR'},str(exc))
            return {'CANCELLED'}
        return {'FINISHED'}

class FIGDEN_OT_blink(bpy.types.Operator):
    bl_idname='figden.eye_blink'
    bl_label='Generate Blink Action'
    bl_options={'REGISTER','UNDO'}
    def execute(self,context):
        from . import _legacy_anatomical_guard
        if _legacy_anatomical_guard(context,self):
            return {'CANCELLED'}
        s=context.scene.figden_settings
        try:
            fps=context.scene.render.fps/context.scene.render.fps_base
            start=context.scene.frame_current
            end=start+max(2,round(s.duration*fps))
            events={start:{},end:{}}
            for f in range(start+max(1,round(.5*fps)),end-1,max(3,round(s.blink_interval*fps))):
                events[f]={}
                events[f+1]={'Blink':1}
                events[f+2]={}
            action=facial_action(context,'FIGDEN Blink',events,('Blink',))
            self.report({'INFO'},'Created '+action.name)
        except Exception as exc:
            self.report({'ERROR'},str(exc))
            return {'CANCELLED'}
        return {'FINISHED'}

class FIGDEN_OT_gaze(bpy.types.Operator):
    bl_idname='figden.eye_gaze'
    bl_label='Generate Eye Gaze Action'
    bl_options={'REGISTER','UNDO'}
    def execute(self,context):
        from . import _legacy_anatomical_guard
        if _legacy_anatomical_guard(context,self):
            return {'CANCELLED'}
        s=context.scene.figden_settings
        try:
            rig=find_armature(s.character or context.active_object)
            if not rig or any(n not in rig.pose.bones for n in ('eye.L','eye.R')):
                raise ValueError('Select MPFB rig with eye.L and eye.R')
            start=context.scene.frame_current
            span=max(4,round(s.duration*context.scene.render.fps/context.scene.render.fps_base))
            tracks={}
            for n in ('eye.L','eye.R'):
                bone=rig.pose.bones[n]
                if bone.rotation_mode=='AXIS_ANGLE':
                    raise ValueError('Use Euler or quaternion eye rotation')
                path=bone.path_from_id('rotation_quaternion' if bone.rotation_mode=='QUATERNION' else 'rotation_euler')
                for frame,weight in ((start,0),(start+span//4,1),(start+3*span//4,1),(start+span,0)):
                    q=Quaternion(Vector((0,0,1)),math.radians(s.gaze_yaw)*weight*s.intensity) @ Quaternion(Vector((1,0,0)),math.radians(s.gaze_pitch)*weight*s.intensity)
                    vals=q if bone.rotation_mode=='QUATERNION' else q.to_euler(bone.rotation_mode)
                    for i,value in enumerate(vals):
                        tracks.setdefault((path,i),{})[frame]=value
            action=curves_action(rig,'FIGDEN Gaze',tracks,'OBJECT')
            s.motion=action.name
            self.report({'INFO'},'Created gaze action; calibrate local eye axes')
        except Exception as exc:
            self.report({'ERROR'},str(exc))
            return {'CANCELLED'}
        return {'FINISHED'}


def normalized(name):
    return re.sub(r'[^a-z0-9]', '', name.lower())

def discover_mapping(keys):
    aliases={c:[c,'viseme_'+c] for c in GROUPS if c!='X'}
    aliases.update({'Smile':['Smile','mouthSmile'],'Frown':['Frown','mouthFrown'],
        'Surprise':['Surprise'],'Anger':['Anger'],'Sadness':['Sadness'],
        'Blink':['Blink','eyesClosed','eyeBlink']})
    result={}
    for channel,names in aliases.items():
        candidates=[k.name for k in keys.key_blocks if k!=keys.reference_key
                    and normalized(k.name) in {normalized(n) for n in names}]
        if len(candidates)==1:
            result[channel]=candidates[0]
    return result

class FIGDEN_OT_detect_face(bpy.types.Operator):
    bl_idname='figden.detect_face'
    bl_label='Detect Facial Mesh and Map Keys'
    bl_options={'REGISTER','UNDO'}
    def execute(self,context):
        s=context.scene.figden_settings
        try:
            rig=find_armature(s.character or context.active_object)
            if not rig:
                raise ValueError('Select character rig first')
            candidates=[]
            for obj in context.scene.objects:
                if obj.type!='MESH' or not obj.data.shape_keys:
                    continue
                if not any(m.type=='ARMATURE' and m.object==rig for m in obj.modifiers):
                    continue
                found=discover_mapping(obj.data.shape_keys)
                if found:
                    candidates.append((obj,found))
            if not candidates:
                if all(n in rig.pose.bones for n in ('jaw','oris03.L','oris03.R','orbicularis03.L','orbicularis03.R')):
                    s.face_backend='BONES'
                    self.report({'INFO'},'Detected MPFB facial bones; prototype calibration required')
                    return {'FINISHED'}
                raise ValueError('No compatible facial targets found')
            candidates.sort(key=lambda pair:len(pair[1]),reverse=True)
            if len(candidates)>1 and len(candidates[0][1])==len(candidates[1][1]):
                raise ValueError('Ambiguous facial mesh; select and map manually')
            mesh,found=candidates[0]
            s.face_mesh=mesh
            s.face_mapping=json.dumps(found)
            missing=[c for c in CHANNELS if c!='X' and c not in found]
            self.report({'INFO'},f'{mesh.name}: {len(found)} mapped; missing: '+', '.join(missing))
        except Exception as exc:
            self.report({'ERROR'},str(exc))
            return {'CANCELLED'}
        return {'FINISHED'}

class FIGDEN_OT_face_layer(bpy.types.Operator):
    bl_idname='figden.layer_face'
    bl_label='Layer Selected Facial Shape-Key Action'
    bl_options={'REGISTER','UNDO'}
    def execute(self,context):
        from . import _legacy_anatomical_guard
        if _legacy_anatomical_guard(context,self):
            return {'CANCELLED'}
        s=context.scene.figden_settings
        try:
            keys=face(context)
            action=bpy.data.actions.get(s.motion)
            if not action or len(action.slots)!=1 or action.slots[0].target_id_type!='KEY':
                raise ValueError('Select a facial shape-key Action')
            from bpy_extras.anim_utils import action_get_channelbag_for_slot
            bag=action_get_channelbag_for_slot(action,action.slots[0])
            if not bag or not len(bag.fcurves):
                raise ValueError('Action has no curves')
            for curve in bag.fcurves:
                keys.path_resolve(curve.data_path)
            ad=keys.animation_data_create()
            if ad.use_tweak_mode or ad.action:
                raise ValueError('Exit tweak mode and stash active shape-key Action before layering')
            track=ad.nla_tracks.new()
            try:
                track.name='FIGDEN '+action.name
                strip=track.strips.new(action.name,context.scene.frame_current,action)
                strip.action_slot=action.slots[0]
                strip.blend_type='COMBINE'
                strip.extrapolation='NOTHING'
                strip.influence=s.layer_weight
            except Exception:
                ad.nla_tracks.remove(track)
                raise
            self.report({'INFO'},'Created facial NLA layer on '+keys.name)
        except Exception as exc:
            self.report({'ERROR'},str(exc))
            return {'CANCELLED'}
        return {'FINISHED'}

LIP_FIELDS=('lip_jaw','lip_upper','lip_lower','lip_width','lip_forward','lip_tongue','lip_offset','lip_smoothing')
NATIVE_MAP={'A':'B','B':'H','C':'C','D':'A','E':'D','F':'E','G':'F','H':'G','X':'X'}

class FIGDEN_OT_preview_viseme(bpy.types.Operator):
    bl_idname='figden.preview_viseme'
    bl_label='Create Viseme Preview Action'
    bl_options={'REGISTER','UNDO'}
    def execute(self,context):
        from . import _legacy_anatomical_guard
        if _legacy_anatomical_guard(context,self):
            return {'CANCELLED'}
        s=context.scene.figden_settings
        try:
            start=context.scene.frame_current
            v=NATIVE_MAP[s.lip_preview]
            events={start:{},start+6:{v:1} if v!='X' else {},start+24:{v:1} if v!='X' else {},start+30:{}}
            action=facial_action(context,'FIGDEN Preview '+s.lip_preview,events,tuple(k for k in GROUPS if k!='X'))
            self.report({'INFO'},'Created '+action.name+'; apply Action to preview')
            return {'FINISHED'}
        except Exception as exc:
            self.report({'ERROR'},str(exc))
            return {'CANCELLED'}

class FIGDEN_OT_save_lip_profile(bpy.types.Operator):
    bl_idname='figden.save_lip_profile'
    bl_label='Save Facial Calibration'
    def execute(self,context):
        s=context.scene.figden_settings
        try:
            if not s.lip_profile:
                raise ValueError('Choose profile JSON path')
            path=bpy.path.abspath(s.lip_profile)
            with open(path,'x',encoding='utf-8') as f:
                json.dump({k:getattr(s,k) for k in LIP_FIELDS},f,indent=2)
            return {'FINISHED'}
        except Exception as exc:
            self.report({'ERROR'},str(exc))
            return {'CANCELLED'}

class FIGDEN_OT_load_lip_profile(bpy.types.Operator):
    bl_idname='figden.load_lip_profile'
    bl_label='Load Facial Calibration'
    bl_options={'REGISTER','UNDO'}
    def execute(self,context):
        s=context.scene.figden_settings
        try:
            with open(bpy.path.abspath(s.lip_profile),encoding='utf-8') as f:
                data=json.load(f)
            if not isinstance(data,dict) or set(data)!=set(LIP_FIELDS):
                raise ValueError('Invalid profile fields')
            for k,v in data.items():
                prop=s.bl_rna.properties[k]
                if type(v) not in (int,float) or not math.isfinite(v) or not prop.hard_min<=v<=prop.hard_max:
                    raise ValueError('Invalid calibration value: '+k)
            for k,v in data.items():
                setattr(s,k,v)
            return {'FINISHED'}
        except Exception as exc:
            self.report({'ERROR'},str(exc))
            return {'CANCELLED'}

class FIGDEN_PT_face(bpy.types.Panel):
    bl_label='Facial Animation'
    bl_idname='FIGDEN_PT_face'
    bl_space_type='VIEW_3D'
    bl_region_type='UI'
    bl_category='FIGDEN'
    def draw(self,context):
        s=context.scene.figden_settings
        col=self.layout.column()
        col.operator('figden.detect_face')
        col.prop(s,'face_backend')
        col.prop(s,'face_mesh')
        col.prop(s,'face_mapping')
        col.prop(s,'phoneme_path')
        for prop in LIP_FIELDS:
            col.prop(s,prop)
        col.prop(s,'lip_preview')
        col.operator('figden.preview_viseme')
        col.prop(s,'lip_profile')
        col.operator('figden.save_lip_profile')
        col.operator('figden.load_lip_profile')
        col.operator('figden.phoneme_lipsync')
        col.prop(s,'expression')
        col.operator('figden.facial_expression')
        col.prop(s,'blink_interval')
        col.operator('figden.eye_blink')
        col.prop(s,'gaze_yaw')
        col.prop(s,'gaze_pitch')
        col.operator('figden.eye_gaze')
        col.prop_search(s,'motion',bpy.data,'actions')
        col.prop(s,'layer_weight')
        col.operator('figden.layer_face')
        col.operator('figden.layer_action',text='Layer Bone Action')

CLASSES=(FIGDEN_OT_preview_viseme,FIGDEN_OT_save_lip_profile,FIGDEN_OT_load_lip_profile,FIGDEN_OT_visemes,FIGDEN_OT_expression,FIGDEN_OT_blink,FIGDEN_OT_gaze,FIGDEN_OT_detect_face,FIGDEN_OT_face_layer,FIGDEN_PT_face)
