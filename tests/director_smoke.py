"""Blender 4.5 regression for the local AutoDirector and group choreography."""
import sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
import bpy
import json
import math
import struct
import tempfile
import wave
import figden_motion_studio as f
from figden_motion_studio.director import motion_review
from figden_motion_studio.universal_rig import resolve, BODY_REQUIRED
from bpy_extras.anim_utils import action_get_channelbag_for_slot

def make_rig(name,fig):
    bpy.ops.object.select_all(action='DESELECT')
    data=bpy.data.armatures.new(name)
    rig=bpy.data.objects.new(name,data)
    bpy.context.collection.objects.link(rig)
    rig.select_set(True); bpy.context.view_layer.objects.active=rig
    bpy.ops.object.mode_set(mode='EDIT')
    def add(n,h,t,parent=None):
        b=data.edit_bones.new(n); b.head=h; b.tail=t
        if parent: b.parent=data.edit_bones[parent]
        return n
    root=add('pelvis' if fig else 'root',(0,0,1),(0,0,1.1))
    spine=add('spine' if fig else 'spine05',(0,0,1.1),(0,0,1.4),root)
    chest=add('chest' if fig else 'spine03',(0,0,1.4),(0,0,1.65),spine)
    add('head',(0,0,1.7),(0,0,1.9),chest)
    for side,sign in [('L',1),('R',-1)]:
        def n(fig_name,mpfb_name): return (fig_name if fig else mpfb_name)+'.'+side
        sh=add(n('shoulder','clavicle'),(0,0,1.6),(.18*sign,0,1.6),chest)
        upper=add(n('upper_arm','upperarm01'),(.18*sign,0,1.6),(.45*sign,0,1.55),sh)
        lower=add(n('forearm','lowerarm01'),(.45*sign,0,1.55),(.68*sign,0,1.5),upper)
        add(n('hand','wrist'),(.68*sign,0,1.5),(.79*sign,0,1.5),lower)
        thigh=add(n('thigh','upperleg01'),(.12*sign,0,1),(.12*sign,-.04,.57),root)
        shin=add(n('shin','lowerleg01'),(.12*sign,-.04,.57),(.12*sign,0,.12),thigh)
        add('foot.'+side,(.12*sign,0,.12),(.12*sign,-.18,.05),shin)
    bpy.ops.object.mode_set(mode='OBJECT')
    assert set(BODY_REQUIRED)<=set(resolve(rig))
    return rig

f.register()
try:
    bpy.ops.object.select_all(action='SELECT'); bpy.ops.object.delete(use_global=False)
    fig=make_rig('FIGDEN leader',True); mpfb=make_rig('MPFB backup',False)
    mpfb.location.x=2
    fig.select_set(True); mpfb.select_set(True); bpy.context.view_layer.objects.active=fig
    scene=bpy.context.scene; s=scene.figden_settings
    s.character=fig
    s.director_prompt='Mix Bongo Flava and Amapiano, gentle verse and energetic chorus, cinematic, wide shots'
    assert 'FINISHED' in bpy.ops.figden.apply_direction()
    assert s.dance_style=='BONGO_FLAVA' and s.dance_style_secondary=='AMAPIANO'
    scene.timeline_markers.new('User marker',frame=3)
    with tempfile.TemporaryDirectory() as tmp:
        path=Path(tmp)/'sections.wav'; rate=8000
        with wave.open(str(path),'wb') as w:
            w.setparams((1,2,rate,0,'NONE','not compressed'))
            levels=[.12,.8,.9,.24,.75,.9]
            w.writeframes(b''.join(struct.pack('<h',int(14000*levels[min(5,i//(rate*4))]*math.sin(2*math.pi*220*i/rate)) if i%(rate//2)<rate//20 else 0) for i in range(rate*24)))
        s.audio_path=str(path)
        assert 'FINISHED' in bpy.ops.figden.music_structure()
        assert scene.timeline_markers.get('User marker')
        markers=[m for m in scene.timeline_markers if m.name.startswith('FIGDEN Music / ')]
        assert len(markers)>=3
        s.dance_music=True
        s.director_group_mode='UNISON'
        assert 'FINISHED' in bpy.ops.figden.group_dance()
        first,second=fig.animation_data.action,mpfb.animation_data.action
        assert first!=second and first['figden_variation_seed']==second['figden_variation_seed']
        assert first.frame_range[:]==second.frame_range[:]
        assert first['figden_secondary_style']=='AMAPIANO'
        assert any('upper_arm' in x.data_path for x in action_get_channelbag_for_slot(first,first.slots[0]).fcurves)
        assert any('upperarm01' in x.data_path for x in action_get_channelbag_for_slot(second,second.slots[0]).fcurves)
        assert len([st for st in scene.sequence_editor.strips if st.get('figden_dance_audio')])==1
        assert mpfb.location.x==2
        s.director_group_mode='VARIED'
        assert 'FINISHED' in bpy.ops.figden.group_dance()
        a,b=fig.animation_data.action,mpfb.animation_data.action
        assert a['figden_variation_seed']!=b['figden_variation_seed']
        assert len([st for st in scene.sequence_editor.strips if st.get('figden_dance_audio')])==1
        assert {'QUIET','HIGH'}<=set(x['kind'] for x in json.loads(a['figden_music_sections']))
        scene.frame_set(17,subframe=.25)
        result=motion_review(bpy.context,fig)
        assert result['frames']>10 and result['audio_coverage']>=.99
        assert scene.frame_current==17 and abs(scene.frame_subframe-.25)<1e-5
        assert 'FINISHED' in bpy.ops.figden.motion_review()
        # A failed group preflight must leave earlier successful actions and sound alone.
        data=bpy.data.armatures.new('Invalid')
        bad=bpy.data.objects.new('Invalid',data); bpy.context.collection.objects.link(bad)
        bad.select_set(True)
        try:
            res=bpy.ops.figden.group_dance()
            assert 'CANCELLED' in res
        except RuntimeError: pass
        assert fig.animation_data.action==a and mpfb.animation_data.action==b
        assert len([st for st in scene.sequence_editor.strips if st.get('figden_dance_audio')])==1
        bpy.data.objects.remove(bad,do_unlink=True)
        s.director_build_studio=True; s.studio_fog=False
        assert 'FINISHED' in bpy.ops.figden.directed_dance()
        assert scene.camera and s.director_music_cuts
        cuts=[m for m in scene.timeline_markers if m.camera and m.name.startswith('FIGDEN Studio / ')]
        assert len(cuts)>=5 and scene.timeline_markers.get('User marker')
        assert len([st for st in scene.sequence_editor.strips if st.get('figden_dance_audio')])==1
        assert 'FINISHED' in bpy.ops.figden.studio_clear()
        print('FIGDEN DIRECTOR PROMPTS, MUSIC STRUCTURE, GROUP DANCE, MOTION REVIEW AND CAMERA CUTS PASS')
finally:
    f.unregister()
