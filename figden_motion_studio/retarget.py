"""Rotation-only retargeting with explicit mapping and evaluated source sampling."""
import bpy
import json
import math
from .release_tools import rig_for
from .facial import curves_action

def pair(context):
    target=rig_for(context)
    source=context.scene.figden_settings.retarget_source
    if not source or source.type!='ARMATURE' or source==target or source.name not in context.view_layer.objects:
        raise ValueError('Select a distinct source armature in this view layer')
    return source,target

class FIGDEN_OT_map_bones(bpy.types.Operator):
    bl_idname='figden.map_retarget_bones'
    bl_label='Map Identical Bone Names'
    bl_options={'REGISTER','UNDO'}
    def execute(self,context):
        try:
            source,target=pair(context)
            mapping={b.name:b.name for b in target.pose.bones if b.name in source.pose.bones}
            if not mapping:
                raise ValueError('No identical names; enter mapping JSON manually')
            context.scene.figden_settings.retarget_mapping=json.dumps(mapping)
            self.report({'INFO'},f'Mapped {len(mapping)} identical names')
            return {'FINISHED'}
        except Exception as exc:
            self.report({'ERROR'},str(exc))
            return {'CANCELLED'}

class FIGDEN_OT_retarget(bpy.types.Operator):
    bl_idname='figden.retarget_motion'
    bl_label='Bake Mapped Bone Rotations'
    bl_options={'REGISTER','UNDO'}
    def execute(self,context):
        scene=context.scene
        s=scene.figden_settings
        old_frame=scene.frame_current
        old_sub=scene.frame_subframe
        try:
            source,target=pair(context)
            mapping=json.loads(s.retarget_mapping)
            if not isinstance(mapping,dict) or not mapping or any(not isinstance(v,str) for v in mapping.values()):
                raise ValueError('Provide JSON mapping: target bone to source bone')
            if len(set(mapping.values()))!=len(mapping):
                raise ValueError('Source bone names must be unique')
            if scene.frame_end-scene.frame_start>10000:
                raise ValueError('Limit bake range to 10001 frames')
            plans=[]
            for tn,sn in mapping.items():
                tb=target.pose.bones.get(tn)
                sb=source.pose.bones.get(sn)
                if not tb or not sb or tb.constraints or tb.rotation_mode=='AXIS_ANGLE':
                    raise ValueError('Unsupported or missing mapped bone: '+tn)
                # Transfer local rest-relative rotations in a common armature coordinate convention.
                basis=tb.bone.matrix_local.to_quaternion().inverted() @ sb.bone.matrix_local.to_quaternion()
                prop='rotation_quaternion' if tb.rotation_mode=='QUATERNION' else 'rotation_euler'
                plans.append((sn,basis,tb.rotation_mode,tb.path_from_id(prop)))
            tracks={}
            previous={}
            for frame in range(scene.frame_start,scene.frame_end+1):
                scene.frame_set(frame)
                evaluated=source.evaluated_get(context.evaluated_depsgraph_get())
                for sn,basis,mode,path in plans:
                    bone=evaluated.pose.bones[sn]
                    parent=bone.parent
                    local=bone.bone.convert_local_to_pose(bone.matrix,bone.bone.matrix_local, parent_matrix=parent.matrix,parent_matrix_local=parent.bone.matrix_local,invert=True) if parent else bone.bone.convert_local_to_pose(bone.matrix,bone.bone.matrix_local,invert=True)
                    q=basis @ local.to_quaternion() @ basis.inverted()
                    if mode=='QUATERNION':
                        if path in previous and q.dot(previous[path])<0:
                            q.negate()
                        values=q
                    else:
                        values=q.to_euler(mode,previous[path]) if path in previous else q.to_euler(mode)
                    previous[path]=values.copy()
                    for i,v in enumerate(values):
                        tracks.setdefault((path,i),{})[frame]=v
            action=curves_action(target,'FIGDEN Retargeted Rotations',tracks,'OBJECT')
            s.motion=action.name
            self.report({'INFO'},f'Baked {len(plans)} mapped bones; apply Action after review')
            return {'FINISHED'}
        except Exception as exc:
            self.report({'ERROR'},str(exc))
            return {'CANCELLED'}
        finally:
            scene.frame_set(old_frame,subframe=old_sub)

class FIGDEN_PT_retarget(bpy.types.Panel):
    bl_label='Motion Retargeting'
    bl_idname='FIGDEN_PT_retarget'
    bl_space_type='VIEW_3D'
    bl_region_type='UI'
    bl_category='FIGDEN'
    def draw(self,context):
        s=context.scene.figden_settings
        col=self.layout.column()
        col.prop(s,'retarget_source')
        col.prop(s,'character',text='Target')
        col.operator('figden.map_retarget_bones')
        col.prop(s,'retarget_mapping')
        col.label(text='Bake uses scene frame range')
        col.operator('figden.retarget_motion')
        col.prop_search(s,'motion',bpy.data,'actions')
        col.operator('figden.apply_action')

CLASSES=(FIGDEN_OT_map_bones,FIGDEN_OT_retarget,FIGDEN_PT_retarget)
