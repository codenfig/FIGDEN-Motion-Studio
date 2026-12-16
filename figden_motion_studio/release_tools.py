"""Release candidate tools: explicit root travel, library, diagnostics and cue import."""
import bpy
import json
import math
from mathutils import Vector
from .rigging import find_armature
from .facial import curves_action, timed_cues
from .procedural import MOTION_ITEMS
from .audio import envelope, estimate_bpm
from .sequence import generate_sequence
from .universal_rig import travel_bone, resolve, family, BODY_REQUIRED, require_fk

def rig_for(context):
    rig=find_armature(context.scene.figden_settings.character or context.active_object)
    if not rig or rig.data.pose_position!='POSE':
        raise ValueError('Select a rig in Pose Position')
    return rig

class FIGDEN_OT_root_motion(bpy.types.Operator):
    bl_idname='figden.root_motion'
    bl_label='Create Skeletal Root Travel Action'
    bl_options={'REGISTER','UNDO'}
    def execute(self,context):
        try:
            s=context.scene.figden_settings
            rig=rig_for(context)
            bone=travel_bone(rig)
            if not bone or bone.parent or bone.bone.use_connect:
                raise ValueError('Requires an unconstrained top-level root bone')
            require_fk(rig,[bone])
            start=context.scene.frame_current
            end=start+max(1,round(s.duration*context.scene.render.fps/context.scene.render.fps_base))
            delta=bone.bone.matrix_local.to_3x3().inverted() @ Vector((0,s.travel_distance,0))
            tracks={(bone.path_from_id('location'),i):{start:0.,end:v} for i,v in enumerate(delta)}
            action=curves_action(rig,'FIGDEN Root Travel',tracks,'OBJECT')
            s.motion=action.name
            self.report({'INFO'},'Root travel Action created; layer with body animation')
            return {'FINISHED'}
        except Exception as exc:
            self.report({'ERROR'},str(exc))
            return {'CANCELLED'}

class FIGDEN_OT_audio_choreography(bpy.types.Operator):
    bl_idname='figden.audio_choreography'
    bl_label='Generate Estimated Tempo Choreography'
    bl_options={'REGISTER','UNDO'}
    def execute(self,context):
        try:
            s=context.scene.figden_settings
            rig=rig_for(context)
            values,dt=envelope(bpy.path.abspath(s.audio_path))
            bpm=estimate_bpm(values,dt)
            ids=[x.strip().upper() for x in s.choreography.split(',')]
            valid={x[0] for x in MOTION_ITEMS}
            if not ids or any(x not in valid for x in ids):
                raise ValueError('Enter comma-separated preset IDs')
            if rig.animation_data and rig.animation_data.action:
                raise ValueError('Stash active Action first')
            seconds=240/bpm
            count=min(500,int(len(values)*dt/seconds))
            if count<1:
                raise ValueError('Audio shorter than one estimated bar')
            action=generate_sequence(context.scene,rig,[(ids[i%len(ids)],seconds) for i in range(count)],s.intensity,0)
            s.bpm=bpm
            s.motion=action.name
            self.report({'INFO'},'Estimated tempo sequence; beat phase and drift require review')
            return {'FINISHED'}
        except Exception as exc:
            self.report({'ERROR'},str(exc))
            return {'CANCELLED'}

class FIGDEN_OT_favorite(bpy.types.Operator):
    bl_idname='figden.toggle_favorite'
    bl_label='Toggle Preset Favorite'
    bl_options={'REGISTER','UNDO'}
    def execute(self,context):
        s=context.scene.figden_settings
        ids=set(filter(None,s.favorites.split(',')))
        ids.symmetric_difference_update({s.preset})
        s.favorites=','.join(sorted(ids))
        return {'FINISHED'}

class FIGDEN_OT_append_clip(bpy.types.Operator):
    bl_idname='figden.append_clip'
    bl_label='Append Preset to Choreography'
    bl_options={'REGISTER','UNDO'}
    def execute(self,context):
        s=context.scene.figden_settings
        entry=f'{s.preset}:{s.duration:.3f}'
        s.choreography=','.join(filter(None,(s.choreography.strip(),entry)))
        return {'FINISHED'}

class FIGDEN_OT_choose_preset(bpy.types.Operator):
    bl_idname='figden.choose_preset'
    bl_label='Select Motion Preset'
    preset:bpy.props.StringProperty()
    def execute(self,context):
        if self.preset not in {x[0] for x in MOTION_ITEMS}:
            return {'CANCELLED'}
        context.scene.figden_settings.preset=self.preset
        return {'FINISHED'}

class FIGDEN_OT_diagnostics(bpy.types.Operator):
    bl_idname='figden.diagnostics'
    bl_label='Run Release Diagnostics'
    def execute(self,context):
        from . import CLASSES, bl_info
        s=context.scene.figden_settings
        lines=[str(bl_info['version']),str(bpy.app.version),f'Presets: {len(MOTION_ITEMS)}']
        failures=0
        for cls in CLASSES:
            if issubclass(cls,bpy.types.Operator):
                try:
                    category,name=cls.bl_idname.split('.')
                    getattr(getattr(bpy.ops,category),name).get_rna_type()
                except Exception as exc:
                    failures+=1
                    lines.append(f'FAIL {cls.bl_idname}: {exc}')
        lines.append(f'Registration failures: {failures}')
        try:
            rig=rig_for(context)
            lines.append(f'Rig: {rig.name}; bones: {len(rig.pose.bones)}')
            mapping=resolve(rig)
            lines.append(f'Rig family: {family(rig,mapping)}; mapped roles: {len(mapping)}')
            lines.append('Unmapped body roles: '+(', '.join(n for n in BODY_REQUIRED if n not in mapping) or 'none'))
            lines.append(f'Active NLA tracks: {sum(not t.mute for t in rig.animation_data.nla_tracks) if rig.animation_data else 0}')
        except Exception as exc:
            lines.append(str(exc))
        text=bpy.data.texts.new('FIGDEN Diagnostics')
        text.write('\n'.join(lines))
        print('\n'.join(lines))
        self.report({'INFO'},'Diagnostics written to '+text.name)
        return {'FINISHED'}

class FIGDEN_PT_release(bpy.types.Panel):
    bl_label='Motion Library and Release Tools'
    bl_idname='FIGDEN_PT_release'
    bl_space_type='VIEW_3D'
    bl_region_type='UI'
    bl_category='FIGDEN'
    def draw(self,context):
        s=context.scene.figden_settings
        col=self.layout.column()
        col.prop(s,'motion_search')
        col.prop(s,'favorites_only')
        ids=set(s.favorites.split(','))
        matches=[x for x in MOTION_ITEMS if s.motion_search.lower() in (x[0]+' '+x[1]).lower() and (not s.favorites_only or x[0] in ids)]
        col.label(text=f'{len(matches)} matches (first 20 shown)')
        for x in matches[:20]:
            col.operator('figden.choose_preset',text=x[1]).preset=x[0]
        col.prop(s,'preset')
        col.operator('figden.toggle_favorite')
        col.operator('figden.append_clip')
        col.prop(s,'travel_distance')
        col.operator('figden.root_motion')
        col.operator('figden.audio_choreography')
        col.operator('figden.diagnostics')

CLASSES=(FIGDEN_OT_root_motion,FIGDEN_OT_audio_choreography,FIGDEN_OT_favorite,FIGDEN_OT_append_clip,FIGDEN_OT_choose_preset,FIGDEN_OT_diagnostics,FIGDEN_PT_release)

