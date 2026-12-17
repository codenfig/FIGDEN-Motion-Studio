"""Synthetic FIGDEN 57-bone layout tests; full animation requires Blender 4.5."""
import sys
import importlib.util
from pathlib import Path
import bpy
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))
full=bpy.app.version>=(4,5,0)
if full:
    import figden_motion_studio as f
    from figden_motion_studio import universal_rig as u
    f.register()
else:
    spec=importlib.util.spec_from_file_location('universal_rig',ROOT/'figden_motion_studio/universal_rig.py')
    u=importlib.util.module_from_spec(spec)
    spec.loader.exec_module(u)

def make_rig(name,kind):
    bpy.ops.object.select_all(action='DESELECT')
    data=bpy.data.armatures.new(name)
    rig=bpy.data.objects.new(name,data)
    bpy.context.collection.objects.link(rig)
    rig.select_set(True)
    bpy.context.view_layer.objects.active=rig
    bpy.ops.object.mode_set(mode='EDIT')
    def add(n,h,t,p=None,deform=True):
        b=data.edit_bones.new(n); b.head=h; b.tail=t
        if p: b.parent=data.edit_bones[p]
        b.use_deform=deform
        return n
    fig=kind=='FIGDEN'
    hip=add('pelvis' if fig else 'root',(0,0,1),(0,0,1.12))
    spine=add('spine' if fig else 'spine05',(0,0,1.12),(0,0,1.35),hip)
    chest=add('chest' if fig else 'spine03',(0,0,1.35),(0,0,1.55),spine)
    if not fig: chest=add('spine01',(0,0,1.55),(0,0,1.6),chest)
    neck=add('neck' if fig else 'neck01',(0,0,1.6),(0,0,1.7),chest)
    add('head',(0,0,1.7),(0,0,1.9),neck)
    for side,sign in [('L',1),('R',-1)]:
        def name(a,b): return (a if fig else b)+'.'+side
        sh=add(name('shoulder','clavicle'),(0,0,1.55),(.18*sign,0,1.55),chest)
        upper=add(name('upper_arm','upperarm01'),(.18*sign,0,1.55),(.45*sign,0,1.50),sh)
        lower=add(name('forearm','lowerarm01'),(.45*sign,0,1.50),(.70*sign,0,1.48),upper)
        hand=add(name('hand','wrist'),(.70*sign,0,1.48),(.78*sign,0,1.48),lower)
        for index,finger in enumerate(('thumb','index','middle','ring','little'),1):
            parent=hand
            for joint in range(1,3 if fig and finger=='thumb' else 4):
                x=.78+.035*(joint-1)
                n=f'finger_{finger}.{joint:02d}.{side}' if fig else f'finger{index}-{joint}.{side}'
                parent=add(n,(x*sign,index*.015,1.48),((x+.035)*sign,index*.015,1.48),parent)
        thigh=add(name('thigh','upperleg01'),(.10*sign,0,1),(.10*sign,-.05,.56),hip)
        shin=add(name('shin','lowerleg01'),(.10*sign,-.05,.56),(.10*sign,0,.12),thigh)
        foot=add('foot.'+side,(.10*sign,0,.12),(.10*sign,-.14,.06),shin)
        add(name('toe','toe1-1'),(.10*sign,-.14,.06),(.10*sign,-.22,.06),foot)
        if fig:
            for control,h in [('target_hand',(.70*sign,0,1.48)),('elbow_pole',(.45*sign,.4,1.5)),('target_foot',(.10*sign,0,.12)),('knee_pole',(.10*sign,-.4,.56))]:
                add(control+'.'+side,h,(h[0],h[1],h[2]+.08),deform=False)
    if not fig: add('jaw',(0,0,1.76),(0,-.08,1.7),'head')
    bpy.ops.object.mode_set(mode='OBJECT')
    return rig

fig=make_rig('FIGDEN 57','FIGDEN')
assert len(fig.pose.bones)==57
names=set(fig.pose.bones.keys())
m=u.resolve(fig)
u.require(m,u.BODY_REQUIRED)
assert u.family(fig,m)=='FIGDEN'
assert m['root']=='pelvis' and m['upperarm01.L']=='upper_arm.L' and m['lowerleg01.R']=='shin.R'
assert m['finger2-3.L']=='finger_index.03.L' and 'finger1-3.L' not in m
assert 'jaw' not in m and 'spine01' not in m
assert u.travel_bone(fig)==fig.pose.bones['pelvis']
assert not any('target_' in n or '_pole' in n for n in m.values())
assert u.resolve(fig,{'head':'neck'})['head']=='neck'
try:
    u.resolve(fig,{'head':'neck','neck01':'neck'})
    raise AssertionError('Duplicate mapping accepted')
except ValueError: pass
con=fig.pose.bones['shin.L'].constraints.new('IK')
con.target=fig; con.subtarget='target_foot.L'; con.chain_count=2
try:
    u.require_fk(fig,[fig.pose.bones['thigh.L']])
    raise AssertionError('Active IK accepted')
except ValueError: pass
assert u.switch_fk(fig)==1 and con.mute and con.influence==1
u.require_fk(fig,[fig.pose.bones['thigh.L']])
assert u.restore_ik(fig)==(1,[]) and not con.mute
assert u.switch_fk(fig)==1
native=make_rig('MPFB fixture','MPFB')
assert u.family(native)=='MPFB'
u.require(u.resolve(native),u.BODY_REQUIRED)
assert u.resolve(native)['spine01']=='spine01'
assert set(fig.pose.bones.keys())==names
print('FIGDEN 57 / MPFB mapping, constraint preservation and override PASS')
if full:
    from figden_motion_studio.procedural import generate_motion,PRESETS
    from figden_motion_studio.sequence import all_motions
    from figden_motion_studio.dance import dance
    from figden_motion_studio.retarget import mixamo_mapping
    from figden_motion_studio.mocap import clips_for
    from figden_motion_studio.portable_motion import profile,convert
    from bpy_extras.anim_utils import action_get_channelbag_for_slot
    import tempfile, wave, struct, math
    try:
        scene=bpy.context.scene
        s=scene.figden_settings
        s.character=fig
        assert 'FINISHED' in bpy.ops.figden.detect_rig_mapping()
        assert 'FINISHED' in bpy.ops.figden.save_rig_mapping()
        modes={b.name:b.rotation_mode for b in fig.pose.bones}
        action=generate_motion(scene,fig,'WAVE',1)
        clips_for(fig,[action.name])
        assert any('upper_arm.R' in c.data_path for c in action_get_channelbag_for_slot(action,action.slots[0]).fcurves)
        assert modes=={b.name:b.rotation_mode for b in fig.pose.bones}
        action=generate_motion(scene,fig,'FINGER_1_L_CURL',1)
        assert 'finger1-3.L' in action['figden_optional_roles_missing']
        try: generate_motion(scene,fig,'JAW',1); raise AssertionError('Invented jaw')
        except ValueError: pass
        seq=all_motions(scene,fig,.2)
        assert 'JAW' in seq['figden_skipped_presets']
        a=generate_motion(scene,native,'WAVE',1)
        b=convert(fig,a,profile(native,a,a.slots[0]))
        clips_for(fig,[b.name])
        assert 'upper_arm.R' in ' '.join(c.data_path for c in action_get_channelbag_for_slot(b,b.slots[0]).fcurves)
        assert mixamo_mapping(native,fig)['forearm.R']=='lowerarm01.R'
        s.retarget_source=native
        s.retarget_translation=True
        scene.frame_start=1; scene.frame_end=10
        assert 'FINISHED' in bpy.ops.figden.map_mixamo()
        assert 'FINISHED' in bpy.ops.figden.retarget_motion()
        clips_for(fig,[s.motion])
        s.retarget_translation=False
        s.duration=2; s.dance_music=False
        a=dance(bpy.context)
        clips_for(fig,[a.name])
        assert any('pelvis' in c.data_path and c.data_path.endswith('location') for c in action_get_channelbag_for_slot(a,a.slots[0]).fcurves)
        with tempfile.TemporaryDirectory() as tmp:
            p=Path(tmp)/'beat.wav'
            rate=8000
            with wave.open(str(p),'wb') as w:
                w.setparams((1,2,rate,0,'NONE','not compressed'))
                w.writeframes(b''.join(struct.pack('<h',int(12000*math.sin(2*math.pi*220*i/rate)) if i%(rate//2)<rate//20 else 0) for i in range(rate*12)))
            s.audio_path=str(p); s.autodance_source='PROCEDURAL'; s.autodance_auto_style=False
            assert 'FINISHED' in bpy.ops.figden.autodance()
            assert fig.animation_data.action.get('figden_music_dynamics')
            assert scene.frame_end>=12*scene.render.fps-1
        import json
        import figden_motion_studio.library as lib
        original_directory=lib.directory
        with tempfile.TemporaryDirectory() as tmp:
            lib.directory=lambda: Path(tmp)
            try:
                pts=[[0,0,0,1] for _ in range(33)]
                for i,p in {7:(.06,-.72,0),8:(-.06,-.72,0),11:(.18,-.55,0),12:(-.18,-.55,0),
                    13:(.36,-.45,0),14:(-.36,-.45,0),15:(.52,-.4,0),16:(-.52,-.4,0),
                    23:(.1,-.1,0),24:(-.1,-.1,0),25:(.1,.3,0),26:(-.1,.3,0),
                    27:(.1,.65,0),28:(-.1,.65,0),31:(.1,.68,-.12),32:(-.1,.68,-.12)}.items():
                    pts[i]=[*p,1]
                pose=Path(tmp)/'pose.json'
                pose.write_text(json.dumps({'schema':1,'format':'mediapipe_pose_world','frames':[
                    {'time':i*.1,'points':pts,'anchor':[.5+i*.01,.5,.5]} for i in range(4)]}))
                assert 'FINISHED' in bpy.ops.figden.video_learn(filepath=str(pose))
                pose.unlink()
                assets=lib.entries()
                assert len(assets)==1 and assets[0].get('rig_profile')
                assert len(list(Path(tmp).iterdir()))==2
                assert 'FINISHED' in bpy.ops.figden.library_load(asset=assets[0]['asset'])
            finally:
                lib.directory=original_directory
        assert set(fig.pose.bones.keys())==names
        assert con.mute
        print('FIGDEN 57 presets, sequence, portable retarget, dance and AutoDance PASS')
    finally:
        f.unregister()
else:
    print('Blender <4.5: mapping / IK smoke only; full animation tests require 4.5')
