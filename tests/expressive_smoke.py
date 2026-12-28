"""Blender 4.5 synthetic regression: composition, overlays, contact and neural rotations."""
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

f.register()
try:
    rig=fixture(); scene=bpy.context.scene; s=scene.figden_settings
    s.character=rig
    s.motion_prompt='Walk 2 seconds; wave left 2 seconds; celebrate 2 seconds'
    assert 'FINISHED' in bpy.ops.figden.motion_prompt()
    original=rig.animation_data.action
    assert len(json.loads(original['figden_prompt_cues']))==3
    assert scene.frame_end>=6*scene.render.fps
    with tempfile.TemporaryDirectory() as tmp:
        lyrics=Path(tmp)/'timed.lrc'
        lyrics.write_text('[00:00.00]nakupenda\n[00:02.00]furaha\n[00:04.00]machozi\n',encoding='utf-8')
        s.lyric_file=str(lyrics); s.emotion_use_lyrics=True
        assert 'FINISHED' in bpy.ops.figden.lyric_analysis()
        assert 'FINISHED' in bpy.ops.figden.emotion_gestures()
        edited=rig.animation_data.action
        assert edited!=original and original.use_fake_user
        assert 'nakupenda' not in edited['figden_emotion_cues']
        assert len(json.loads(edited['figden_emotion_cues']))==3
        clips_for(rig,[original.name,edited.name])
        bag0=action_get_channelbag_for_slot(original,original.slots[0])
        bag1=action_get_channelbag_for_slot(edited,edited.slots[0])
        oldlegs={(c.data_path,c.array_index):tuple(tuple(k.co) for k in c.keyframe_points) for c in bag0.fcurves if 'thigh.' in c.data_path or 'shin.' in c.data_path}
        newlegs={(c.data_path,c.array_index):tuple(tuple(k.co) for k in c.keyframe_points) for c in bag1.fcurves if 'thigh.' in c.data_path or 'shin.' in c.data_path}
        assert oldlegs and newlegs==oldlegs
        # Facial action is generated on shape keys, never replacing the body Action.
        bpy.ops.mesh.primitive_cube_add(size=.15)
        mesh=bpy.context.object; mesh.shape_key_add(name='Basis')
        mesh.shape_key_add(name='Smile'); mesh.shape_key_add(name='Sadness')
        s.face_mesh=mesh; s.face_backend='SHAPES'
        assert 'FINISHED' in bpy.ops.figden.emotion_face()
        face=bpy.data.actions[s.motion]
        assert face.slots[0].target_id_type=='KEY' and rig.animation_data.action==edited
        assert len(action_get_channelbag_for_slot(face,face.slots[0]).fcurves)==2
    # A synthetic 0.11-unit whole-body slide with feet at the rest ground.
    bpy.context.view_layer.objects.active=rig
    rig.animation_data.action=None
    for b in rig.pose.bones: b.matrix_basis.identity()
    root=rig.pose.bones['pelvis']
    displacement=root.bone.matrix_local.to_3x3().inverted()@Vector((.11,0,0))
    slide=curves_action(rig,'Synthetic Slide',{(root.path_from_id('location'),i):{1:0.,49:displacement[i]} for i in range(3)},'OBJECT')
    rig.animation_data.action=slide; rig.animation_data.action_slot=slide.slots[0]
    scene.frame_start=1; scene.frame_end=49
    def drift():
        scene.frame_set(1); a=(rig.matrix_world@rig.pose.bones['foot.L'].tail).copy()
        scene.frame_set(49); b=(rig.matrix_world@rig.pose.bones['foot.L'].tail).copy()
        return abs(b.x-a.x)
    before=drift()
    assert before>.09
    assert 'FINISHED' in bpy.ops.figden.stabilize_contacts()
    corrected=rig.animation_data.action
    after=drift()
    print('Synthetic root drift before/after:',before,after)
    assert corrected!=slide and slide.use_fake_user and after<before*.4
    assert corrected['figden_foot_contact_runs']>=2
    # Neural blend now accepts native quaternion rotations.
    rig.animation_data.action=None
    head=rig.pose.bones['head']; head.rotation_mode='QUATERNION'; head.matrix_basis.identity()
    a=generate_motion(scene,rig,'HEAD_NOD',1,.3)
    b=generate_motion(scene,rig,'HEAD_NOD',1,.8)
    s.editor_clips.clear()
    for action in (a,b): s.editor_clips.add().action=action
    s.neural_blend=.65; s.duration=1
    assert 'FINISHED' in bpy.ops.figden.neural_synthesis()
    neural=bpy.data.actions[s.motion]
    clip=clips_for(rig,[neural.name])[0]
    curves=sorted(action_get_channelbag_for_slot(neural,neural.slots[0]).fcurves,key=lambda c:c.array_index)
    assert len(curves)==4 and all(c.data_path.endswith('rotation_quaternion') for c in curves)
    assert all(abs(math.sqrt(sum(c.evaluate(frame)**2 for c in curves))-1)<1e-4 for frame in range(1,25))
    assert np.allclose(normalize_quaternions([[1,0,0,0],[-1,0,0,0]])[1],[1,0,0,0])
    print('FIGDEN EXPRESSIVE PROMPT, TIMED LYRICS, FACE, FOOT ASSIST AND QUATERNION NEURAL PASS')
finally:
    f.unregister()
