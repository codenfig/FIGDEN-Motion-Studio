"""Experimental locomotion and external cue workflows."""
import bpy
import math
import json
import os
import subprocess
import tempfile
from mathutils import Vector
from .release_tools import rig_for
from .facial import timed_cues, curves_action
from .audio import envelope, estimate_bpm
from .procedural import PRESETS, MOTION_ITEMS
from .universal_rig import resolve, ik_tip

class FIGDEN_OT_poles(bpy.types.Operator):
    bl_idname='figden.calibrate_poles'
    bl_label='Create Rest-Pose IK Pole Targets'
    bl_options={'REGISTER','UNDO'}
    def execute(self,context):
        created=[]
        try:
            rig=rig_for(context)
            plans=[]
            for side in ('L','R'):
                for upper,lower in (('upperleg01','lowerleg01'),('upperarm01','lowerarm01')):
                    mapping=resolve(rig)
                    tip=ik_tip(rig,lower+'.'+side,mapping)
                    base=rig.pose.bones.get(mapping.get(upper+'.'+side,''))
                    if not tip or not base:
                        raise ValueError('Unmapped limb bones')
                    con=tip.constraints.get('FIGDEN IK')
                    if not con or con.type!='IK' or con.influence!=0 or con.pole_target:
                        raise ValueError('Create IK targets, set influence to zero and remove existing poles first')
                    chain=1
                    p=tip
                    while p!=base and p.parent:
                        p=p.parent
                        chain+=1
                    if p!=base:
                        raise ValueError('Unexpected limb hierarchy')
                    a=base.bone.head_local
                    z=tip.bone.tail_local
                    joint=rig.data.bones[mapping[lower+'.'+side]].head_local
                    axis=z-a
                    if axis.length<1e-6:
                        raise ValueError('Degenerate limb')
                    bend=joint-a-axis*(joint-a).dot(axis)/axis.length_squared
                    if bend.length<1e-5:
                        bend=axis.cross(Vector((1,0,0)))
                        if bend.length<1e-5:
                            bend=axis.cross(Vector((0,1,0)))
                    pos=joint+bend.normalized()*axis.length*.6
                    plans.append((con,chain,rig.matrix_world@pos,tip.name))
            for con,chain,pos,name in plans:
                obj=bpy.data.objects.new('FIGDEN Pole '+name,None)
                created.append((obj,con,con.chain_count))
                context.collection.objects.link(obj)
                obj.location=pos
                obj.empty_display_type='SPHERE'
                obj.empty_display_size=.06
                con.chain_count=chain
                con.pole_target=obj
            self.report({'INFO'},'Four poles created; adjust pole angles before enabling IK')
            return {'FINISHED'}
        except Exception as exc:
            for obj,con,count in reversed(created):
                con.pole_target=None
                con.chain_count=count
                bpy.data.objects.remove(obj,do_unlink=True)
            self.report({'ERROR'},str(exc))
            return {'CANCELLED'}

class FIGDEN_OT_foot_lock(bpy.types.Operator):
    bl_idname='figden.lock_feet'
    bl_label='Lock Feet at Current Pose'
    bl_options={'REGISTER','UNDO'}
    def execute(self,context):
        try:
            rig=rig_for(context)
            plans=[]
            for side in ('L','R'):
                bone=ik_tip(rig,'lowerleg01.'+side)
                con=bone.constraints.get('FIGDEN IK') if bone else None
                if not con or con.type!='IK' or not con.target or not con.pole_target or con.influence!=0:
                    raise ValueError('Calibrate leg IK poles and set influence to zero first')
                if con.target.parent or con.target.animation_data or con.target.constraints:
                    raise ValueError('Use unanimated independent IK targets')
                plans.append((con,rig.matrix_world@bone.tail))
            for con,pos in plans:
                con.target.location=pos
                con.influence=1
            self.report({'INFO'},'Static ankle lock enabled; inspect knees and foot orientation')
            return {'FINISHED'}
        except Exception as exc:
            self.report({'ERROR'},str(exc))
            return {'CANCELLED'}

class FIGDEN_OT_recognize(bpy.types.Operator):
    bl_idname='figden.recognize_mouth'
    bl_label='Analyze Speech with Rhubarb'
    def execute(self,context):
        s=context.scene.figden_settings
        try:
            exe=bpy.path.abspath(s.rhubarb_path)
            audio=bpy.path.abspath(s.audio_path)
            if not os.path.isfile(exe) or not os.access(exe,os.X_OK) or not os.path.isfile(audio):
                raise ValueError('Select installed Rhubarb executable and audio file')
            with tempfile.TemporaryDirectory() as tmp:
                output=os.path.join(tmp,'cues.json')
                args=[exe,'-f','json','-o',output]
                if s.lip_transcript:
                    transcript=bpy.path.abspath(s.lip_transcript)
                    if not os.path.isfile(transcript):
                        raise ValueError('Transcript file not found')
                    args.extend(['-d',transcript])
                proc=subprocess.run(args+[audio],capture_output=True,text=True,timeout=180)
                if proc.returncode:
                    raise ValueError(proc.stderr[-500:])
                with open(output,encoding='utf-8') as f:
                    raw=json.load(f)
                # Preserve native Rhubarb mouth cues and timing.
                data=raw
                fd,path=tempfile.mkstemp(prefix='figden_cues_',suffix='.json')
                with os.fdopen(fd,'w',encoding='utf-8') as f:
                    json.dump(data,f)
                try:
                    timed_cues(path)
                except Exception:
                    os.unlink(path)
                    raise
                s.phoneme_path=path
            self.report({'INFO'},'Native Rhubarb mouth cues generated; use timed lip-sync')
            return {'FINISHED'}
        except Exception as exc:
            self.report({'ERROR'},str(exc))
            return {'CANCELLED'}

class FIGDEN_OT_beat_markers(bpy.types.Operator):
    bl_idname='figden.beat_markers'
    bl_label='Estimate Beat Grid Markers'
    bl_options={'REGISTER','UNDO'}
    def execute(self,context):
        try:
            scene=context.scene
            s=scene.figden_settings
            values,dt=envelope(bpy.path.abspath(s.audio_path))
            bpm=estimate_bpm(values,dt)
            period=60/bpm
            onset=[0]+[max(0,b-a) for a,b in zip(values,values[1:])]
            bins=max(1,round(period/dt))
            phase=max(range(bins),key=lambda k:sum(onset[k::bins]))*dt
            fps=scene.render.fps/scene.render.fps_base
            origin=scene.frame_current
            frames=sorted({origin+round((phase+i*period)*fps) for i in range(min(10000,math.ceil(len(values)*dt/period))) if phase+i*period<len(values)*dt})
            for m in list(scene.timeline_markers):
                if m.name.startswith('FIGDEN Beat '):
                    scene.timeline_markers.remove(m)
            for i,f in enumerate(frames):
                scene.timeline_markers.new(f'FIGDEN Beat {i+1}',frame=f)
            s.bpm=bpm
            self.report({'INFO'},f'{len(frames)} estimated constant-tempo markers; verify phase')
            return {'FINISHED'}
        except Exception as exc:
            self.report({'ERROR'},str(exc))
            return {'CANCELLED'}

class FIGDEN_PT_pending(bpy.types.Panel):
    bl_label='Locomotion and Audio Calibration'
    bl_idname='FIGDEN_PT_pending'
    bl_space_type='VIEW_3D'
    bl_region_type='UI'
    bl_category='FIGDEN'
    def draw(self,context):
        s=context.scene.figden_settings
        col=self.layout.column()
        col.operator('figden.calibrate_poles')
        col.operator('figden.lock_feet')
        col.prop(s,'audio_path')
        col.prop(s,'rhubarb_path')
        col.prop(s,'lip_transcript')
        col.operator('figden.recognize_mouth')
        col.operator('figden.beat_markers')

CLASSES=(FIGDEN_OT_poles,FIGDEN_OT_foot_lock,FIGDEN_OT_recognize,FIGDEN_OT_beat_markers,FIGDEN_PT_pending)

