"""PCM WAV analysis and non-destructive facial action utilities."""
import bpy
import wave
import math
from array import array
from mathutils import Quaternion, Vector
from .rigging import find_armature

def envelope(path):
    import os, shutil, subprocess, tempfile
    if not str(path).lower().endswith('.wav'):
        ffmpeg=shutil.which('ffmpeg') or next((p for p in ('/usr/local/bin/ffmpeg','/opt/homebrew/bin/ffmpeg') if os.path.isfile(p) and os.access(p,os.X_OK)),None)
        if not ffmpeg: raise ValueError('Install FFmpeg and add it to PATH for compressed audio analysis')
        with tempfile.TemporaryDirectory(prefix='figden_audio_') as tmp:
            wav=os.path.join(tmp,'audio.wav')
            subprocess.run([ffmpeg,'-nostdin','-v','error','-i',str(path),'-vn','-ac','1','-ar','22050','-c:a','pcm_s16le',wav],check=True,timeout=300,capture_output=True)
            return envelope(wav)
    return pcm_envelope(path)

def pcm_envelope(path):
    with wave.open(path,'rb') as w:
        if w.getsampwidth()!=2 or w.getcomptype()!='NONE':
            raise ValueError('Use uncompressed 16-bit PCM WAV')
        rate, channels = w.getframerate(), w.getnchannels()
        hop = max(1,round(rate/50))
        values = []
        while True:
            raw = w.readframes(hop)
            if not raw:
                break
            samples = array('h',raw)
            import sys
            if sys.byteorder!='little':
                samples.byteswap()
            values.append(math.sqrt(sum(x*x for x in samples)/len(samples))/32768)
    if len(values)<2:
        raise ValueError('Audio too short')
    return values,hop/rate

def estimate_bpm(values,dt):
    onset = [max(0,b-a) for a,b in zip(values,values[1:])]
    if len(onset)*dt<8 or max(onset,default=0)<.0001:
        raise ValueError('Use at least eight seconds of rhythmic audio')
    lo,hi = round(60/180/dt),round(60/60/dt)
    def score(lag):
        a,b = onset[:-lag],onset[lag:]
        return sum(x*y for x,y in zip(a,b))/max(1e-12,math.sqrt(sum(x*x for x in a)*sum(y*y for y in b)))
    lag = max(range(lo,hi+1),key=score)
    return 60/(lag*dt)

class FIGDEN_OT_analyze_audio(bpy.types.Operator):
    bl_idname='figden.analyze_audio'
    bl_label='Estimate Audio Tempo'
    def execute(self,context):
        s=context.scene.figden_settings
        try:
            values,dt=envelope(bpy.path.abspath(s.audio_path))
            s.bpm=estimate_bpm(values,dt)
            self.report({'INFO'},f'Estimated tempo {s.bpm:.1f} BPM; verify by ear')
        except Exception as exc:
            self.report({'ERROR'},str(exc))
            return {'CANCELLED'}
        return {'FINISHED'}

class FIGDEN_OT_audio_jaw(bpy.types.Operator):
    bl_idname='figden.audio_jaw'
    bl_label='Generate Audio Jaw Action'
    bl_options={'REGISTER','UNDO'}
    def execute(self,context):
        s=context.scene.figden_settings
        action=None
        try:
            rig=find_armature(s.character or context.active_object)
            if not rig or 'jaw' not in rig.pose.bones:
                raise ValueError('Select MPFB rig with jaw bone')
            bone=rig.pose.bones['jaw']
            if bone.rotation_mode=='AXIS_ANGLE':
                raise ValueError('Use Euler or quaternion rotation mode')
            values,dt=envelope(bpy.path.abspath(s.audio_path))
            fps=context.scene.render.fps/context.scene.render.fps_base
            peak=max(values)
            if peak<.0001:
                raise ValueError('Silent audio')
            action=bpy.data.actions.new('FIGDEN Audio Jaw')
            action.use_fake_user=True
            slot=action.slots.new(id_type='OBJECT',name=rig.name)
            bag=action.layers.new('Jaw').strips.new(type='KEYFRAME').channelbag(slot,ensure=True)
            path=bone.path_from_id('rotation_quaternion' if bone.rotation_mode=='QUATERNION' else 'rotation_euler')
            frames={}
            for i,v in enumerate(values):
                q=Quaternion(Vector((1,0,0)),math.radians(25)*s.intensity*min(1,v/peak))
                frames[1+round(i*dt*fps)]=tuple(q if bone.rotation_mode=='QUATERNION' else q.to_euler(bone.rotation_mode))
            for index in range(len(next(iter(frames.values())))):
                curve=bag.fcurves.new(path,index=index)
                coords=[x for frame,v in frames.items() for x in (frame,v[index])]
                curve.keyframe_points.add(len(frames))
                curve.keyframe_points.foreach_set('co',coords)
                for key in curve.keyframe_points:
                    key.interpolation='LINEAR'
                curve.update()
            s.motion=action.name
            self.report({'INFO'},'Created separate jaw action; combine manually in NLA')
        except Exception as exc:
            if action:
                bpy.data.actions.remove(action)
            self.report({'ERROR'},str(exc))
            return {'CANCELLED'}
        return {'FINISHED'}

class FIGDEN_OT_import_motion(bpy.types.Operator):
    bl_idname='figden.import_motion'
    bl_label='Import Motion File'
    bl_options={'REGISTER','UNDO'}
    filepath:bpy.props.StringProperty(subtype='FILE_PATH')
    def invoke(self,context,event):
        context.window_manager.fileselect_add(self)
        return {'RUNNING_MODAL'}
    def execute(self,context):
        try:
            if self.filepath.lower().endswith('.bvh'):
                return bpy.ops.import_anim.bvh(filepath=self.filepath)
            if self.filepath.lower().endswith('.fbx'):
                return bpy.ops.import_scene.fbx(filepath=self.filepath)
            raise ValueError('Select BVH or FBX')
        except Exception as exc:
            self.report({'ERROR'},str(exc))
            return {'CANCELLED'}

class FIGDEN_PT_audio(bpy.types.Panel):
    bl_label='Audio and Motion Import'
    bl_idname='FIGDEN_PT_audio'
    bl_space_type='VIEW_3D'
    bl_region_type='UI'
    bl_category='FIGDEN'
    def draw(self,context):
        col=self.layout.column()
        col.prop(context.scene.figden_settings,'audio_path')
        col.operator('figden.analyze_audio')
        col.operator('figden.audio_jaw')
        col.operator('figden.import_motion')

CLASSES=(FIGDEN_OT_analyze_audio,FIGDEN_OT_audio_jaw,FIGDEN_OT_import_motion,FIGDEN_PT_audio)

