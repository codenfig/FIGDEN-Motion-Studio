"""Blender 4.5 synthetic regression: persistent models, live packets, formations and calibrated contact."""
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


from figden_motion_studio import neural, formation, library, library_backup, locomotion
from figden_motion_studio.webcam_live import PosePackets
from figden_motion_studio.pose_solver import PoseSolver

f.register()
try:
    rig=fixture(); scene=bpy.context.scene; s=scene.figden_settings
    s.character=rig
    head=rig.pose.bones['head']; head.rotation_mode='QUATERNION'
    a=generate_motion(scene,rig,'HEAD_NOD',1,.3)
    b=generate_motion(scene,rig,'HEAD_NOD',1,.8)
    s.editor_clips.clear()
    for action in (a,b): s.editor_clips.add().action=action
    s.neural_model_name='Test style'; s.neural_blend=.65; s.duration=1
    old_dir=library.directory
    with tempfile.TemporaryDirectory() as tmp:
        root=Path(tmp)/'assets'; root.mkdir()
        restored=Path(tmp)/'restored'; restored.mkdir()
        library.directory=lambda:root
        try:
            assert 'FINISHED' in bpy.ops.figden.train_style_model()
            name=s.neural_model_id
            model=neural.load_model(root,name)
            assert name.endswith('.model.json') and not library.entries()
            assert 'samples' not in model and 'video' not in model
            archive=Path(tmp)/'test.zip'; library_backup.backup(root,archive)
            assert library_backup.restore(restored,archive)==1
            assert (restored/name).read_bytes()==(root/name).read_bytes()
            rig.animation_data.action=None
            s.editor_clips.clear()
            for action in (a,b): bpy.data.actions.remove(action)
            assert 'FINISHED' in bpy.ops.figden.generate_style_model(model_id=name)
            first=bpy.data.actions[s.motion]
            def keys(action):
                bag=action_get_channelbag_for_slot(action,action.slots[0])
                return [(c.data_path,c.array_index,[tuple(k.co) for k in c.keyframe_points]) for c in bag.fcurves]
            assert 'FINISHED' in bpy.ops.figden.generate_style_model(model_id=name)
            assert keys(first)==keys(bpy.data.actions[s.motion])
            model['weights'][0]=[[1]]
            try: neural.validate_model(model)
            except ValueError: pass
            else: raise AssertionError('Invalid model accepted')
        finally: library.directory=old_dir
    # Packet framing handles chunks, latest valid pose, errors; shared solver consumes landmarks.
    pts=[[0,0,0,1] for _ in range(33)]
    for i,p in {7:(.06,-.72,0),8:(-.06,-.72,0),11:(.18,-.55,0),12:(-.18,-.55,0),
        13:(.36,-.45,0),14:(-.36,-.45,0),15:(.52,-.4,0),16:(-.52,-.4,0),
        23:(.1,-.1,0),24:(-.1,-.1,0),25:(.1,.3,0),26:(-.1,.3,0),
        27:(.1,.65,0),28:(-.1,.65,0),31:(.1,.68,-.12),32:(-.1,.68,-.12)}.items():
        pts[i]=[*p,1]
    raw=(json.dumps({'status':'ready'})+'\n'+json.dumps({'points':pts})+'\n').encode()
    packets=PosePackets()
    assert packets.feed(raw[:10])==(False,None)
    ready,latest=packets.feed(raw[10:]); assert ready and latest==pts
    rig.animation_data_clear()
    for bone in rig.pose.bones: bone.matrix_basis.identity()
    solver=PoseSolver(rig)
    rotations=solver.solve(latest)
    assert 'upperarm01.L' in rotations and all(abs(q.magnitude-1)<1e-4 for q in rotations.values())
    # Formation keeps group center, detects overlapping hips, preserves orientations.
    second=rig.copy(); second.data=rig.data.copy(); bpy.context.collection.objects.link(second)
    second.location=rig.location.copy(); second.select_set(True); rig.select_set(True)
    scene.frame_start=1; scene.frame_end=49
    d,pairs,flag,total=formation.proximity(bpy.context,[rig,second],.4)
    assert d<.0001 and pairs and flag==total
    center=(rig.location+second.location)/2
    s.formation_style='LINE'; s.formation_gap=1.2
    assert 'FINISHED' in bpy.ops.figden.group_formation()
    assert ((rig.location+second.location)/2-center).length<.0001
    assert 'FINISHED' in bpy.ops.figden.group_proximity()
    assert not formation.proximity(bpy.context,[rig,second],.4)[1]
    bpy.data.objects.remove(second,do_unlink=True)
    rig.location=(0,0,0); bpy.context.view_layer.update()
    # Independent calibrated ankle contacts on a moving pelvis; bake on a copied action.
    for side in ('L','R'):
        tip=rig.pose.bones['shin.'+side]
        target=bpy.data.objects.new('Test target '+side,None)
        pole=bpy.data.objects.new('Test pole '+side,None)
        for obj in (target,pole): bpy.context.collection.objects.link(obj)
        target.location=rig.matrix_world@tip.bone.tail_local
        pole.location=rig.matrix_world@(tip.bone.head_local+Vector((0,-1,0)))
        con=tip.constraints.new('IK'); con.name='FIGDEN IK'; con.target=target
        con.pole_target=pole; con.chain_count=2; con.influence=0; con.use_stretch=False
    rootbone=rig.pose.bones['pelvis']
    displacement=rootbone.bone.matrix_local.to_3x3().inverted()@Vector((.08,0,0))
    slide=curves_action(rig,'Slide',{(rootbone.path_from_id('location'),i):{1:0.,49:displacement[i]} for i in range(3)},'OBJECT')
    ad=rig.animation_data_create(); ad.action=slide; ad.action_slot=slide.slots[0]
    def drift():
        scene.frame_set(1); a=rig.matrix_world@rig.pose.bones['shin.L'].tail
        scene.frame_set(25); b=rig.matrix_world@rig.pose.bones['shin.L'].tail
        return abs(b.x-a.x)
    before=drift()
    assert before>.03
    assert 'FINISHED' in bpy.ops.figden.bake_calibrated_feet()
    baked=ad.action; after=drift()
    print('Calibrated ankle mid-clip drift before / after:',before,after)
    assert baked!=slide and slide.use_fake_user and baked.get('figden_calibrated_foot_bake')
    assert after<before
    assert not any(c.name==locomotion.TAG for bone in rig.pose.bones for c in bone.constraints)
    assert not any(obj.get('figden_dynamic_owner') for obj in bpy.data.objects)
    print('FIGDEN RC8 MODEL RELOAD, ARCHIVE, LIVE PACKETS, FORMATION AND CALIBRATED FOOT BAKE PASS')
finally:
    f.unregister()
