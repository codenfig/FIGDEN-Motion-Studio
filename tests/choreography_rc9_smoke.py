"""Blender 4.5 synthetic regression: learned remix, group spacing and rhythm review."""
import sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
import bpy
import math
import json
import tempfile
import numpy as np
from mathutils import Vector
from bpy_extras.anim_utils import action_get_channelbag_for_slot
import figden_motion_studio as f
from figden_motion_studio.facial import curves_action
from figden_motion_studio.procedural import generate_motion
from figden_motion_studio.neural import normalize_quaternions
from figden_motion_studio.mocap import clips_for

def fixture():
    bpy.ops.object.select_all(action='SELECT'); bpy.ops.object.delete(use_global=False)
    data=bpy.data.armatures.new('FIGDEN test bones')
    rig=bpy.data.objects.new('FIGDEN Expressive',data)
    bpy.context.collection.objects.link(rig)
    bpy.context.view_layer.objects.active=rig; rig.select_set(True)
    bpy.ops.object.mode_set(mode='EDIT')
    def add(n,h,t,parent=None):
        b=data.edit_bones.new(n); b.head=h; b.tail=t
        if parent: b.parent=data.edit_bones[parent]
        return n
    root=add('pelvis',(0,0,1),(0,0,1.1))
    spine=add('spine',(0,0,1.1),(0,0,1.4),root)
    chest=add('chest',(0,0,1.4),(0,0,1.65),spine)
    add('head',(0,0,1.7),(0,0,1.9),chest)
    for side,sign in [('L',1),('R',-1)]:
        def n(stem): return stem+'.'+side
        sh=add(n('shoulder'),(0,0,1.6),(.18*sign,0,1.6),chest)
        upper=add(n('upper_arm'),(.18*sign,0,1.6),(.45*sign,0,1.55),sh)
        lower=add(n('forearm'),(.45*sign,0,1.55),(.68*sign,0,1.5),upper)
        add(n('hand'),(.68*sign,0,1.5),(.79*sign,0,1.5),lower)
        thigh=add(n('thigh'),(.12*sign,0,1),(.12*sign,-.04,.57),root)
        shin=add(n('shin'),(.12*sign,-.04,.57),(.12*sign,0,.12),thigh)
        add(n('foot'),(.12*sign,0,.12),(.12*sign,-.18,.05),shin)
    bpy.ops.object.mode_set(mode='OBJECT')
    return rig


from figden_motion_studio import library,remix,group_avoidance,rhythm_review
import struct
import wave

f.register()
try:
    rig=fixture(); scene=bpy.context.scene; s=scene.figden_settings
    s.character=rig; scene.render.fps=24; scene.render.fps_base=1
    s.bpm=120; s.library_bpm=120
    root=rig.pose.bones['pelvis']; root.rotation_mode='QUATERNION'
    head=rig.pose.bones['head']; head.rotation_mode='QUATERNION'
    old_dir=library.directory
    with tempfile.TemporaryDirectory() as tmp:
        library.directory=lambda:Path(tmp)
        try:
            from mathutils import Quaternion
            for category,amount,angle in [('Hip Hop',.1,.3),('Afrobeats',.2,.6)]:
                dx=root.bone.matrix_local.to_3x3().inverted()@Vector((amount,0,0))
                quat=Quaternion((0,1,0),angle)
                tracks={(root.path_from_id('location'),i):{1:0.,49:dx[i]} for i in range(3)}
                tracks.update({(head.path_from_id('rotation_quaternion'),i):{1:float(Quaternion()[i]),25:float(quat[i]),49:float(Quaternion()[i])} for i in range(4)})
                a=curves_action(rig,category+' Demo',tracks,'OBJECT')
                s.motion=a.name; s.library_category=category
                assert 'FINISHED' in bpy.ops.figden.library_save()
            before={p.name:p.read_bytes() for p in Path(tmp).iterdir()}
            s.remix_prompt='gentle hip hop 4 beats; energetic afrobeats 4 beats'
            assert 'FINISHED' in bpy.ops.figden.remix_dance()
            action=rig.animation_data.action
            plan=json.loads(action['figden_remix_plan']); assert len(plan)==2
            assert scene.frame_start==1 and scene.frame_end==97
            def root_x(frame):
                scene.frame_set(frame)
                return (rig.matrix_world@rig.pose.bones['pelvis'].head).x
            assert abs(root_x(49)-.1)<1e-4 and abs(root_x(97)-.3)<1e-4
            assert before=={p.name:p.read_bytes() for p in Path(tmp).iterdir()}
            bag=action_get_channelbag_for_slot(action,action.slots[0])
            qcurves=[c for c in bag.fcurves if c.data_path==head.path_from_id('rotation_quaternion')]
            assert len(qcurves)==4 and all(abs(math.sqrt(sum(c.evaluate(f)**2 for c in qcurves))-1)<1e-4 for f in range(1,98))
            # Duplicate overlapping animated rigs and bake only travel curves.
            second=rig.copy(); second.data=rig.data.copy(); bpy.context.collection.objects.link(second)
            second.select_set(True); rig.select_set(True)
            s.formation_proximity=.4; s.avoidance_max=.6
            source2=second.animation_data.action
            before_groups=[(c.data_path,c.array_index,tuple(tuple(k.co) for k in c.keyframe_points)) for c in bag.fcurves if c.data_path.endswith('rotation_quaternion')]
            result=group_avoidance.group_avoidance(bpy.context,[rig,second])
            print('RC9 group proximity before/after:',result)
            assert result['before']>0 and result['after']<result['before']
            assert result['minimum_after']>result['minimum_before']+.3
            assert rig.animation_data.action!=action and second.animation_data.action!=source2
            assert action.use_fake_user and source2.use_fake_user
            fixed=rig.animation_data.action
            b2=action_get_channelbag_for_slot(fixed,fixed.slots[0])
            assert before_groups==[(c.data_path,c.array_index,tuple(tuple(k.co) for k in c.keyframe_points)) for c in b2.fcurves if c.data_path.endswith('rotation_quaternion')]
            bpy.data.objects.remove(second,do_unlink=True)
            # Create a soundtrack with quiet/loud contrast and fixed 120 BPM pulses.
            wav=Path(tmp)/'rhythm.wav'; rate=8000
            with wave.open(str(wav),'wb') as w:
                w.setparams((1,2,rate,0,'NONE','not compressed'))
                w.writeframes(b''.join(struct.pack('<h',int((2500 if i<rate*6 else 13000)*math.sin(2*math.pi*220*i/rate)) if i%(rate//2)<rate//8 else 0) for i in range(rate*12)))
            s.audio_path=str(wav); s.dance_music=True; s.beat_analyze_audio=True
            s.autodance_source='PROCEDURAL'; s.autodance_auto_style=False
            assert 'FINISHED' in bpy.ops.figden.autodance()
            s.rhythm_auto_bpm=False; s.bpm=120
            r=rhythm_review.review(bpy.context,rig)
            print('RC9 rhythm diagnostics:',r)
            assert r['coverage']>.99 and r['samples']>100 and r['energy'] is not None
            assert 'FINISHED' in bpy.ops.figden.rhythm_review()
            assert bpy.data.texts.get('FIGDEN Rhythm Review / '+scene.name)
            print('FIGDEN RC9 REMIX ROOT CONTINUITY, GROUP CORRECTION AND RHYTHM REVIEW PASS')
        finally:
            library.directory=old_dir
finally:
    f.unregister()
