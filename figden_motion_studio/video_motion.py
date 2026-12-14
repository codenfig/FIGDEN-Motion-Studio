"""Experimental single-camera pose reconstruction; no footage storage."""
import bpy
import json
import math
import subprocess
import tempfile
from pathlib import Path
from mathutils import Vector, Matrix
from .advanced import rig_for
from .mocap import clips_for

# MediaPipe anatomical left/right, mapped to MPFB.
MAP={'upperarm01.L':(11,13),'lowerarm01.L':(13,15),
     'upperarm01.R':(12,14),'lowerarm01.R':(14,16),
     'upperleg01.L':(23,25),'lowerleg01.L':(25,27),
     'upperleg01.R':(24,26),'lowerleg01.R':(26,28),
     'foot.L':(27,31),'foot.R':(28,32)}

class FIGDEN_OT_video_learn(bpy.types.Operator):
    bl_idname='figden.video_learn'
    bl_label='Learn Extracted Video Motion'
    filepath:bpy.props.StringProperty(subtype='FILE_PATH')
    def invoke(self,context,event):
        context.window_manager.fileselect_add(self)
        return {'RUNNING_MODAL'}
    def execute(self,context):
        action=None
        try:
            rig=rig_for(context)
            s=context.scene.figden_settings
            with open(self.filepath,encoding='utf-8') as stream:
                data=json.load(stream)
            if data.get('schema')!=1 or data.get('format')!='mediapipe_pose_world':
                raise ValueError('Select FIGDEN extracted pose JSON')
            frames=data['frames']
            if not 2<=len(frames)<=54000: raise ValueError('Invalid frame count')
            bones={n:rig.pose.bones[n] for n in MAP}
            torso=[n for n in ('root','spine05','spine03','spine01','head') if n in rig.pose.bones]
            bones.update({n:rig.pose.bones[n] for n in torso})
            if any(b.rotation_mode=='AXIS_ANGLE' for b in bones.values()):
                raise ValueError('Use Euler or quaternion rotation modes')
            fps=context.scene.render.fps/context.scene.render.fps_base
            action=bpy.data.actions.new('FIGDEN Video Dance')
            slot=action.slots.new(id_type='OBJECT',name=rig.name)
            bag=action.layers.new('Video Motion').strips.new(type='KEYFRAME').channelbag(slot,ensure=True)
            tracks={}
            previous={}
            eulers={}
            last=-1
            for item in frames:
                t=float(item['time'])
                if not math.isfinite(t) or t<0 or t<=last: raise ValueError('Invalid timestamps')
                last=t
                pts=item['points']
                if not pts or len(pts)!=33: continue
                def point(i):
                    x,y,z,v=pts[i]
                    if v<.55 or not all(math.isfinite(a) for a in (x,y,z,v)): return None
                    return Vector((x,z,-y))
                desired={}
                for n in torso+list(MAP):
                    if n in torso:
                        l,r,hl,hr=[point(i) for i in (11,12,23,24)]
                        if any(v is None for v in (l,r,hl,hr)): continue
                        p=(hl+hr)*.5
                        q=(l+r)*.5
                        if n=='head':
                            ears=[point(i) for i in (7,8)]
                            if any(v is None for v in ears): continue
                            p=q
                            q=(ears[0]+ears[1])*.5
                    else:
                        a,b=MAP[n]
                        p,q=point(a),point(b)
                    if p is None or q is None or (q-p).length<.00001: continue
                    bone=bones[n]
                    rest=bone.bone.matrix_local.to_quaternion()
                    direction=rest @ Vector((0,1,0))
                    world=direction.rotation_difference((q-p).normalized()) @ rest
                    if n in torso:
                        # Anatomical frame: right-to-left axis and torso up.
                        side=(hl-hr) if n=='root' else (l-r)
                        if n=='head': side=ears[0]-ears[1]
                        up=(q-p).normalized()
                        side=side-up*side.dot(up)
                        if side.length>1e-5:
                            side.normalize()
                            forward=up.cross(side).normalized()
                            basis=Matrix((side,forward,up)).transposed()
                            # Rest convention: character left +X, forward -Y, up +Z.
                            reference=Matrix(((1,0,0),(0,1,0),(0,0,1)))
                            world=(basis @ reference.transposed()).to_quaternion() @ rest
                    parent=bone.parent
                    parent_pose=parent.bone.matrix_local.to_quaternion() if parent else None
                    while parent:
                        if parent.name in desired:
                            parent_pose=desired[parent.name] @ parent.bone.matrix_local.to_quaternion().inverted() @ bone.parent.bone.matrix_local.to_quaternion()
                            break
                        parent=parent.parent
                    local=rest.inverted() @ world if not bone.parent else rest.inverted() @ bone.parent.bone.matrix_local.to_quaternion() @ parent_pose.inverted() @ world
                    if n in previous: local=previous[n].slerp(local,.45)
                    previous[n]=local
                    desired[n]=(parent_pose @ bone.parent.bone.matrix_local.to_quaternion().inverted() @ rest @ local) if bone.parent else rest @ local
                    prop='rotation_quaternion' if bone.rotation_mode=='QUATERNION' else 'rotation_euler'
                    if prop=='rotation_quaternion':
                        value=local
                    else:
                        value=local.to_euler(bone.rotation_mode,eulers[n]) if n in eulers else local.to_euler(bone.rotation_mode)
                        eulers[n]=value.copy()
                    for i,v in enumerate(value):
                        tracks.setdefault((bone.path_from_id(prop),i),[]).extend((1+t*fps,v))
            if len(previous)!=len(bones) or not tracks or min(len(v) for v in tracks.values())<4: raise ValueError('Insufficient visible motion')
            for (path,index),coords in tracks.items():
                curve=bag.fcurves.new(path,index=index)
                curve.keyframe_points.add(len(coords)//2)
                curve.keyframe_points.foreach_set('co',coords)
                for key in curve.keyframe_points: key.interpolation='LINEAR'
                curve.update()
            clips_for(rig,[action.name])
            action.use_fake_user=True
            action['figden_source']='video_pose'
            old=s.motion
            s.motion=action.name
            if 'FINISHED' not in bpy.ops.figden.library_save():
                s.motion=old
                raise ValueError('Persistent save failed')
            self.report({'INFO'},'Learned motion saved; source video not copied')
            return {'FINISHED'}
        except Exception as exc:
            if action: bpy.data.actions.remove(action)
            self.report({'ERROR'},str(exc))
            return {'CANCELLED'}

class FIGDEN_OT_video_direct(bpy.types.Operator):
    bl_idname='figden.video_direct'
    bl_label='Learn Dancing Video'
    filepath:bpy.props.StringProperty(subtype='FILE_PATH')
    filter_glob:bpy.props.StringProperty(default='*.mp4;*.mov;*.avi;*.mkv',options={'HIDDEN'})
    def invoke(self,context,event):
        context.window_manager.fileselect_add(self)
        return {'RUNNING_MODAL'}
    def execute(self,context):
        try:
            rig_for(context)
            s=context.scene.figden_settings
            python=Path(bpy.path.abspath(s.video_python)).expanduser()
            video=Path(self.filepath)
            if not python.is_file() or not video.is_file():
                raise ValueError('Select external Python executable and existing video')
            worker=Path(__file__).with_name('video_extract_worker.py')
            with tempfile.TemporaryDirectory(prefix='figden_pose_') as temp:
                output=Path(temp)/'pose.json'
                result=subprocess.run([str(python),str(worker),str(video),str(output)],capture_output=True,text=True,timeout=1800)
                if result.returncode:
                    raise ValueError('Pose extraction failed: '+result.stderr[-1500:])
                if 'FINISHED' not in bpy.ops.figden.video_learn(filepath=str(output)):
                    raise ValueError('Motion reconstruction failed')
            self.report({'INFO'},'Motion saved; temporary pose data removed')
            return {'FINISHED'}
        except Exception as exc:
            self.report({'ERROR'},str(exc))
            return {'CANCELLED'}

CLASSES=(FIGDEN_OT_video_learn,FIGDEN_OT_video_direct)
