"""Additional production workflow tools for Blender 4.5."""
import bpy
from bpy.props import StringProperty, FloatProperty
from .sequence import generate_sequence
from .procedural import MOTION_ITEMS
from .rigging import find_armature

class FIGDEN_OT_custom_sequence(bpy.types.Operator):
    bl_idname = 'figden.custom_sequence'
    bl_label = 'Generate Custom Choreography'
    bl_options = {'REGISTER','UNDO'}
    def execute(self, context):
        s = context.scene.figden_settings
        rig = find_armature(s.character or context.active_object)
        try:
            if not rig:
                raise ValueError('Select a rig')
            clips = []
            for entry in s.choreography.split(','):
                parts = entry.strip().split(':')
                if len(parts) > 2:
                    raise ValueError('Use PRESET:seconds')
                clips.append((parts[0].upper(), float(parts[1]) if len(parts)==2 else s.duration))
            valid = {item[0] for item in MOTION_ITEMS}
            if any(p not in valid for p,d in clips):
                raise ValueError('Unknown preset ID')
            action = generate_sequence(context.scene, rig, clips, s.intensity, s.transition)
            s.motion = action.name
        except Exception as exc:
            self.report({'ERROR'}, str(exc))
            return {'CANCELLED'}
        return {'FINISHED'}

class FIGDEN_OT_beat_sequence(bpy.types.Operator):
    bl_idname = 'figden.beat_sequence'
    bl_label = 'Generate BPM Choreography'
    bl_options = {'REGISTER','UNDO'}
    def execute(self, context):
        s = context.scene.figden_settings
        rig = find_armature(s.character or context.active_object)
        try:
            if not rig:
                raise ValueError('Select a rig')
            ids = [x.strip().upper() for x in s.choreography.split(',')]
            valid = {item[0] for item in MOTION_ITEMS}
            if any(p not in valid for p in ids):
                raise ValueError('Enter comma-separated preset IDs without durations')
            duration = 60 / s.bpm * 4
            action = generate_sequence(context.scene, rig, [(p,duration) for p in ids], s.intensity, 0)
            s.motion = action.name
        except Exception as exc:
            self.report({'ERROR'}, str(exc))
            return {'CANCELLED'}
        return {'FINISHED'}

class FIGDEN_PT_production(bpy.types.Panel):
    bl_label = 'Choreography'
    bl_idname = 'FIGDEN_PT_production'
    bl_space_type = 'VIEW_3D'
    bl_region_type = 'UI'
    bl_category = 'FIGDEN'
    def draw(self, context):
        s = context.scene.figden_settings
        col = self.layout.column()
        col.prop(s,'choreography')
        col.prop(s,'transition')
        col.operator('figden.custom_sequence')
        col.prop(s,'bpm')
        col.operator('figden.beat_sequence')
        col.prop(s,'motion_search')
        matches = [item for item in MOTION_ITEMS if s.motion_search.lower() in (item[0]+' '+item[1]).lower()]
        col.label(text=f'{len(matches)} matching presets')
        for item in matches[:12]:
            col.label(text=item[0])

CLASSES = (FIGDEN_OT_custom_sequence, FIGDEN_OT_beat_sequence, FIGDEN_PT_production)
