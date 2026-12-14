"""Rotation-only retargeting with explicit mapping and evaluated source sampling."""
import bpy
import json
import math
import re
from mathutils import Quaternion, Vector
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

def normalized(name):
    return re.sub(r'[^a-z0-9]','',name.split(':')[-1].lower())

def mixamo_mapping(source,target):
    aliases={'root':'Hips','spine05':'Spine','spine03':'Spine1','spine01':'Spine2','neck01':'Neck','head':'Head'}
    for side,prefix in [('L','Left'),('R','Right')]:
        for native,external in [('clavicle','Shoulder'),('upperarm01','Arm'),('lowerarm01','ForeArm'),('wrist','Hand'),('upperleg01','UpLeg'),('lowerleg01','Leg'),('foot','Foot'),('toe1-1','ToeBase')]:
            aliases[native+'.'+side]=prefix+external
        for i,finger in enumerate(('Thumb','Index','Middle','Ring','Pinky'),1):
            for j in (1,2,3):
                aliases[f'finger{i}-{j}.{side}']=f'{prefix}Hand{finger}{j}'
    lookup={}
    for bone in source.pose.bones:
        key=normalized(bone.name)
        if key.startswith('mixamorig'): key=key[9:]
        lookup.setdefault(key,[]).append(bone.name)
    result={}
    for tn,sn in aliases.items():
        candidates=lookup.get(normalized(sn),[])
        if tn in target.pose.bones and len(candidates)==1:
            result[tn]=candidates[0]
    return result

class FIGDEN_OT_map_mixamo(bpy.types.Operator):
    bl_idname='figden.map_mixamo'
    bl_label='Auto Map Mixamo to MPFB'
    bl_options={'REGISTER','UNDO'}
    def execute(self,context):
        try:
            source,target=pair(context)
            mapping=mixamo_mapping(source,target)
            required={'root','head','upperleg01.L','upperleg01.R','lowerleg01.L','lowerleg01.R','upperarm01.L','upperarm01.R','lowerarm01.L','lowerarm01.R'}
            if not required.issubset(mapping):
                raise ValueError('Missing core Mixamo bones: '+', '.join(sorted(required-set(mapping))))
            context.scene.figden_settings.retarget_mapping=json.dumps(mapping)
            self.report({'INFO'},f'Mapped {len(mapping)} bones; review before baking')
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
                if not tb or not sb or any(not c.mute and c.influence>0 for c in tb.constraints) or tb.rotation_mode=='AXIS_ANGLE':
                    raise ValueError('Unsupported or missing mapped bone: '+tn)
                # Transfer local rest-relative rotations in a common armature coordinate convention.
                basis=(target.matrix_world @ tb.bone.matrix_local).to_quaternion().inverted() @ (source.matrix_world @ sb.bone.matrix_local).to_quaternion()
                prop='rotation_quaternion' if tb.rotation_mode=='QUATERNION' else 'rotation_euler'
                plans.append((sn,basis,tb.rotation_mode,tb.path_from_id(prop)))
            tracks={}
            previous={}
            root_source=mapping.get('root') if s.retarget_translation else None
            if s.retarget_translation and not root_source:
                raise ValueError('Map target root to source hips first')
            if root_source:
                root=target.pose.bones['root']
                if root.parent:
                    raise ValueError('Target root must be parentless')
                def height(r):
                    z=[(r.matrix_world @ b.head_local).z for b in r.data.bones]
                    return max(z)-min(z)
                ratio=height(target)/max(height(source),1e-6)
                origin=None
                root_path=root.path_from_id('location')
                inverse=(target.matrix_world @ root.bone.matrix_local).to_3x3().inverted()

            for frame in range(scene.frame_start,scene.frame_end+1):
                scene.frame_set(frame)
                evaluated=source.evaluated_get(context.evaluated_depsgraph_get())
                if root_source:
                    pos=evaluated.matrix_world @ evaluated.pose.bones[root_source].head
                    if origin is None: origin=pos.copy()
                    delta=inverse @ ((pos-origin)*ratio*s.retarget_travel_scale)
                    for i,v in enumerate(delta):
                        tracks.setdefault((root_path,i),{})[frame]=v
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
        col.operator('figden.map_mixamo')
        col.prop(s,'retarget_mapping')
        col.prop(s,'retarget_translation')
        if s.retarget_translation:
            col.prop(s,'retarget_travel_scale')
        col.label(text='Bake uses scene frame range')
        col.operator('figden.retarget_motion')
        col.prop_search(s,'motion',bpy.data,'actions')
        col.operator('figden.apply_action')

CLASSES=(FIGDEN_OT_map_bones,FIGDEN_OT_map_mixamo,FIGDEN_OT_retarget,FIGDEN_PT_retarget)
