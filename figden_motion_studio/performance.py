"""Non-destructive layered performance builder for MPFB bone rigs."""
import bpy
import math
from mathutils import Quaternion, Vector
from .rigging import find_armature
from .procedural import PRESETS
from .facial import curves_action, bone_face_action, timed_cues, GROUPS, viseme_events

PREFIX='FIGDEN Performance / '

def rig_for(context):
    s=context.scene.figden_settings
    rig=find_armature(s.character or context.active_object)
    if not rig or rig.data.pose_position!='POSE':
        raise ValueError('Select an armature in Pose Position')
    return rig

def body_action(rig,s,start,span):
    source=[('head',s.axis,(0,35,0,-35,0))] if s.preset=='HEAD_TURN' else PRESETS[s.preset][1]
    angles={}
    for name,axis,values in source:
        bone=rig.pose.bones.get(name)
        if not bone or bone.rotation_mode=='AXIS_ANGLE':
            raise ValueError('Unsupported body bone: '+name)
        for i,value in enumerate(values):
            angles.setdefault(name,[[0.,0.,0.] for _ in range(5)])[i]['XYZ'.index(axis)]+=math.radians(value)*s.intensity
    tracks={}
    from mathutils import Euler
    for name,samples in angles.items():
        bone=rig.pose.bones[name]
        quat=bone.rotation_mode=='QUATERNION'
        path=bone.path_from_id('rotation_quaternion' if quat else 'rotation_euler')
        for i,angles3 in enumerate(samples):
            q=Euler(angles3,'XYZ').to_quaternion()
            vals=q if quat else q.to_euler(bone.rotation_mode)
            for j,v in enumerate(vals):
                tracks.setdefault((path,j),{})[start+round(span*i/4)]=v
    return curves_action(rig,'FIGDEN Performance Body',tracks,'OBJECT')

class FIGDEN_OT_performance(bpy.types.Operator):
    bl_idname='figden.generate_performance'
    bl_label='Generate Layered Performance'
    bl_options={'REGISTER','UNDO'}
    def execute(self,context):
        scene=context.scene
        s=scene.figden_settings
        actions=[]
        created=[]
        old_motion=s.motion
        try:
            rig=rig_for(context)
            ad=rig.animation_data_create()
            if ad.use_tweak_mode or ad.action or any(not t.mute for t in ad.nla_tracks):
                raise ValueError('Stash active Action and mute existing NLA tracks first')
            if any(t.is_solo for t in ad.nla_tracks):
                raise ValueError('Disable NLA solo first')
            start=scene.frame_current
            fps=scene.render.fps/scene.render.fps_base
            span=max(4,round(s.duration*fps))
            end=start+span
            cues=timed_cues(bpy.path.abspath(s.phoneme_path)) if s.perf_lips else []
            if cues and (cues[-1][1]+s.lip_offset)*fps>span:
                raise ValueError('Increase duration to cover phoneme cues')
            actions.append(('Body',body_action(rig,s,start,span),1.0))
            if cues:
                if cues[0][0]+s.lip_offset<0:
                    raise ValueError('Negative lip offset starts before performance; use standalone lip sync')
                events=viseme_events(cues,start+s.lip_offset*fps,fps,s.lip_smoothing)
                events.setdefault(start,{})
                events.setdefault(end,{})
                actions.append(('Lip Sync',bone_face_action(context,'FIGDEN Performance Lips',events,tuple(k for k in GROUPS if k!='X')),s.perf_lip_weight))
            if s.perf_expression:
                events={start:{},start+span//4:{s.expression:1},start+3*span//4:{s.expression:1},end:{}}
                actions.append(('Expression',bone_face_action(context,'FIGDEN Performance Expression',events,(s.expression,)),s.perf_expression_weight))
            if s.perf_blink:
                events={start:{},end:{}}
                for f in range(start+max(1,round(.5*fps)),end-1,max(3,round(s.blink_interval*fps))):
                    events.update({f:{},f+1:{'Blink':1},f+2:{}})
                actions.append(('Blink',bone_face_action(context,'FIGDEN Performance Blink',events,('Blink',)),s.perf_blink_weight))
            if s.perf_gaze:
                tracks={}
                for n in ('eye.L','eye.R'):
                    bone=rig.pose.bones.get(n)
                    if not bone or bone.rotation_mode=='AXIS_ANGLE':
                        raise ValueError('Unsupported eye bone '+n)
                    inv=bone.bone.matrix_local.to_3x3().inverted()
                    path=bone.path_from_id('rotation_quaternion' if bone.rotation_mode=='QUATERNION' else 'rotation_euler')
                    for f,w in ((start,0),(start+span//4,1),(start+3*span//4,1),(end,0)):
                        q=Quaternion((inv@Vector((0,0,1))).normalized(),math.radians(s.gaze_yaw)*w*s.intensity) @ Quaternion((inv@Vector((1,0,0))).normalized(),math.radians(s.gaze_pitch)*w*s.intensity)
                        vals=q if bone.rotation_mode=='QUATERNION' else q.to_euler(bone.rotation_mode)
                        for i,v in enumerate(vals):
                            tracks.setdefault((path,i),{})[f]=v
                actions.append(('Gaze',curves_action(rig,'FIGDEN Performance Gaze',tracks,'OBJECT'),s.perf_gaze_weight))
            for name,action,weight in actions:
                track=ad.nla_tracks.new()
                created.append(track)
                track.name=PREFIX+name
                strip=track.strips.new(action.name,start,action)
                strip.action_slot=action.slots[0]
                strip.blend_type='COMBINE'
                strip.extrapolation='NOTHING'
                strip.influence=weight
            scene.frame_start=start
            scene.frame_end=end
            scene.frame_set(start)
            s.motion=actions[0][1].name
            self.report({'INFO'},f'Created {len(created)} performance layers')
            return {'FINISHED'}
        except Exception as exc:
            for track in reversed(created):
                ad.nla_tracks.remove(track)
            for _,action,_ in actions:
                bpy.data.actions.remove(action)
            s.motion=old_motion
            self.report({'ERROR'},str(exc))
            return {'CANCELLED'}

class FIGDEN_OT_mute_performance(bpy.types.Operator):
    bl_idname='figden.mute_performance'
    bl_label='Mute Generated Performance Layers'
    bl_options={'REGISTER','UNDO'}
    def execute(self,context):
        try:
            rig=rig_for(context)
            ad=rig.animation_data
            if ad and ad.use_tweak_mode:
                raise ValueError('Exit NLA tweak mode')
            if ad:
                for track in ad.nla_tracks:
                    if track.name.startswith(PREFIX):
                        track.mute=True
            return {'FINISHED'}
        except Exception as exc:
            self.report({'ERROR'},str(exc))
            return {'CANCELLED'}

class FIGDEN_PT_performance(bpy.types.Panel):
    bl_label='Performance Studio (Bone Rig)'
    bl_idname='FIGDEN_PT_performance'
    bl_space_type='VIEW_3D'
    bl_region_type='UI'
    bl_category='FIGDEN'
    def draw(self,context):
        s=context.scene.figden_settings
        col=self.layout.column()
        for prop in ('preset','duration','intensity','perf_lips','phoneme_path','perf_lip_weight','perf_expression','expression','perf_expression_weight','perf_blink','blink_interval','perf_blink_weight','perf_gaze','gaze_yaw','gaze_pitch','perf_gaze_weight'):
            col.prop(s,prop)
        col.operator('figden.generate_performance')
        col.operator('figden.mute_performance')
        col.operator('figden.fast_preview')

CLASSES=(FIGDEN_OT_performance,FIGDEN_OT_mute_performance,FIGDEN_PT_performance)
