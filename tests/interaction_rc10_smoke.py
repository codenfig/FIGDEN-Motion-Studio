"""Blender 4.5 synthetic regression: full-length neural AutoDance, mesh collision and partner wrist contact."""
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


from figden_motion_studio import neural,library,neural_performance,mesh_contact,interaction
from figden_motion_studio.dance import dance_many
from mathutils import Quaternion
import wave
import struct

f.register()
try:
    rig=fixture(); scene=bpy.context.scene; s=scene.figden_settings
    s.character=rig; scene.render.fps=24; scene.render.fps_base=1
    s.dance_music=False; s.duration=2.; s.bpm=120
    s.dance_style='AFROBEATS'; a=dance_many(bpy.context,[rig])[0]
    s.dance_style='HIP_HOP'; b=dance_many(bpy.context,[rig])[0]
    s.editor_clips.clear()
    for action in (a,b): s.editor_clips.add().action=action
    old_dir=library.directory
    with tempfile.TemporaryDirectory() as tmp:
        library.directory=lambda:Path(tmp)
        try:
            s.neural_model_name='Full body test'; assert 'FINISHED' in bpy.ops.figden.train_style_model()
            model_file=Path(tmp)/s.neural_model_id; model_data=model_file.read_bytes()
            s.editor_clips.clear(); s.duration=12; s.neural_cycle_beats='4'
            s.neural_performance_prompt='blend .2 gentle 8 beats; blend .8 energetic 8 beats'
            s.dance_seed=42; s.dance_variety=.55
            assert 'FINISHED' in bpy.ops.figden.neural_performance(full_body=True)
            performance=rig.animation_data.action
            assert performance.get('figden_neural_performance') and scene.frame_end==288
            paths=action_get_channelbag_for_slot(performance,performance.slots[0]).fcurves
            head=rig.pose.bones['head']; qcurves=sorted((c for c in paths if c.data_path==head.path_from_id('rotation_quaternion')),key=lambda c:c.array_index)
            assert len(qcurves)==4
            assert all(abs(math.sqrt(sum(c.evaluate(frame)**2 for c in qcurves))-1)<1e-4 for frame in range(1,289))
            old_values=[[c.evaluate(frame) for frame in (1,60,120,180,288)] for c in qcurves]
            assert 'FINISHED' in bpy.ops.figden.neural_performance(full_body=True)
            second=rig.animation_data.action
            q2=sorted((c for c in action_get_channelbag_for_slot(second,second.slots[0]).fcurves if c.data_path==head.path_from_id('rotation_quaternion')),key=lambda c:c.array_index)
            assert np.allclose(old_values,[[c.evaluate(frame) for frame in (1,60,120,180,288)] for c in q2])
            # Full-song AutoDance from saved weights: no training clips or new source files.
            wav=Path(tmp)/'pulse.wav'; rate=8000
            with wave.open(str(wav),'wb') as w:
                w.setparams((1,2,rate,0,'NONE','not compressed'))
                w.writeframes(b''.join(struct.pack('<h',int((3000 if i<rate*6 else 13000)*math.sin(2*math.pi*220*i/rate)) if i%(rate//2)<rate//8 else 0) for i in range(rate*12)))
            s.audio_path=str(wav); s.autodance_source='NEURAL'; s.autodance_foot_lock=False
            assert 'FINISHED' in bpy.ops.figden.autodance()
            song=rig.animation_data.action
            assert song.get('figden_neural_performance') and song.get('figden_music_dynamics')
            assert scene.frame_end>=288-1
            strips=[x for x in scene.sequence_editor.strips if x.type=='SOUND' and not x.mute]
            assert len(strips)==1 and model_file.read_bytes()==model_data
            assert 'FINISHED' in bpy.ops.figden.autodance()
            assert len([x for x in scene.sequence_editor.strips if x.type=='SOUND' and not x.mute])==1
            print('RC10 full song neural frames:',scene.frame_end)
        finally:
            library.directory=old_dir
    rig.animation_data_clear()
    for bone in rig.pose.bones: bone.matrix_basis.identity()
    rig.location=(0,0,0)
    partner=rig.copy(); partner.data=rig.data.copy(); partner.name='Partner'; bpy.context.collection.objects.link(partner)
    partner.animation_data_clear(); partner.location=(0,0,0)
    bpy.context.view_layer.update()
    # Evaluated mesh review: parented, transformed triangle meshes, including containment.
    def cube(name,owner,size,loc):
        bpy.ops.mesh.primitive_cube_add(size=size)
        obj=bpy.context.object; obj.name=name; obj.parent=owner; obj.location=loc
        return obj
    mesh1=cube('Dancer body',rig,1.,(0,0,0))
    mesh2=cube('Partner body',partner,.6,(.35,0,0))
    scene.frame_start=1; scene.frame_end=7; s.mesh_collision_step=3
    r=mesh_contact.review_meshes(bpy.context,[rig,partner]); assert r['counts'].get('SURFACE',0)>0
    mesh2.location=(0,0,0); bpy.context.view_layer.update()
    nested=mesh_contact.review_meshes(bpy.context,[rig,partner])
    assert nested['counts'].get('CONTAINMENT',0)>0
    partner.location.x=2; bpy.context.view_layer.update()
    clear=mesh_contact.review_meshes(bpy.context,[rig,partner]); assert not clear['flagged']
    # Exercise registered operator and actual report.
    bpy.ops.object.select_all(action='DESELECT'); rig.select_set(True); partner.select_set(True)
    bpy.context.view_layer.objects.active=rig
    assert 'FINISHED' in bpy.ops.figden.mesh_collision_review()
    print('RC10 mesh surface / containment / separated:',r['flagged'],nested['flagged'],clear['flagged'])
    bpy.data.objects.remove(mesh1,do_unlink=True); bpy.data.objects.remove(mesh2,do_unlink=True)
    partner.location=(1.2,0,0); bpy.context.view_layer.update()
    # A calibrated, reachable left/right wrist pair; original body tracks remain unchanged.
    for person,side in ((rig,'L'),(partner,'R')):
        rootbone=person.pose.bones['pelvis']
        act=curves_action(person,'Base Pose '+person.name,{(rootbone.path_from_id('location'),j):{1:0.,49:0.} for j in range(3)},'OBJECT')
        ad=person.animation_data_create(); ad.action=act; ad.action_slot=act.slots[0]
        tip=person.pose.bones['forearm.'+side]
        target=bpy.data.objects.new('Arm Calibration Target '+person.name,None)
        pole=bpy.data.objects.new('Arm Calibration Pole '+person.name,None)
        for obj in (target,pole): bpy.context.collection.objects.link(obj)
        target.location=person.matrix_world@tip.bone.tail_local
        pole.location=person.matrix_world@(tip.bone.head_local+Vector((0,-1,0)))
        con=tip.constraints.new('IK'); con.name='FIGDEN IK'; con.target=target
        con.pole_target=pole; con.chain_count=2; con.influence=0.; con.use_stretch=False
    scene.frame_start=1; scene.frame_end=49; scene.frame_set(25)
    s.character=rig; s.interaction_hand_a='L'; s.interaction_hand_b='R'
    s.interaction_approach=.3; s.interaction_hold=.1
    original1=rig.animation_data.action; original2=partner.animation_data.action
    result=interaction.reach(bpy.context,[rig,partner])
    print('RC10 wrist contact before/after:',result)
    assert result['before']>.1 and result['after']<result['before'] and result['error']<=result['tolerance']
    assert rig.animation_data.action!=original1 and partner.animation_data.action!=original2
    assert original1.use_fake_user and original2.use_fake_user
    assert not any(c.name==interaction.TAG for r in (rig,partner) for bone in r.pose.bones for c in bone.constraints)
    assert not any(o.name.startswith(interaction.TAG) for o in bpy.data.objects)
    current1=rig.animation_data.action; current2=partner.animation_data.action
    unreachable=bpy.data.objects.new('Unreachable',None); bpy.context.collection.objects.link(unreachable); unreachable.location=(10,10,10)
    s.interaction_target=unreachable; bpy.context.view_layer.update()
    try: interaction.reach(bpy.context,[rig,partner])
    except ValueError: pass
    else: raise AssertionError('Unreachable target accepted')
    assert rig.animation_data.action==current1 and partner.animation_data.action==current2
    print('FIGDEN RC10 NEURAL SONG, EVALUATED MESH REVIEW, WRIST CONTACT AND ROLLBACK PASS')
finally:
    f.unregister()
