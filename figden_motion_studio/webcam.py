"""Opt-in webcam-to-motion capture using the existing external pose worker."""
import bpy
import subprocess
import tempfile
import time
from pathlib import Path
from .advanced import rig_for
from . import webcam_live
from .universal_rig import resolve,require,require_fk,BODY_REQUIRED

class FIGDEN_OT_webcam_capture(bpy.types.Operator):
    bl_idname='figden.webcam_capture'
    bl_label='Capture Webcam Motion'
    bl_description='Capture camera pose landmarks locally, then save the derived motion; no video recording'
    _timer=None
    _process=None
    _temp=None
    _log=None
    def invoke(self,context,event):
        return context.window_manager.invoke_confirm(self,event)
    def execute(self,context):
        try:
            if webcam_live.camera_owner is not None: raise ValueError('Another FIGDEN camera operation is running')
            if not context.window or bpy.app.background: raise ValueError('Webcam capture requires interactive Blender')
            self._rig=rig_for(context)
            mapping=resolve(self._rig); require(mapping,BODY_REQUIRED)
            require_fk(self._rig,[self._rig.pose.bones[mapping[n]] for n in BODY_REQUIRED])
            self._scene=context.scene
            s=self._scene.figden_settings
            python=Path(bpy.path.abspath(s.video_python)).expanduser()
            if not python.is_file(): raise ValueError('Select external Python with MediaPipe and OpenCV')
            self._category=s.library_category; self._bpm=s.library_bpm
            self._temp=tempfile.TemporaryDirectory(prefix='figden_camera_pose_')
            directory=Path(self._temp.name)
            self._log=(directory/'worker.log').open('wb')
            self._seconds=float(s.webcam_seconds)
            worker=Path(__file__).with_name('video_extract_worker.py')
            self._process=subprocess.Popen([str(python),str(worker),str(s.webcam_index),str(directory/'pose.json'),
                '--camera','--seconds',str(self._seconds),'--countdown','3'],stdout=subprocess.DEVNULL,stderr=self._log)
            self._started=time.monotonic()
            self._timer=context.window_manager.event_timer_add(.25,window=context.window)
            context.window_manager.modal_handler_add(self)
            context.window_manager.progress_begin(0,self._seconds+3)
            webcam_live.camera_owner=self
            self.report({'INFO'},'Camera capture starting after model initialization and 3-second warm-up; ESC cancels')
            return {'RUNNING_MODAL'}
        except Exception as exc:
            self.cleanup(context)
            self.report({'ERROR'},str(exc)); return {'CANCELLED'}
    def cleanup(self,context):
        if webcam_live.camera_owner is self: webcam_live.camera_owner=None
        if self._process:
            if self._process.poll() is None: self._process.kill()
            self._process.wait()
            self._process=None
        if self._log: self._log.close(); self._log=None
        if self._temp: self._temp.cleanup(); self._temp=None
        if self._timer:
            context.window_manager.event_timer_remove(self._timer); self._timer=None
            context.window_manager.progress_end()
    def cancel(self,context):
        self.cleanup(context)
    def modal(self,context,event):
        if event.type=='ESC':
            self.cleanup(context)
            self.report({'INFO'},'Capture cancelled; temporary data removed')
            return {'CANCELLED'}
        if event.type!='TIMER' or event.timer!=self._timer: return {'PASS_THROUGH'}
        try:
            if context.scene!=self._scene or rig_for(context)!=self._rig: raise ValueError('Target scene or rig changed')
            elapsed=time.monotonic()-self._started
            context.window_manager.progress_update(min(elapsed,self._seconds+3))
            code=self._process.poll()
            if code is None:
                if elapsed>self._seconds+120: raise ValueError('Camera worker timed out; check permissions')
                return {'PASS_THROUGH'}
            if code:
                log=(Path(self._temp.name)/'worker.log').read_text(encoding='utf-8',errors='replace')
                raise ValueError('Camera pose extraction failed: '+log[-1200:])
            s=context.scene.figden_settings
            old=(s.library_category,s.library_bpm)
            try:
                s.library_category=self._category; s.library_bpm=self._bpm
                result=bpy.ops.figden.video_learn(filepath=str(Path(self._temp.name)/'pose.json'))
                if 'FINISHED' not in result: raise ValueError('Pose reconstruction failed')
            finally:
                s.library_category,s.library_bpm=old
            self.cleanup(context)
            self.report({'INFO'},'Webcam motion saved to library; no camera footage retained')
            return {'FINISHED'}
        except Exception as exc:
            self.cleanup(context)
            self.report({'ERROR'},str(exc)); return {'CANCELLED'}

class FIGDEN_PT_webcam(bpy.types.Panel):
    bl_label='Webcam Motion Capture (Experimental)'
    bl_idname='FIGDEN_PT_webcam'
    bl_space_type='VIEW_3D'
    bl_region_type='UI'
    bl_category='FIGDEN'
    def draw(self,context):
        s=context.scene.figden_settings; l=self.layout
        l.prop(s,'character')
        l.prop(s,'video_python')
        l.prop(s,'webcam_index')
        l.prop(s,'webcam_seconds')
        l.prop(s,'library_category')
        l.prop(s,'library_bpm')
        l.label(text='Capture pose only; no video recording')
        l.operator('figden.live_pose_preview',icon='PLAY')
        l.operator('figden.webcam_capture',icon='CAMERA_DATA')
        l.label(text='3-second warm-up; ESC cancels')

CLASSES=(FIGDEN_OT_webcam_capture,FIGDEN_PT_webcam)
