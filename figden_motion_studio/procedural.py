"""Blender 4.5 procedural motion presets."""
import bpy
import math
from bpy_extras.anim_utils import action_get_channelbag_for_slot

from .universal_rig import resolve, preset_tracks, rotation_offset, family as rig_family, require_fk

def head_turn(scene, rig, duration=4.0, intensity=0.7, loop=True, axis='Y'):
    return generate_motion(scene,rig,'HEAD_TURN',duration,intensity,loop,axis)

# Each track: native MPFB bone, local axis, five angular offsets in degrees.
PRESETS = {
    'HEAD_NOD': ('Head Nod', [('head','X',(0,22,0,-12,0))]),
    'BREATH': ('Breathing', [('spine03','X',(0,3,0,3,0)),('clavicle.L','Z',(0,2,0,2,0)),('clavicle.R','Z',(0,-2,0,-2,0))]),
    'WAVE': ('Right Hand Wave', [('upperarm01.R','Z',(0,35,35,35,0)),('lowerarm01.R','X',(0,55,40,55,0)),('wrist.R','Z',(0,25,-25,25,0))]),
    'GROOVE': ('Hip-hop Groove', [('spine03','Z',(0,12,0,-12,0)),('head','X',(0,12,0,12,0)),('upperarm01.L','X',(0,20,0,-20,0)),('upperarm01.R','X',(0,-20,0,20,0))]),
    'RAP': ('Rap Gestures', [('head','X',(0,12,0,12,0)),('lowerarm01.R','X',(0,45,15,55,0)),('lowerarm01.L','X',(0,15,45,15,0)),('wrist.R','Z',(0,15,-15,15,0))]),
    'SWAY': ('Body Sway', [('spine05','Z',(0,8,0,-8,0)),('spine03','Z',(0,10,0,-10,0)),('head','Z',(0,-8,0,8,0))]),
    'JAW': ('Jaw Exercise', [('jaw','X',(0,15,0,15,0))]),
}

# In-place prototypes; local axes require visual calibration on MPFB.
PRESETS.update({
    'WALK': ('Walk In Place', [('upperleg01.L','X',(0,25,0,-25,0)),('upperleg01.R','X',(0,-25,0,25,0)),('lowerleg01.L','X',(0,0,35,10,0)),('lowerleg01.R','X',(35,10,0,0,35)),('upperarm01.L','X',(0,-18,0,18,0)),('upperarm01.R','X',(0,18,0,-18,0))]),
    'RUN': ('Run In Place', [('upperleg01.L','X',(0,45,0,-35,0)),('upperleg01.R','X',(0,-35,0,45,0)),('lowerleg01.L','X',(0,15,65,20,0)),('lowerleg01.R','X',(65,20,0,15,65)),('upperarm01.L','X',(0,-35,0,35,0)),('upperarm01.R','X',(0,35,0,-35,0))]),
    'SQUAT': ('Squat Gesture', [('upperleg01.L','X',(0,25,55,25,0)),('upperleg01.R','X',(0,25,55,25,0)),('lowerleg01.L','X',(0,-40,-90,-40,0)),('lowerleg01.R','X',(0,-40,-90,-40,0)),('spine03','X',(0,10,20,10,0))]),
    'JUMP': ('Jump Preparation', [('upperleg01.L','X',(0,35,-10,20,0)),('upperleg01.R','X',(0,35,-10,20,0)),('lowerleg01.L','X',(0,-65,0,-35,0)),('lowerleg01.R','X',(0,-65,0,-35,0)),('upperarm01.L','X',(0,-25,65,15,0)),('upperarm01.R','X',(0,-25,65,15,0))]),
    'TWO_STEP': ('Two-step Groove', [('upperleg01.L','Z',(0,15,0,-8,0)),('upperleg01.R','Z',(0,8,0,-15,0)),('lowerleg01.L','X',(0,20,0,10,0)),('lowerleg01.R','X',(0,10,0,20,0)),('spine03','Z',(0,12,0,-12,0))]),
    'BOX': ('Alternating Boxing Gestures', [('upperarm01.L','X',(0,55,15,25,0)),('upperarm01.R','X',(0,25,15,55,0)),('lowerarm01.L','X',(0,15,65,65,0)),('lowerarm01.R','X',(0,65,65,15,0)),('spine03','Y',(0,12,0,-12,0))]),
    'CLAP': ('Clap Gesture', [('upperarm01.L','Z',(0,30,55,30,0)),('upperarm01.R','Z',(0,-30,-55,-30,0)),('lowerarm01.L','X',(0,45,65,45,0)),('lowerarm01.R','X',(0,45,65,45,0))]),
    'CELEBRATE': ('Celebration Gesture', [('upperarm01.L','Z',(0,65,35,65,0)),('upperarm01.R','Z',(0,-65,-35,-65,0)),('head','X',(0,-12,8,-12,0)),('spine03','Z',(0,10,0,-10,0)),('lowerleg01.L','X',(0,15,0,15,0)),('lowerleg01.R','X',(0,15,0,15,0))]),
})


# Bilateral hand and performance prototypes.
for side in ('L','R'):
    sign = 1 if side == 'L' else -1
    PRESETS['WAVE_'+side] = ('Hand Wave '+side, [
        ('upperarm01.'+side,'Z',(0,35*sign,35*sign,35*sign,0)),
        ('lowerarm01.'+side,'X',(0,55,40,55,0)),
        ('wrist.'+side,'Z',(0,25,-25,25,0))])
    PRESETS['FIST_'+side] = ('Fist Curl '+side, [
        (f'finger{finger}-{joint}.{side}','X',(0,angle,angle,angle,0))
        for finger in range(2,6) for joint,angle in [(1,45),(2,65),(3,35)]])
    PRESETS['POINT_'+side] = ('Point Gesture '+side, [
        ('upperarm01.'+side,'X',(0,35,35,35,0)),
        ('lowerarm01.'+side,'X',(0,25,15,25,0))] + [
        (f'finger{finger}-{joint}.{side}','X',(0,45,45,45,0))
        for finger in (3,4,5) for joint in (1,2,3)])
    PRESETS['WRIST_'+side] = ('Wrist Roll '+side, [
        ('wrist.'+side,'Y',(0,25,0,-25,0))])
PRESETS.update({
    'SHOULDER': ('Shoulder Groove', [('clavicle.L','Z',(0,12,0,-8,0)),('clavicle.R','Z',(0,8,0,-12,0)),('head','X',(0,8,0,8,0))]),
    'MIC': ('Microphone Performance Gesture', [('upperarm01.R','X',(0,35,35,35,0)),('lowerarm01.R','X',(0,65,65,65,0)),('lowerarm01.L','X',(0,20,45,20,0)),('head','X',(0,10,0,10,0))]),
    'LOOK_UP': ('Look Up Gesture', [('head','X',(0,-20,-20,-10,0)),('neck01','X',(0,-8,-8,-4,0))]),
    'BOW': ('Bow Gesture', [('spine03','X',(0,15,30,15,0)),('head','X',(0,10,20,10,0))]),
})


# Parameterized performance variations; not motion-capture recordings.
for source in ('HEAD_NOD','BREATH','GROOVE','RAP','SWAY','JAW','WALK','RUN',
               'SQUAT','JUMP','TWO_STEP','BOX','CLAP','CELEBRATE','SHOULDER','MIC','LOOK_UP','BOW'):
    label, tracks = PRESETS[source]
    for suffix, scale, profile in (
        ('SOFT', .45, (0,1,1,1,0)),
        ('MEDIUM', .75, (0,1,1,1,0)),
        ('ACCENT', 1.0, (0,.45,1,.45,0)),
        ('EARLY', .9, (0,1,.4,.2,0)),
        ('LATE', .9, (0,.2,.4,1,0)),
        ('DOUBLE', .85, (0,1,0,1,0)),
    ):
        PRESETS[source+'_'+suffix] = (label+' / '+suffix.title(), [
            (bone, axis, tuple(round(a*scale*w,3) for a,w in zip(angles,profile)))
            for bone,axis,angles in tracks])
for side in ('L','R'):
    for finger in range(1,6):
        for suffix,angle in (('SOFT',25),('CURL',50),('PULSE',35)):
            PRESETS[f'FINGER_{finger}_{side}_{suffix}'] = (
                f'Finger {finger} {side} {suffix.title()}',
                [(f'finger{finger}-{joint}.{side}','X',(0,angle,0 if suffix=='PULSE' else angle,angle,0))
                 for joint in (1,2,3)])


# 14 bilateral gesture families, three intensity variants each (84 presets).
for side in ('L','R'):
    sign = 1 if side == 'L' else -1
    families = {
        'REACH': [('upperarm01','X',(0,30,70,40,0)),('lowerarm01','X',(0,20,10,20,0))],
        'SALUTE': [('upperarm01','Z',(0,45*sign,65*sign,45*sign,0)),('lowerarm01','X',(0,65,95,65,0))],
        'PUSH': [('upperarm01','X',(0,25,65,25,0)),('lowerarm01','X',(0,65,5,65,0))],
        'PULL': [('upperarm01','X',(0,65,25,10,0)),('lowerarm01','X',(0,10,70,45,0))],
        'THROW': [('upperarm01','X',(0,-35,85,35,0)),('lowerarm01','X',(0,85,10,25,0))],
        'BECKON': [('upperarm01','X',(0,30,30,30,0)),('lowerarm01','X',(0,45,80,45,0)),('wrist','X',(0,10,35,10,0))],
        'SHRUG': [('clavicle','Z',(0,8*sign,18*sign,8*sign,0)),('upperarm01','Z',(0,10*sign,25*sign,10*sign,0))],
        'ARM_SWING': [('upperarm01','X',(0,45,0,-45,0)),('lowerarm01','X',(0,15,25,15,0))],
        'ELBOW_PUMP': [('upperarm01','X',(0,15,-25,15,0)),('lowerarm01','X',(0,65,85,65,0))],
        'SIDE_STEP': [('upperleg01','Z',(0,20*sign,30*sign,10*sign,0)),('lowerleg01','X',(0,20,10,25,0))],
        'KNEE_LIFT': [('upperleg01','X',(0,30,65,30,0)),('lowerleg01','X',(0,-35,-75,-35,0))],
        'HEEL_LIFT': [('foot','X',(0,15,30,15,0)),('lowerleg01','X',(0,-10,-20,-10,0))],
        'KICK': [('upperleg01','X',(0,25,65,20,0)),('lowerleg01','X',(0,-65,-5,-35,0))],
        'SIDE_LEAN': [('upperleg01','Z',(0,8*sign,15*sign,8*sign,0)),('clavicle','Z',(0,-8*sign,-15*sign,-8*sign,0))],
    }
    for family, tracks in families.items():
        for suffix, scale in (('SOFT',.45),('NORMAL',.75),('STRONG',1.0)):
            PRESETS[f'{family}_{side}_{suffix}'] = (
                f'{family.replace("_"," ").title()} {side} / {suffix.title()}',
                [(bone+'.'+side,axis,tuple(a*scale for a in angles))
                 for bone,axis,angles in tracks])

MOTION_ITEMS = [('HEAD_TURN','Head Turn','')] + [(k,v[0],'Experimental local-axis motion') for k,v in PRESETS.items()]

def generate_motion(scene, rig, preset, duration=4, intensity=.7, loop=True, axis='Y'):
    if rig.type != 'ARMATURE' or rig.data.pose_position != 'POSE':
        raise ValueError('Select an armature in Pose Position')
    if duration <= 0 or not 0 <= intensity <= 1 or axis not in ('X','Y','Z'):
        raise ValueError('Invalid motion settings')
    label, tracks = ('Head Turn',[('head',axis,(0,35,0,-35,0))]) if preset=='HEAD_TURN' else PRESETS[preset]
    mapping=resolve(rig)
    prepared,missing=preset_tracks(rig,tracks,mapping)
    native=rig_family(rig,mapping)=='MPFB'
    bones={name:rig.pose.bones[name] for _,name,_,_ in prepared}
    require_fk(rig,bones.values())
    if any(b.rotation_mode=='AXIS_ANGLE' for b in bones.values()):
        raise ValueError('Use Euler or quaternion rotation modes')
    ad=rig.animation_data_create()
    if ad.use_tweak_mode or any(not t.mute for t in ad.nla_tracks):
        raise ValueError('Exit NLA tweak mode and mute active tracks first')
    old,slot=ad.action,ad.action_slot
    if old: old.use_fake_user=True
    action=bpy.data.actions.new('FIGDEN '+label)
    action.use_fake_user=True
    span=max(4,round(duration*scene.render.fps/scene.render.fps_base))
    timeline=(scene.frame_start,scene.frame_end,scene.frame_current,scene.frame_subframe)
    try:
        newslot=action.slots.new(id_type='OBJECT',name=rig.name)
        bag=action.layers.new('Motion').strips.new(type='KEYFRAME').channelbag(newslot,ensure=True)
        for role,name,local_axis,angles in prepared:
            bone=bones[name]
            quat=bone.rotation_mode=='QUATERNION'
            path=bone.path_from_id('rotation_quaternion' if quat else 'rotation_euler')
            base=bone.matrix_basis.to_quaternion()
            previous=None
            samples=[]
            for i,angle in enumerate(angles):
                q=base @ rotation_offset(bone,role,local_axis,math.radians(angle)*intensity,native)
                if quat and previous is not None and q.dot(previous)<0: q.negate()
                values=q if quat else (q.to_euler(bone.rotation_mode,previous) if previous is not None else q.to_euler(bone.rotation_mode))
                previous=values.copy()
                samples.append((1+round(span*i/4),values))
            for j in range(len(samples[0][1])):
                curve=bag.fcurves.new(path,index=j)
                for frame,values in samples:
                    key=curve.keyframe_points.insert(frame,values[j])
                    key.interpolation='BEZIER'
                    key.handle_left_type=key.handle_right_type='AUTO_CLAMPED'
                if loop: curve.modifiers.new('CYCLES')
                curve.update()
        if missing: action['figden_optional_roles_missing']=', '.join(missing)
        ad.action=action
        ad.action_slot=newslot
        scene.frame_start=1
        scene.frame_end=span if loop else span+1
        scene.frame_set(1)
        return action
    except Exception:
        ad.action=old
        if old and slot: ad.action_slot=slot
        bpy.data.actions.remove(action)
        scene.frame_start,scene.frame_end=timeline[:2]
        scene.frame_set(timeline[2],subframe=timeline[3])
        raise
