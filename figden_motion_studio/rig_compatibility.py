"""FIGDEN sidebar controls for inspecting and overriding semantic mappings."""
import bpy
import json
from .advanced import rig_for
from .universal_rig import (resolve, family, BODY_REQUIRED, OVERRIDE, FK_STATE,
                            switch_fk, restore_ik, active_ik)

class FIGDEN_OT_detect_rig_mapping(bpy.types.Operator):
    bl_idname='figden.detect_rig_mapping'
    bl_label='Detect Rig Mapping'
    def execute(self,context):
        try:
            rig=rig_for(context)
            mapping=resolve(rig)
            context.scene.figden_settings.rig_mapping_json=json.dumps(mapping,sort_keys=True)
            missing=[n for n in BODY_REQUIRED if n not in mapping]
            lines=[f'{family(rig,mapping)} — {len(mapping)} mapped roles',
                   'Missing body roles: '+(', '.join(missing) or 'none'),
                   'Active IK: '+str(len(active_ik(rig)))]
            lines.extend(f'{k}: {v}' for k,v in sorted(mapping.items()))
            report=bpy.data.texts.new('FIGDEN Rig Mapping')
            report.write('\n'.join(lines))
            context.scene.figden_settings.rig_result=lines[0]+(' — incomplete body' if missing else ' — body mapped')
            self.report({'WARNING'} if missing else {'INFO'},lines[0]+'; see '+report.name)
            return {'FINISHED'}
        except Exception as exc:
            self.report({'ERROR'},str(exc)); return {'CANCELLED'}

class FIGDEN_OT_save_rig_mapping(bpy.types.Operator):
    bl_idname='figden.save_rig_mapping'
    bl_label='Save Mapping to Selected Rig'
    bl_options={'REGISTER','UNDO'}
    def execute(self,context):
        try:
            rig=rig_for(context)
            custom=json.loads(context.scene.figden_settings.rig_mapping_json)
            mapping=resolve(rig,custom)
            rig[OVERRIDE]=json.dumps(custom)
            self.report({'INFO'},f'{len(mapping)} mapped roles; saved on rig')
            return {'FINISHED'}
        except Exception as exc:
            self.report({'ERROR'},str(exc)); return {'CANCELLED'}

class FIGDEN_OT_switch_fk(bpy.types.Operator):
    bl_idname='figden.switch_fk'
    bl_label='Switch to FK for Motion'
    bl_options={'REGISTER','UNDO'}
    def execute(self,context):
        try:
            count=switch_fk(rig_for(context))
            self.report({'INFO'},f'{count} IK constraints muted; restore after FK playback')
            return {'FINISHED'}
        except Exception as exc:
            self.report({'ERROR'},str(exc)); return {'CANCELLED'}

class FIGDEN_OT_restore_ik(bpy.types.Operator):
    bl_idname='figden.restore_ik'
    bl_label='Restore Original IK'
    bl_options={'REGISTER','UNDO'}
    def execute(self,context):
        try:
            count,missing=restore_ik(rig_for(context))
            self.report({'WARNING'} if missing else {'INFO'},f'{count} restored; {len(missing)} missing')
            return {'FINISHED'}
        except Exception as exc:
            self.report({'ERROR'},str(exc)); return {'CANCELLED'}

class FIGDEN_PT_universal_rig(bpy.types.Panel):
    bl_label='Universal Rig Compatibility'
    bl_idname='FIGDEN_PT_universal_rig'
    bl_space_type='VIEW_3D'
    bl_region_type='UI'
    bl_category='FIGDEN'
    def draw(self,context):
        l=self.layout
        s=context.scene.figden_settings
        try:
            rig=rig_for(context)
            mapping=resolve(rig)
            l.label(text=f'{family(rig,mapping)}: {len(mapping)} mapped roles')
            missing=[n for n in BODY_REQUIRED if n not in mapping]
            if missing: l.label(text=f'{len(missing)} unmapped body roles',icon='ERROR')
            if FK_STATE in rig: l.label(text='Original IK muted for FK playback')
            elif active_ik(rig): l.label(text='Active IK: switch to FK before generation',icon='INFO')
        except Exception:
            l.label(text='Select a humanoid armature')
        l.operator('figden.detect_rig_mapping')
        l.prop(s,'rig_mapping_json')
        l.operator('figden.save_rig_mapping')
        l.operator('figden.switch_fk')
        l.operator('figden.restore_ik')

CLASSES=(FIGDEN_OT_detect_rig_mapping,FIGDEN_OT_save_rig_mapping,FIGDEN_OT_switch_fk,
         FIGDEN_OT_restore_ik,FIGDEN_PT_universal_rig)
