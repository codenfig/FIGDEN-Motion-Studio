"""Manual IK targets and action-layer workflow for MPFB rigs."""
import bpy
from .rigging import find_armature
from .universal_rig import ik_tip, resolve

def rig_for(context):
    rig=find_armature(context.scene.figden_settings.character or context.active_object)
    if not rig:
        raise ValueError('Select a rig')
    return rig

class FIGDEN_OT_ik(bpy.types.Operator):
    bl_idname='figden.add_ik'
    bl_label='Create Limb IK Targets'
    bl_options={'REGISTER','UNDO'}
    def execute(self,context):
        try:
            rig=rig_for(context)
            mapping=resolve(rig)
            tips=[ik_tip(rig,n+'.'+side,mapping) for side in ('L','R') for n in ('lowerleg01','lowerarm01')]
            if any(b is None for b in tips):
                raise ValueError('Map all four lower limb roles before creating IK targets')
            if any(any(c.type=='IK' and c.name!='FIGDEN IK' for c in b.constraints) for b in tips):
                raise ValueError('Existing rig IK detected; do not create duplicate constraints')
            for bone in tips:
                n=bone.name
                if bone.constraints.get('FIGDEN IK'):
                    continue
                target=bpy.data.objects.new('FIGDEN IK '+rig.name+' '+n,None)
                context.collection.objects.link(target)
                target.empty_display_type='SPHERE'
                target.empty_display_size=.08
                target.location=rig.matrix_world @ bone.tail
                con=bone.constraints.new('IK')
                con.name='FIGDEN IK'
                con.target=target
                con.chain_count=2
                con.influence=0
            self.report({'INFO'},'Targets created with zero influence; calibrate before enabling')
        except Exception as exc:
            self.report({'ERROR'},str(exc))
            return {'CANCELLED'}
        return {'FINISHED'}

class FIGDEN_OT_ik_toggle(bpy.types.Operator):
    bl_idname='figden.ik_influence'
    bl_label='Set FIGDEN IK Influence'
    bl_options={'REGISTER','UNDO'}
    def execute(self,context):
        try:
            rig=rig_for(context)
            for bone in rig.pose.bones:
                con=bone.constraints.get('FIGDEN IK')
                if con and con.type=='IK':
                    con.influence=context.scene.figden_settings.ik_influence
        except Exception as exc:
            self.report({'ERROR'},str(exc))
            return {'CANCELLED'}
        return {'FINISHED'}

class FIGDEN_OT_layer(bpy.types.Operator):
    bl_idname='figden.layer_action'
    bl_label='Add Selected Action as NLA Layer'
    bl_options={'REGISTER','UNDO'}
    def execute(self,context):
        try:
            rig=rig_for(context)
            s=context.scene.figden_settings
            action=bpy.data.actions.get(s.motion)
            if not action or len(action.slots)!=1 or action.slots[0].target_id_type!='OBJECT':
                raise ValueError('Select a single-object-slot action')
            ad=rig.animation_data_create()
            if ad.use_tweak_mode:
                raise ValueError('Exit NLA tweak mode')
            track=ad.nla_tracks.new()
            try:
                strip=track.strips.new(action.name,context.scene.frame_current,action)
                strip.action_slot=action.slots[0]
                strip.blend_type='COMBINE'
                strip.influence=s.layer_weight
                strip.use_animated_influence=True
                strip.keyframe_insert(data_path='influence',frame=context.scene.frame_current)
            except Exception:
                ad.nla_tracks.remove(track)
                raise
            self.report({'INFO'},'NLA layer created; active action may override it')
        except Exception as exc:
            self.report({'ERROR'},str(exc))
            return {'CANCELLED'}
        return {'FINISHED'}

class FIGDEN_PT_advanced(bpy.types.Panel):
    bl_label='IK and Animation Layers'
    bl_idname='FIGDEN_PT_advanced'
    bl_space_type='VIEW_3D'
    bl_region_type='UI'
    bl_category='FIGDEN'
    def draw(self,context):
        s=context.scene.figden_settings
        col=self.layout.column()
        col.operator('figden.add_ik')
        col.prop(s,'ik_influence')
        col.operator('figden.ik_influence')
        col.prop_search(s,'motion',bpy.data,'actions')
        col.prop(s,'layer_weight')
        col.operator('figden.layer_action')

CLASSES=(FIGDEN_OT_ik,FIGDEN_OT_ik_toggle,FIGDEN_OT_layer,FIGDEN_PT_advanced)

