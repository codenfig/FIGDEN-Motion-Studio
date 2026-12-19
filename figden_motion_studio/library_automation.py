"""Automation for local motion acquisition and correction."""
import bpy
import math
from pathlib import Path
from .advanced import rig_for
from .universal_rig import ik_tip
from .library import entries
from .mocap import clips_for
from bpy_extras.anim_utils import action_get_channelbag_for_slot

class FIGDEN_OT_classify_motion(bpy.types.Operator):
    bl_idname='figden.classify_motion'
    bl_label='Suggest Dance Category from Examples'
    def execute(self,context):
        try:
            s=context.scene.figden_settings
            action,slot,_,_=clips_for(rig_for(context),[s.motion])[0]
            fps=context.scene.render.fps/context.scene.render.fps_base
            rates=[]
            for curve in action_get_channelbag_for_slot(action,slot).fcurves:
                if 'rotation_' not in curve.data_path: continue
                keys=curve.keyframe_points
                for a,b in zip(keys,keys[1:]):
                    if b.co.x>a.co.x: rates.append(abs(b.co.y-a.co.y)*fps/(b.co.x-a.co.x))
            energy=min(1,sum(rates)/max(1,len(rates))/3)
            candidates=[m for m in entries() if 'energy' in m and m['name']!=action.name]
            if not candidates: raise ValueError('Save labelled examples first')
            nearest=sorted(candidates,key=lambda m:abs(m['energy']-energy)+.3*abs(math.log(m['bpm']/s.library_bpm)))[:3]
            scores={}
            for m in nearest:
                scores[m['category']]=scores.get(m['category'],0)+1/(.05+abs(m['energy']-energy)+.3*abs(math.log(m['bpm']/s.library_bpm)))
            s.library_category=max(scores,key=scores.get)
            self.report({'INFO'},'Suggested category: '+s.library_category+'; review manually')
            return {'FINISHED'}
        except Exception as exc:
            self.report({'ERROR'},str(exc))
            return {'CANCELLED'}

class FIGDEN_OT_batch_fbx(bpy.types.Operator):
    bl_idname='figden.batch_fbx'
    bl_label='Learn Multiple Mixamo FBX Files'
    directory:bpy.props.StringProperty(subtype='DIR_PATH')
    files:bpy.props.CollectionProperty(type=bpy.types.OperatorFileListElement)
    filter_glob:bpy.props.StringProperty(default='*.fbx',options={'HIDDEN'})
    def invoke(self,context,event):
        context.window_manager.fileselect_add(self)
        return {'RUNNING_MODAL'}
    def execute(self,context):
        from . import _legacy_anatomical_guard
        if _legacy_anatomical_guard(context,self):
            return {'CANCELLED'}
        s=context.scene.figden_settings
        scene=context.scene
        old=(s.retarget_source,s.retarget_mapping,scene.frame_start,scene.frame_end,scene.frame_current,scene.frame_subframe)
        selected=list(context.selected_objects)
        active=context.view_layer.objects.active
        done=0
        failed=0
        try:
            rig=rig_for(context)
            if context.mode!='OBJECT' or not 1<=len(self.files)<=100: raise ValueError('Object Mode; select 1 to 100 FBX files')
            s.character=rig
            for file in self.files:
                before=set(bpy.data.objects)
                try:
                    path=Path(self.directory)/file.name
                    if path.suffix.lower()!='.fbx': raise ValueError('Expected FBX')
                    bpy.ops.import_scene.fbx(filepath=str(path))
                    sources=[o for o in bpy.data.objects if o not in before and o.type=='ARMATURE' and o.animation_data and o.animation_data.action]
                    if len(sources)!=1: raise ValueError('Expected one animated source armature')
                    source=sources[0]
                    s.retarget_source=source
                    lo,hi=source.animation_data.action.frame_range
                    scene.frame_start=math.floor(lo)
                    scene.frame_end=math.ceil(hi)
                    for op in (bpy.ops.figden.map_mixamo,bpy.ops.figden.retarget_motion,bpy.ops.figden.library_save):
                        if 'FINISHED' not in op(): raise ValueError('Acquisition failed')
                    done+=1
                except Exception as exc:
                    failed+=1
                    print('FIGDEN FBX batch:',str(exc))
                finally:
                    s.retarget_source=None
                    for obj in list(bpy.data.objects):
                        if obj not in before: bpy.data.objects.remove(obj,do_unlink=True)
            self.report({'INFO'} if not failed else {'WARNING'},f'Saved {done}; failed {failed}')
            return {'FINISHED'} if done else {'CANCELLED'}
        except Exception as exc:
            self.report({'ERROR'},str(exc))
            return {'CANCELLED'}
        finally:
            s.retarget_source,s.retarget_mapping,scene.frame_start,scene.frame_end,frame,sub=old
            scene.frame_set(frame,subframe=sub)
            for obj in context.selected_objects: obj.select_set(False)
            for obj in selected:
                if obj.name in context.view_layer.objects: obj.select_set(True)
            context.view_layer.objects.active=active

class FIGDEN_OT_correct_learned_feet(bpy.types.Operator):
    bl_idname='figden.correct_learned_feet'
    bl_label='Correct Learned Dance Foot Contact'
    def execute(self,context):
        from . import _legacy_anatomical_guard
        if _legacy_anatomical_guard(context,self):
            return {'CANCELLED'}
        try:
            rig=rig_for(context)
            for side in ('L','R'):
                bone=ik_tip(rig,'lowerleg01.'+side)
                con=bone.constraints.get('FIGDEN IK') if bone else None
                if not con or not con.pole_target or con.influence!=0:
                    raise ValueError('Set up calibrated FIGDEN IK poles with zero influence first')
            return bpy.ops.figden.dynamic_foot_lock()
        except Exception as exc:
            self.report({'ERROR'},str(exc))
            return {'CANCELLED'}

CLASSES=(FIGDEN_OT_classify_motion,FIGDEN_OT_batch_fbx,FIGDEN_OT_correct_learned_feet)

