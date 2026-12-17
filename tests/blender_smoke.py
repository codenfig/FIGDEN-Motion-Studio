"""Run with Blender --background --factory-startup --python-exit-code 1 --python tests/blender_smoke.py."""
import sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
import bpy
import figden_motion_studio as f
f.register()
try:
    assert f.bl_info['version']==(1,0,0)
    assert len(f.MOTION_ITEMS)==250
    ids=[c.bl_idname for c in f.CLASSES if issubclass(c,bpy.types.Operator)]
    assert len(ids)==len(set(ids))
    for name in ids:
        ns,op=name.split('.')
        getattr(getattr(bpy.ops,ns),op).get_rna_type()
    bpy.ops.object.select_all(action='SELECT')
    bpy.ops.object.delete(use_global=False)
    bpy.ops.object.armature_add()
    rig=bpy.context.object
    rig.name='FIGDEN Smoke Rig'
    bpy.ops.object.mode_set(mode='EDIT')
    bone=rig.data.edit_bones[0]
    bone.name='head'
    bone.head=(0,0,1)
    bone.tail=(0,0,2)
    from figden_motion_studio.procedural import PRESETS
    names=sorted({track[0] for _,tracks in PRESETS.values() for track in tracks})
    for i,name in enumerate(names):
        if name not in rig.data.edit_bones:
            bone=rig.data.edit_bones.new(name)
            bone.head=(0,0,0.1+i*0.01)
            bone.tail=(0,0,0.2+i*0.01)
    bpy.ops.object.mode_set(mode='OBJECT')
    s=bpy.context.scene.figden_settings
    s.character=rig
    s.preset='HEAD_TURN'
    s.duration=2
    assert 'FINISHED' in bpy.ops.figden.generate_motion()
    assert rig.animation_data.action is not None
    original=rig.animation_data.action
    s.duration=0.5
    for item in f.MOTION_ITEMS:
        s.preset=item[0]
        assert 'FINISHED' in bpy.ops.figden.generate_motion(),item[0]
        assert rig.animation_data.action is not None
    assert original.name in bpy.data.actions
    assert 'FINISHED' in bpy.ops.figden.generate_all_motions()
    print('FIGDEN ALL 250 PRESETS AND SEQUENCE PASS')
    # Isolate persistent assets from the user's actual library.
    import tempfile
    import figden_motion_studio.library as library
    original_directory=library.directory
    with tempfile.TemporaryDirectory() as tmp:
        library.directory=lambda: Path(tmp)
        try:
            s.motion=original.name
            assert 'FINISHED' in bpy.ops.figden.library_save()
            assets=library.entries()
            assert len(assets)==1
            assert (Path(tmp)/assets[0]['asset']).is_file()
            assert 'FINISHED' in bpy.ops.figden.library_load(asset=assets[0]['asset'])
            assert s.motion!=original.name
            from figden_motion_studio.mocap import clips_for
            clips_for(rig,[s.motion])
            from figden_motion_studio.library_backup import backup,restore
            with tempfile.TemporaryDirectory() as archive_dir:
                archive=Path(archive_dir)/'backup.zip'
                backup(Path(tmp),archive)
                dest=Path(archive_dir)/'restored'
                dest.mkdir()
                assert restore(dest,archive)==2
                assert restore(dest,archive)==0
            from figden_motion_studio.neural import train,features
            import numpy as np
            x=features(np.linspace(0,1,64),.5)
            y=x[:,:2]
            w,b,v,c=train(x,y)
            assert np.mean((np.tanh(x@w+b)@v+c-y)**2)<.1
            print('FIGDEN BACKUP AND NEURAL TRAINING PASS')
            print('FIGDEN PERSISTENT LIBRARY ROUNDTRIP PASS')
        finally:
            library.directory=original_directory
    # AutoDance procedural fallback with a synthetic 120 BPM soundtrack.
    import wave, math, struct
    from figden_motion_studio.dance import energy_sections
    from figden_motion_studio.autodance import suggest_style
    assert energy_sections([.1]*4+[1.]*4,1)==['QUIET','MID']
    assert suggest_style(70,.5)=='SLOW_GROOVE'
    bpy.context.view_layer.objects.active=rig
    bpy.ops.object.mode_set(mode='EDIT')
    required=['root','spine05','spine03','spine01','head']
    required += [n+'.'+side for side in ('L','R') for n in ('upperleg01','lowerleg01','foot','clavicle','upperarm01','lowerarm01','wrist')]
    for i,n in enumerate(required):
        if n not in rig.data.edit_bones:
            bone=rig.data.edit_bones.new(n)
            bone.head=(0,0,.2+i*.03)
            bone.tail=(0,0,.3+i*.03)
    bpy.ops.object.mode_set(mode='OBJECT')
    with tempfile.TemporaryDirectory() as tmp:
        audio=Path(tmp)/'beat.wav'
        rate=8000
        with wave.open(str(audio),'wb') as w:
            w.setparams((1,2,rate,0,'NONE','not compressed'))
            w.writeframes(b''.join(struct.pack('<h',int(12000*math.sin(2*math.pi*220*i/rate)) if i%(rate//2)<rate//20 else 0) for i in range(rate*12)))
        s.audio_path=str(audio)
        s.autodance_source='PROCEDURAL'
        s.autodance_auto_style=False
        s.autodance_foot_lock=False
        assert 'FINISHED' in bpy.ops.figden.autodance()
        assert rig.animation_data.action.get('figden_music_dynamics')
        assert bpy.context.scene.frame_end>=12*bpy.context.scene.render.fps-1
        for strip in list(bpy.context.scene.sequence_editor.strips):
            bpy.context.scene.sequence_editor.strips.remove(strip)
        s.audio_path=''
    print('FIGDEN AUTODANCE PROCEDURAL SOUNDTRACK PASS')
    s.studio_reactive='OFF'
    s.studio_fog=False
    s.studio_motion='STATIC'
    assert 'FINISHED' in bpy.ops.figden.studio_build()
    col=next(c for c in bpy.context.scene.collection.children if c.get('figden_studio_owned'))
    assert len(col.objects)==10
    assert 'FINISHED' in bpy.ops.figden.studio_build()
    assert sum(bool(c.get('figden_studio_owned')) for c in bpy.context.scene.collection.children)==1
    assert 'FINISHED' in bpy.ops.figden.studio_clear()
    assert not any(c.get('figden_studio_owned') for c in bpy.context.scene.collection.children)
    # Exercise guided preparation with a bound synthetic mesh.
    import tempfile
    bpy.ops.mesh.primitive_cube_add(size=0.4,location=(0,0,1))
    mesh=bpy.context.object
    mod=mesh.modifiers.new('Smoke binding','ARMATURE')
    mod.object=rig
    group=mesh.vertex_groups.new(name='head')
    group.add(list(range(len(mesh.data.vertices))),1.0,'REPLACE')
    s.creative_source='EXISTING'
    s.dance_music=True
    s.audio_path=''
    with tempfile.TemporaryDirectory() as tmp:
        s.video_output=str(Path(tmp)/'smoke.mp4')
        assert 'FINISHED' in bpy.ops.figden.prepare_video()
        scene=bpy.context.scene
        assert scene.camera is not None
        assert scene.render.image_settings.file_format=='FFMPEG'
        assert scene.render.ffmpeg.codec=='H264'
        assert scene.render.ffmpeg.audio_codec=='AAC'
        from figden_motion_studio.delivery import inspect
        assert not inspect(bpy.context)[2]['errors']
        for fmt in ('FBX','GLB'):
            path=Path(tmp)/('character.'+fmt.lower())
            assert 'FINISHED' in bpy.ops.figden.export_character(filepath=str(path),format=fmt)
            assert path.stat().st_size>0
        # Render a short real MP4 using CPU Cycles for headless CI.
        scene.render.engine='CYCLES'
        scene.cycles.device='CPU'
        scene.cycles.samples=1
        scene.render.resolution_x=128
        scene.render.resolution_y=72
        scene.render.resolution_percentage=100
        scene.frame_start=1
        scene.frame_end=4
        scene.render.filepath=str(Path(tmp)/'render.mp4')
        assert 'FINISHED' in bpy.ops.render.render(animation=True)
        videos=list(Path(tmp).glob('render*.mp4'))
        assert videos and all(v.stat().st_size>0 for v in videos)
        print('FIGDEN REAL MP4 RENDER PASS')
        assert 'FINISHED' in bpy.ops.figden.studio_clear()
    print('FIGDEN GUIDED PREPARATION AND EXPORT PASS')
    print('FIGDEN BLENDER SMOKE PASS')
finally:
    f.unregister()
assert not hasattr(bpy.types.Scene,'figden_settings')
f.register()
f.unregister()
