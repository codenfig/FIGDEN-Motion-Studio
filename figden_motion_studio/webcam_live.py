"""Temporary live webcam pose preview. All Blender updates occur on the main thread."""
import bpy
import json
import math
import os
import subprocess
import time
from pathlib import Path
from .advanced import rig_for
from .pose_solver import PoseSolver

# One camera operation at a time, including existing recording-to-landmarks capture.
camera_owner=None

def valid_points(points):
    return isinstance(points,list) and len(points)==33 and all(
        isinstance(p,list) and len(p)==4 and all(type(v) in (int,float) and math.isfinite(v) for v in p) for p in points)

class PosePackets:
    """Bounded JSON lines parser; only newest pose is returned per timer tick."""
    def __init__(self):
        self.buffer=b''
    def feed(self,data):
        self.buffer+=data
        if len(self.buffer)>1_000_000: raise ValueError('Camera packet buffer exceeded')
        packets=self.buffer.split(b'\n')
        self.buffer=packets.pop()
        latest=None; ready=False
        for line in packets:
            if not line: continue
            packet=json.loads(line)
            if 'error' in packet: raise ValueError(str(packet['error'])[:500])
            if packet.get('status')=='ready': ready=True
            points=packet.get('points')
            if valid_points(points): latest=points
        return ready,latest

class FIGDEN_OT_live_pose_preview(bpy.types.Operator):
    bl_idname='figden.live_pose_preview'
    bl_label='Start Live Webcam Preview'
    bl_description='Stream local pose landmarks to an unanimated FK rig; no recording, ESC restores original pose'
    _process=None
    _timer=None
    _snapshot=None
    _rig=None
    def invoke(self,context,event):
        return context.window_manager.invoke_confirm(self,event)
    def execute(self,context):
        global camera_owner
        try:
            if camera_owner is not None: raise ValueError('Another FIGDEN camera operation is running')
            if os.name!='posix': raise ValueError('Live preview currently supports macOS and Linux')
            if bpy.app.background or not context.window or not context.screen or context.screen.is_animation_playing:
                raise ValueError('Use interactive Blender with animation playback stopped')
            self._rig=rig_for(context)
            if self._rig.mode!='OBJECT': raise ValueError('Switch to Object Mode')
            ad=self._rig.animation_data
            if ad and (ad.action or ad.drivers or any(not t.mute for t in ad.nla_tracks)):
                raise ValueError('Preview on an unanimated rig; use a duplicate if necessary')
            self._solver=PoseSolver(self._rig)
            self._snapshot={b.name:b.matrix_basis.copy() for b in self._solver.bones.values()}
            s=context.scene.figden_settings
            python=Path(bpy.path.abspath(s.video_python)).expanduser()
            if not python.is_file(): raise ValueError('Select external Python with MediaPipe and OpenCV')
            self._scene=context.scene
            self._seconds=float(s.webcam_seconds)
            self._process=subprocess.Popen([str(python),str(Path(__file__).with_name('live_pose_worker.py')),
                '--camera',str(s.webcam_index),'--seconds',str(self._seconds)],stdout=subprocess.PIPE,stderr=subprocess.DEVNULL)
            os.set_blocking(self._process.stdout.fileno(),False)
            self._packets=PosePackets()
            self._started=time.monotonic(); self._ready=None; self._received=0
            self._timer=context.window_manager.event_timer_add(.05,window=context.window)
            context.window_manager.modal_handler_add(self)
            camera_owner=self
            self.report({'INFO'},'Starting live webcam. ESC restores pose and releases camera.')
            return {'RUNNING_MODAL'}
        except Exception as exc:
            self.cleanup(context); self.report({'ERROR'},str(exc)); return {'CANCELLED'}
    def cleanup(self,context):
        global camera_owner
        try:
            if self._process:
                if self._process.poll() is None: self._process.kill()
                self._process.wait()
                self._process.stdout.close()
                self._process=None
        finally:
            try:
                if self._snapshot is not None and self._rig is not None:
                    for name,matrix in self._snapshot.items():
                        bone=self._rig.pose.bones.get(name)
                        if bone: bone.matrix_basis=matrix
                    context.view_layer.update()
            except (ReferenceError,RuntimeError):
                pass
            finally:
                self._snapshot=None
                if self._timer:
                    context.window_manager.event_timer_remove(self._timer); self._timer=None
                if camera_owner is self: camera_owner=None
    def cancel(self,context):
        self.cleanup(context)
    def modal(self,context,event):
        if event.type=='ESC':
            self.cleanup(context); self.report({'INFO'},'Live preview stopped; original pose restored'); return {'CANCELLED'}
        # Prevent edits or saves via this window while transient poses are being applied.
        if event.type!='TIMER' or event.timer!=self._timer: return {'RUNNING_MODAL'}
        try:
            if self._process is None: return {'CANCELLED'}
            if context.scene!=self._scene or self._rig.mode!='OBJECT' or context.screen.is_animation_playing:
                raise ValueError('Preview scene or mode changed')
            latest=None
            for _ in range(8):
                try: data=os.read(self._process.stdout.fileno(),32768)
                except BlockingIOError: break
                if not data: break
                ready,points=self._packets.feed(data)
                if ready and self._ready is None: self._ready=time.monotonic()
                if points is not None: latest=points
            if latest is not None:
                for role,q in self._solver.solve(latest).items():
                    bone=self._solver.bones[role]
                    if bone.rotation_mode=='QUATERNION': bone.rotation_quaternion=q
                    else: bone.rotation_euler=q.to_euler(bone.rotation_mode,bone.rotation_euler)
                self._received+=1
                context.view_layer.update()
            elapsed=time.monotonic()-self._started
            code=self._process.poll()
            if code is not None:
                if code or not self._received: raise ValueError('No usable camera pose; check camera permission, dependencies and framing')
                self.cleanup(context); self.report({'INFO'},'Live preview finished; original pose restored'); return {'FINISHED'}
            if elapsed>self._seconds+120 or (self._ready is not None and time.monotonic()-self._ready>self._seconds+10):
                raise ValueError('Camera worker timed out')
            return {'RUNNING_MODAL'}
        except Exception as exc:
            self.cleanup(context); self.report({'ERROR'},str(exc)); return {'CANCELLED'}

@bpy.app.handlers.persistent
def stop_camera(*_):
    if camera_owner is not None:
        camera_owner.cleanup(bpy.context)

CLASSES=(FIGDEN_OT_live_pose_preview,)
