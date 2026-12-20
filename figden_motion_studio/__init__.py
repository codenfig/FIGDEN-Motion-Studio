"""FIGDEN Motion Studio, Blender 4.5+ add-on."""
bl_info = {
    'name':'FIGDEN Motion Studio Pro',
    'author':'Michael Baltazar Chambi',
    'version':(1,0,0),
    'warning':'Pro V4.8.8 internal candidate — testing only',
    'blender':(4,5,0),
    'location':'3D View > Sidebar > FIGDEN',
    'description':'Character animation, choreography and music video production',
    'category':'Animation',
}
RELEASE_VERSION = '4.8.8-rc.1'
import bpy
from bpy.props import PointerProperty, StringProperty, FloatProperty, BoolProperty, EnumProperty
from bpy.types import Operator, Panel, PropertyGroup
from .rigging import detect_character, find_armature, create_basic_rig, attach_meshes
from .motions import list_actions, assign_action, add_pose_keyframes

from .procedural import head_turn, generate_motion, MOTION_ITEMS

from .sequence import all_motions, generate_sequence

from .production import CLASSES as PRODUCTION_CLASSES

from .stage import CLASSES as STAGE_CLASSES

from .audio import CLASSES as AUDIO_CLASSES

from .advanced import CLASSES as ADVANCED_CLASSES

from .facial import CLASSES as FACIAL_CLASSES, EXPRESSIONS

from .performance import CLASSES as PERFORMANCE_CLASSES

from .release_tools import CLASSES as RELEASE_CLASSES

from .calibration import CLASSES as CALIBRATION_CLASSES
from .locomotion import CLASSES as LOCOMOTION_CLASSES
from .beat import CLASSES as BEAT_CLASSES
from .dance import CLASSES as DANCE_CLASSES, STYLES
from .mocap import CLASSES as MOCAP_CLASSES
from .delivery import CLASSES as DELIVERY_CLASSES
from .studio import CLASSES as STUDIO_CLASSES
from .editor import CLASSES as EDITOR_CLASSES, FIGDEN_Clip

from .retarget import CLASSES as RETARGET_CLASSES

from .creative import CLASSES as CREATIVE_CLASSES
from .library import CLASSES as LIBRARY_CLASSES
from .video_motion import CLASSES as VIDEO_CLASSES
from .motion_match import CLASSES as MATCH_CLASSES
from .library_automation import CLASSES as LEARNING_AUTO_CLASSES
from .library_backup import CLASSES as BACKUP_CLASSES
from .neural import CLASSES as NEURAL_CLASSES
from .autodance import CLASSES as AUTODANCE_CLASSES
from .rig_compatibility import CLASSES as RIG_COMPAT_CLASSES
from .director import CLASSES as DIRECTOR_CLASSES
from .expressive import CLASSES as EXPRESSIVE_CLASSES
from .contact_assist import CLASSES as CONTACT_ASSIST_CLASSES
from .webcam import CLASSES as WEBCAM_CLASSES
from .webcam_live import CLASSES as LIVE_CLASSES, stop_camera
from .formation import CLASSES as FORMATION_CLASSES
from .expressive_core import EMOTION_GESTURES

from .motion_path import CLASSES as NAVIGATION_CLASSES
from .pro_ui import CLASSES as PRO_CLASSES
from .pro_character import CLASSES as PRO_CHARACTER_CLASSES
from .pro_physics import CLASSES as PRO_PHYSICS_CLASSES

class FIGDEN_Settings(PropertyGroup):
    navigation_curve: PointerProperty(name='Walking path',type=bpy.types.Object,poll=lambda self,obj: obj.type=='CURVE')
    navigation_speed: FloatProperty(name='Speed (m/s)',default=1.4,min=.1,max=10)
    navigation_loops: bpy.props.IntProperty(name='Circuits',default=1,min=1,max=100)
    navigation_turn: BoolProperty(name='Face travel direction (+Y)',default=True)
    video_python: StringProperty(name='AI Python executable',subtype='FILE_PATH',default='~/Documents/Blenders/FIGDEN-Motion-Studio/video-learning-env/bin/python')
    library_category: StringProperty(name='Category',default='Dance')
    library_bpm: FloatProperty(name='Source BPM (manual)',default=120,min=30,max=300)
    library_search: StringProperty(name='Search motions',default='')
    studio_style: EnumProperty(name='Lighting style',items=[(x,x.title(),'') for x in ('STUDIO','CONCERT','CINEMATIC')],default='STUDIO')
    studio_width: FloatProperty(name='Platform width (character heights)',default=4,min=2,max=12)
    studio_floor: bpy.props.FloatVectorProperty(name='Floor color',subtype='COLOR',size=3,min=0,max=1,default=(.08,.08,.1))
    studio_background: bpy.props.FloatVectorProperty(name='Background color',subtype='COLOR',size=3,min=0,max=1,default=(.04,.06,.12))
    studio_power: FloatProperty(name='Light power multiplier',default=1,min=.1,max=5)
    studio_follow: BoolProperty(name='Follow character travel',default=True)
    studio_motion: EnumProperty(name='Camera motion',items=[(x,x.title(),'') for x in ('STATIC','ORBIT','DOLLY','PAN','ZOOM')],default='STATIC')
    studio_switch: BoolProperty(name='Automatic camera cuts',default=True)
    studio_shot_seconds: FloatProperty(name='Shot duration seconds',default=4,min=.5,max=60)
    studio_reactive: EnumProperty(name='Reactive lighting',items=[('OFF','Off',''),('BEAT','BPM pulse',''),('AUDIO','Audio amplitude','')],default='OFF')
    studio_fog: BoolProperty(name='Volumetric fog',default=False)
    studio_quality: EnumProperty(name='Render quality',items=[(x,x.title(),'') for x in ('DRAFT','STANDARD','CINEMATIC')],default='DRAFT')
    studio_intel: BoolProperty(name='Lightweight Intel Mac preview',default=True)
    retarget_source: PointerProperty(name='Source armature',type=bpy.types.Object)
    retarget_translation: BoolProperty(name='Transfer root travel',default=True)
    retarget_travel_scale: FloatProperty(name='Travel scale',default=1,min=0,max=4)
    retarget_mapping: StringProperty(name='Target to source mapping JSON',default='{}')
    rhubarb_path: StringProperty(name='Rhubarb executable',subtype='FILE_PATH')
    favorites: StringProperty(name='Favorite preset IDs',default='')
    favorites_only: BoolProperty(name='Favorites only',default=False)
    perf_lips: BoolProperty(name='Lip sync',default=False)
    perf_lip_weight: FloatProperty(name='Lip sync influence',default=0.8,min=0,max=1)
    perf_expression: BoolProperty(name='Expression',default=True)
    perf_expression_weight: FloatProperty(name='Expression influence',default=0.3,min=0,max=1)
    perf_blink: BoolProperty(name='Blink',default=True)
    perf_blink_weight: FloatProperty(name='Blink influence',default=1,min=0,max=1)
    perf_gaze: BoolProperty(name='Gaze',default=True)
    perf_gaze_weight: FloatProperty(name='Gaze influence',default=0.7,min=0,max=1)

    face_backend: EnumProperty(name='Facial backend',items=[('AUTO','Automatic','Prefer mapped shapes'),('BONES','MPFB Bones','Experimental bone offsets'),('SHAPES','Shape Keys','Use mapped targets')],default='AUTO')
    face_mesh: PointerProperty(name='Facial mesh',type=bpy.types.Object)
    face_mapping: StringProperty(name='Shape key mapping JSON',default='{"A":"A","B":"B","C":"C","D":"D","E":"E","F":"F","G":"G","H":"H","Smile":"Smile","Frown":"Frown","Surprise":"Surprise","Anger":"Anger","Sadness":"Sadness","Blink":"Blink"}')
    lip_jaw: FloatProperty(name='Jaw gain (signed)',default=1,min=-2,max=2)
    lip_upper: FloatProperty(name='Upper lip gain',default=1,min=-2,max=2)
    lip_lower: FloatProperty(name='Lower lip gain',default=1,min=-2,max=2)
    lip_width: FloatProperty(name='Lip corner gain',default=1,min=-2,max=2)
    lip_forward: FloatProperty(name='Lip protrusion gain',default=1,min=-2,max=2)
    lip_tongue: FloatProperty(name='Tongue gain',default=1,min=-2,max=2)
    lip_offset: FloatProperty(name='Lip timing offset (seconds)',default=0,min=-.5,max=.5)
    lip_smoothing: FloatProperty(name='Transition seconds',default=.025,min=0.001,max=.1)
    lip_preview: EnumProperty(name='Rhubarb shape',items=[(x,x,'Native Rhubarb mouth shape') for x in 'ABCDEFGHX'],default='A')
    lip_profile: StringProperty(name='Calibration JSON',subtype='FILE_PATH')
    lip_transcript: StringProperty(name='Dialogue text file',subtype='FILE_PATH')
    phoneme_path: StringProperty(name='Timed phoneme JSON',subtype='FILE_PATH')
    expression: EnumProperty(name='Expression',items=[(x,x,x) for x in EXPRESSIONS],default='Smile')
    blink_interval: FloatProperty(name='Blink interval',default=4,min=.2,max=30)
    gaze_yaw: FloatProperty(name='Gaze yaw degrees',default=15,min=-35,max=35)
    gaze_pitch: FloatProperty(name='Gaze pitch degrees',default=0,min=-25,max=25)
    foot_ground: FloatProperty(name='Ground Z',default=0)
    foot_height: FloatProperty(name='Contact height tolerance',default=.12,min=.001,max=2)
    foot_speed: FloatProperty(name='Contact speed (units/sec)',default=.25,min=.001,max=10)
    foot_min_frames: bpy.props.IntProperty(name='Minimum contact frames',default=3,min=2,max=120)
    ik_influence: FloatProperty(name='IK influence',default=0,min=0,max=1)
    layer_weight: FloatProperty(name='Layer influence',default=1,min=0,max=1)
    audio_path: StringProperty(name='Audio file (WAV or compressed via FFmpeg)',subtype='FILE_PATH')
    travel_distance: FloatProperty(name='Travel Y (units)',default=2,min=-100,max=100)
    choreography: StringProperty(name='Preset IDs',default='GROOVE,RAP,TWO_STEP')
    transition: FloatProperty(name='Transition seconds',default=.25,min=0,max=5)
    editor_clips: bpy.props.CollectionProperty(type=FIGDEN_Clip)
    editor_index: bpy.props.IntProperty(default=0,min=0)
    rig_mapping_json: StringProperty(name='Semantic mapping JSON',default='{}')
    autodance_foot_lock: BoolProperty(name='Correct planted feet (experimental)',default=False)
    autodance_auto_style: BoolProperty(name='Suggest style from tempo',default=False)
    autodance_source: EnumProperty(name='Dance source',items=[('AUTO','Automatic','Use matching learned motions when available'),('PROCEDURAL','Procedural','Generate rhythmic movement'),('LEARNED','Learned','Use selected library category')],default='AUTO')
    creative_source: EnumProperty(name='Animation source',items=[('DANCE','Dance','Procedural dance'),('CLIPS','Clips','Edited motion capture'),('EXISTING','Existing','Keep current animation')],default='DANCE')
    editor_repeat: BoolProperty(name='Repeat arrangement to soundtrack end',default=True)
    video_output: StringProperty(name='Video output',subtype='FILE_PATH',default='//FIGDEN-video.mp4')
    video_layout: EnumProperty(name='Video layout',items=[('LANDSCAPE','Landscape 1080p',''),('PORTRAIT','Portrait 1080p','')],default='LANDSCAPE')
    mocap_clips: StringProperty(name='Dance actions (semicolon separated)',default='')
    mocap_blend_beats: FloatProperty(name='Crossfade beats',default=1,min=0,max=4)
    motion_prompt: StringProperty(name='Motion prompt',default='Walk for 2 seconds, then wave right for 2 seconds, then celebrate for 2 seconds')
    emotion_use_lyrics: BoolProperty(name='Use timed lyrics',default=False)
    lyric_file: StringProperty(name='Timestamped lyrics (.lrc)',subtype='FILE_PATH')
    performance_emotion: EnumProperty(name='Performance emotion',items=[(x,x.title(),'Lexical / procedural cue') for x in EMOTION_GESTURES],default='JOY')
    expression_strength: FloatProperty(name='Expression strength',default=.7,min=0,max=1,subtype='FACTOR')
    foot_assist_strength: FloatProperty(name='Foot assist strength',default=.8,min=0,max=1,subtype='FACTOR')
    foot_assist_max: FloatProperty(name='Maximum root correction / height',default=.08,min=.01,max=.4)
    foot_assist_tolerance: FloatProperty(name='Contact height / height',default=.05,min=.005,max=.2)
    foot_assist_speed: FloatProperty(name='Contact speed / height per second',default=.6,min=.05,max=2)
    webcam_index: bpy.props.IntProperty(name='Camera index',default=0,min=0,max=10)
    webcam_seconds: bpy.props.IntProperty(name='Capture seconds',default=10,min=1,max=120)
    neural_model_name: StringProperty(name='Style model name',default='My Dance Style',maxlen=128)
    neural_model_id: StringProperty(name='Saved model ID',default='',maxlen=64)
    formation_style: bpy.props.EnumProperty(name='Formation',items=[('LINE','Line',''),('V','V formation',''),('GRID','Grid',''),('CIRCLE','Circle','')],default='V')
    formation_gap: FloatProperty(name='Spacing × height',default=1.15,min=.5,max=5)
    formation_proximity: FloatProperty(name='Close pair threshold × height',default=.4,min=.1,max=2)
    formation_report: StringProperty(name='Spacing review',default='')
    neural_blend: FloatProperty(name='Neural example blend',default=.5,min=0,max=1,subtype='FACTOR')
    neural_seed: bpy.props.IntProperty(name='Neural seed',default=42,min=0,max=1000000)
    director_prompt: StringProperty(name='Performance direction',default='Afrobeats, gentle verse and energetic chorus, cinematic camera')
    director_quiet_gain: FloatProperty(name='Quiet section gain',default=.7,min=0,max=1.5)
    director_high_gain: FloatProperty(name='High section gain',default=1.15,min=0,max=1.5)
    director_music_cuts: BoolProperty(name='Music-section camera cuts',default=False)
    director_camera_bias: EnumProperty(name='Shot preference',items=[('AUTO','Automatic',''),('WIDE','Wide shots',''),('CLOSE','Close shots','')],default='AUTO')
    director_group_mode: EnumProperty(name='Group choreography',items=[('UNISON','Synchronized','Same beat and variation seed'),('VARIED','Complementary','Same beat, distinct phrase variations')],default='UNISON')
    director_build_studio: BoolProperty(name='Build stage after dance',default=False)
    director_add_markers: BoolProperty(name='Create music section markers',default=True)
    director_analysis_summary: StringProperty(default='')
    director_quality_summary: StringProperty(default='')
    dance_variety: FloatProperty(name='Phrase variation',default=.55,min=0,max=1,subtype='FACTOR')
    dance_seed: bpy.props.IntProperty(name='Choreography seed',default=42,min=0,max=1000000)
    dance_style_secondary: EnumProperty(name='Blend with style',items=[('NONE','None','')]+[(k,k.replace('_',' ').title(),'Procedural style') for k in STYLES],default='NONE')
    dance_style_mix: FloatProperty(name='Secondary style blend',default=.5,min=0,max=1,subtype='FACTOR')
    dance_style: EnumProperty(name='Dance style',items=[(k,k.replace('_',' ').title(),'Procedural style') for k in STYLES],default='AFROBEATS')
    dance_music: BoolProperty(name='Use full soundtrack',default=True)
    dance_volume: FloatProperty(name='Music volume',default=1,min=0,max=1)
    dance_hip: FloatProperty(name='Hip movement',default=.8,min=0,max=1)
    dance_arms: FloatProperty(name='Arm movement',default=.75,min=0,max=1)
    dance_feet: FloatProperty(name='Footwork',default=.9,min=0,max=1)
    dance_bounce: FloatProperty(name='Bounce',default=.65,min=0,max=1)
    beat_phase: FloatProperty(name='Beat phase (seconds)',default=0,min=0,max=2)
    beats_per_clip: EnumProperty(name='Beats per clip',items=[(str(n),str(n),'') for n in (1,2,4,8,16)],default='4')
    beat_analyze_audio: BoolProperty(name='Estimate tempo and phase from audio',default=False)
    beat_auto_dance: BoolProperty(name='Seeded automatic dance',default=False)
    beat_seed: bpy.props.IntProperty(name='Random seed',default=42)
    beat_clip_count: bpy.props.IntProperty(name='Clip count',default=16,min=1,max=1000)
    bpm: FloatProperty(name='BPM',default=120,min=30,max=300)
    motion_search: StringProperty(name='Search presets',default='')
    character: PointerProperty(name='Character',type=bpy.types.Object)
    source_mesh: PointerProperty(name='Binding Mesh',type=bpy.types.Object)
    preset: EnumProperty(name='Motion',items=MOTION_ITEMS,default='HEAD_TURN')
    duration: FloatProperty(name='Duration (seconds)',default=1.5,min=0.25,max=60)
    intensity: FloatProperty(name='Intensity',default=0.7,min=0,max=1,subtype='FACTOR')
    loop: BoolProperty(name='Loop',default=True)
    axis: EnumProperty(name='Local axis',items=[(a,a,a) for a in ('X','Y','Z')],default='Y')
    motion: StringProperty(name='Action',default='')
    rig_result: StringProperty(default='No character detected')

def _legacy_anatomical_guard(context, operator):
    """Conservative guard for unvalidated core mutation operators."""
    scene=context.scene
    if scene.get('FIGDEN_VERSION')!='4.6':
        return False
    settings=scene.figden_settings
    names={scene.get('FIGDEN_CONTROL_RIG'),'Human.rig','Human'}
    for obj in (context.active_object,settings.character,settings.source_mesh):
        if obj is None:
            continue
        rig=find_armature(obj)
        if obj.name in names or (rig and rig.name in names):
            operator.report({'WARNING'},'Use anatomical tools; legacy mutation is not validated for this character')
            return True
    return False

class FIGDEN_OT_detect(Operator):
    bl_idname='figden.detect_character'
    bl_label='Detect Humanoid Character'
    bl_options={'REGISTER','UNDO'}
    def execute(self,context):
        s=context.scene.figden_settings
        obj,rig=detect_character(context,s.character)
        if not obj:
            self.report({'WARNING'},'Select a character mesh or rig')
            return {'CANCELLED'}
        if obj.type=='MESH':
            s.source_mesh=obj
        s.character=rig or obj
        s.rig_result=('Rig: '+rig.name) if rig else ('Mesh: '+obj.name+' (unrigged)')
        self.report({'INFO'},s.rig_result)
        return {'FINISHED'}

class FIGDEN_OT_rig(Operator):
    bl_idname='figden.create_rig'
    bl_label='Create Basic Humanoid Rig'
    bl_options={'REGISTER','UNDO'}
    def execute(self,context):
        if _legacy_anatomical_guard(context,self):
            return {'CANCELLED'}
        s=context.scene.figden_settings
        obj,existing=detect_character(context,s.character)
        if existing:
            s.character=existing
            s.rig_result='Reused rig: '+existing.name
            return {'FINISHED'}
        if not obj or obj.type!='MESH':
            self.report({'ERROR'},'Select unrigged humanoid mesh')
            return {'CANCELLED'}
        try:
            rig=create_basic_rig(context,obj)
        except Exception as exc:
            self.report({'ERROR'},str(exc))
            return {'CANCELLED'}
        s.source_mesh=obj
        s.character=rig
        s.rig_result='Generated rig; weights NOT assigned'
        return {'FINISHED'}

class FIGDEN_OT_bind(Operator):
    bl_idname='figden.bind_mesh'
    bl_label='Bind with Automatic Weights'
    bl_options={'REGISTER','UNDO'}
    def execute(self,context):
        if _legacy_anatomical_guard(context,self):
            return {'CANCELLED'}
        obj,rig=detect_character(context,context.scene.figden_settings.character)
        if not rig:
            self.report({'ERROR'},'Create or select a rig first')
            return {'CANCELLED'}
        meshes=([obj] if obj and obj.type=='MESH' else
                [x for x in rig.children_recursive if x.type=='MESH'])
        source=context.scene.figden_settings.source_mesh
        if source and source.type=='MESH':
            meshes=[source]
        if not meshes:
            self.report({'ERROR'},'No mesh parented to rig; select mesh and rig')
            return {'CANCELLED'}
        try:
            count=attach_meshes(context,rig,meshes)
        except Exception as exc:
            self.report({'ERROR'},'Auto-weights: '+str(exc))
            return {'CANCELLED'}
        self.report({'INFO'},f'Bound {count} mesh(es); inspect weights')
        return {'FINISHED'}

class FIGDEN_OT_pose_mode(Operator):
    bl_idname='figden.pose_mode'
    bl_label='Enter Pose Mode'
    def execute(self,context):
        rig=find_armature(context.scene.figden_settings.character or context.active_object)
        if not rig:
            self.report({'WARNING'},'Select a rig')
            return {'CANCELLED'}
        if context.object and context.object.mode!='OBJECT':
            bpy.ops.object.mode_set(mode='OBJECT')
        bpy.ops.object.select_all(action='DESELECT')
        rig.select_set(True)
        context.view_layer.objects.active=rig
        bpy.ops.object.mode_set(mode='POSE')
        return {'FINISHED'}

class FIGDEN_OT_key_pose(Operator):
    bl_idname='figden.key_pose'
    bl_label='Key Full Pose'
    bl_options={'REGISTER','UNDO'}
    def execute(self,context):
        if _legacy_anatomical_guard(context,self):
            return {'CANCELLED'}
        rig=find_armature(context.scene.figden_settings.character or context.active_object)
        if not rig:
            self.report({'WARNING'},'Select a rig')
            return {'CANCELLED'}
        count=add_pose_keyframes(rig,context.scene.frame_current)
        self.report({'INFO'},f'Keyed {count} bones')
        return {'FINISHED'}

class FIGDEN_OT_action(Operator):
    bl_idname='figden.apply_action'
    bl_label='Apply Animation Action'
    bl_options={'REGISTER','UNDO'}
    def execute(self,context):
        if _legacy_anatomical_guard(context,self):
            return {'CANCELLED'}
        s=context.scene.figden_settings
        rig=find_armature(s.character or context.active_object)
        if not rig or not assign_action(rig,s.motion):
            self.report({'WARNING'},'Select a rig and a loaded Blender Action')
            return {'CANCELLED'}
        self.report({'INFO'},'Action assigned; bone names must match')
        return {'FINISHED'}

class FIGDEN_OT_refresh(Operator):
    bl_idname='figden.refresh_actions'
    bl_label='Find Available Actions'
    def execute(self,context):
        names=list_actions()
        if names and not context.scene.figden_settings.motion:
            context.scene.figden_settings.motion=names[0]
        self.report({'INFO'},f'{len(names)} Action(s) loaded')
        return {'FINISHED'}

class FIGDEN_OT_validate(Operator):
    bl_idname='figden.validate_rig'
    bl_label='Validate Rig'
    def execute(self,context):
        s=context.scene.figden_settings
        rig=find_armature(s.character or context.active_object)
        if not rig:
            self.report({'WARNING'},'No armature found')
            return {'CANCELLED'}
        if context.scene.get('FIGDEN_VERSION')=='4.6' and rig.name in {context.scene.get('FIGDEN_CONTROL_RIG'),'Human.rig'}:
            from .pro_validation import validate_anatomical
            try:
                s.rig_result=validate_anatomical(context.scene,rig,s.source_mesh)
            except ValueError as exc:
                s.rig_result=str(exc)
                self.report({'WARNING'},s.rig_result)
                return {'CANCELLED'}
            self.report({'INFO'},s.rig_result)
            return {'FINISHED'}
        mesh=s.source_mesh
        deform={b.name for b in rig.data.bones if b.use_deform}
        if mesh and mesh.type=='MESH':
            bound=any(m.type=='ARMATURE' and m.object==rig for m in mesh.modifiers)
            indices={g.index for g in mesh.vertex_groups if g.name in deform}
            weighted=sum(any(g.group in indices and g.weight>0 for g in v.groups) for v in mesh.data.vertices)
            s.rig_result=f'{len(deform)} deform bones; modifier={bound}; weighted {weighted}/{len(mesh.data.vertices)}'
        else:
            s.rig_result=f'{len(deform)} deform bones; select binding mesh to check weights'
        self.report({'INFO'},s.rig_result)
        return {'FINISHED'}

class FIGDEN_OT_generate(Operator):
    bl_idname='figden.generate_head_turn'
    bl_label='Generate Head Turn'
    bl_options={'REGISTER','UNDO'}
    def execute(self,context):
        if _legacy_anatomical_guard(context,self):
            return {'CANCELLED'}
        s=context.scene.figden_settings
        rig=find_armature(s.character or context.active_object)
        if not rig:
            self.report({'ERROR'},'Select a character rig')
            return {'CANCELLED'}
        try:
            action=head_turn(context.scene,rig,s.duration,s.intensity,s.loop,s.axis)
        except Exception as exc:
            self.report({'ERROR'},str(exc))
            return {'CANCELLED'}
        s.motion=action.name
        self.report({'INFO'},'Created '+action.name)
        return {'FINISHED'}

class FIGDEN_OT_generate_motion(Operator):
    bl_idname='figden.generate_motion'
    bl_label='Generate Motion'
    bl_options={'REGISTER','UNDO'}
    def execute(self,context):
        if _legacy_anatomical_guard(context,self):
            return {'CANCELLED'}
        s=context.scene.figden_settings
        rig=find_armature(s.character or context.active_object)
        if not rig:
            self.report({'ERROR'},'Select a character rig')
            return {'CANCELLED'}
        try:
            action=generate_motion(context.scene,rig,s.preset,s.duration,s.intensity,s.loop,s.axis)
        except Exception as exc:
            self.report({'ERROR'},str(exc))
            return {'CANCELLED'}
        s.motion=action.name
        self.report({'INFO'},'Created '+action.name)
        return {'FINISHED'}

class FIGDEN_OT_sequence(Operator):
    bl_idname='figden.generate_all_motions'
    bl_label='Generate All Motions'
    bl_options={'REGISTER','UNDO'}
    def execute(self,context):
        if _legacy_anatomical_guard(context,self):
            return {'CANCELLED'}
        s=context.scene.figden_settings
        rig=find_armature(s.character or context.active_object)
        if not rig:
            self.report({'ERROR'},'Select a character rig')
            return {'CANCELLED'}
        try:
            action=all_motions(context.scene,rig,s.duration,s.intensity)
        except Exception as exc:
            self.report({'ERROR'},str(exc))
            return {'CANCELLED'}
        s.motion=action.name
        skipped=action.get('figden_skipped_presets','')
        suffix='; skipped %d incompatible presets' % len(skipped.split(', ')) if skipped else ''
        self.report({'WARNING'} if skipped else {'INFO'},'Created '+action.name+suffix)
        return {'FINISHED'}

class FIGDEN_OT_preview(Operator):
    bl_idname='figden.fast_preview'
    bl_label='Fast Viewport Preview'
    def execute(self,context):
        context.scene.sync_mode='FRAME_DROP'
        for screen in bpy.data.screens:
            for area in screen.areas:
                if area.type=='VIEW_3D':
                    area.spaces.active.shading.type='SOLID'
        self.report({'INFO'},'Solid shading and frame dropping enabled')
        return {'FINISHED'}

class FIGDEN_OT_pro_action_manage(Operator):
    bl_idname='figden.pro_action_manage'
    bl_label='Manage Anatomical Action'
    bl_options={'REGISTER','UNDO'}
    operation: EnumProperty(items=[(x,x.title(),x.title()) for x in ('DUPLICATE','ASSIGN','DETACH')])

    def execute(self,context):
        from . import pro_actions
        rig=context.active_object
        scene=context.scene
        try:
            if rig is None or context.mode not in {'OBJECT','POSE'}:
                raise ValueError('Select the anatomical control rig')
            ad=pro_actions._animation(scene,rig)
            if self.operation=='DUPLICATE':
                action=pro_actions.duplicate_action(scene,rig)
                scene.figden_settings.motion=action.name
            elif self.operation=='ASSIGN':
                action=bpy.data.actions.get(scene.figden_settings.motion)
                if action is None or len(action.slots)!=1:
                    raise ValueError('Select a single-slot Action')
                previous=ad.action
                pro_actions.assign_action(scene,rig,action,action.slots[0].handle)
                if previous is not None:
                    previous.use_fake_user=True
            else:
                pro_actions.detach_action(scene,rig)
        except Exception as exc:
            self.report({'WARNING'},str(exc))
            return {'CANCELLED'}
        self.report({'INFO'},'Anatomical Action operation completed')
        return {'FINISHED'}

class FIGDEN_OT_pro_animation(Operator):
    bl_idname='figden.pro_animation'
    bl_label='Anatomical Animation Tools'
    bl_options={'REGISTER','UNDO'}
    operation: EnumProperty(items=[(x,x.title(),x.title()) for x in ('BAKE','CARRIER','REMOVE')])
    start: bpy.props.IntProperty(name='Start frame',default=1,min=-100000,max=100000)
    end: bpy.props.IntProperty(name='End frame',default=20,min=-100000,max=100000)
    precision: EnumProperty(name='Sample interval',items=[('1','1 frame',''),('0.5','Half frame',''),('0.25','Quarter frame','')],default='0.25')

    def invoke(self,context,event):
        if self.operation=='REMOVE':
            return self.execute(context)
        self.start=context.scene.frame_start
        self.end=context.scene.frame_end
        return context.window_manager.invoke_props_dialog(self)

    def execute(self,context):
        from .pro_actions import _animation
        from .pro_bake import bake_action
        from .pro_root_motion import sample_root_motion
        from .pro_motion_carrier import create_carrier,remove_carrier
        rig=context.active_object
        scene=context.scene
        try:
            if rig is None or context.mode not in {'OBJECT','POSE'}:
                raise ValueError('Select the anatomical control rig')
            _animation(scene,rig)
            carriers=[o for o in scene.objects if o.get('figden_root_owner')==rig.name and o.get('figden_root_carrier')]
            if self.operation=='REMOVE':
                if len(carriers)!=1:
                    raise ValueError('Expected exactly one root carrier')
                remove_carrier(carriers[0])
            else:
                step=float(self.precision)
                count=int((self.end-self.start)/step)+1
                if not 2<=count<=10000:
                    raise ValueError('Expected 2 to 10000 samples')
                frames=[self.start+i*step for i in range(count)]
                if self.operation=='BAKE':
                    action=bake_action(scene,rig,frames)
                    action.use_fake_user=True
                    scene.figden_settings.motion=action.name
                else:
                    if carriers:
                        raise ValueError('Remove existing root carrier first')
                    carrier=create_carrier(context,sample_root_motion(context,rig,frames))
                    carrier['figden_root_owner']=rig.name
        except Exception as exc:
            self.report({'WARNING'},str(exc))
            return {'CANCELLED'}
        self.report({'INFO'},'Anatomical animation operation completed')
        return {'FINISHED'}

class FIGDEN_PT_main(Panel):
    bl_label='FIGDEN Motion Studio'
    bl_idname='FIGDEN_PT_main'
    bl_space_type='VIEW_3D'
    bl_region_type='UI'
    bl_category='FIGDEN'
    def draw(self,context):
        col=self.layout.column(align=True)
        s=context.scene.figden_settings
        col.label(text='Made by Michael Baltazar Chambi')
        col.prop(s,'character')
        col.prop(s,'source_mesh')
        col.operator('figden.detect_character',icon='VIEWZOOM')
        col.label(text=s.rig_result[:64])
        col.separator()
        col.label(text='Rigging')
        col.operator('figden.create_rig',icon='ARMATURE_DATA')
        col.operator('figden.bind_mesh',icon='MOD_VERTEX_WEIGHT')
        col.operator('figden.validate_rig')
        col.separator()
        col.label(text='Bone controls')
        col.operator('figden.pose_mode',icon='POSE_HLT')
        col.operator('figden.key_pose',icon='KEY_HLT')
        col.separator()
        col.label(text=f'Procedural Motion Library ({len(MOTION_ITEMS)})')
        col.prop(s,'preset')
        col.prop(s,'duration')
        col.prop(s,'intensity')
        col.prop(s,'loop')
        if s.preset=='HEAD_TURN':
            col.prop(s,'axis')
        col.operator('figden.generate_motion')
        col.operator('figden.generate_all_motions')
        col.operator('figden.fast_preview')
        col.separator()
        col.label(text='Animation Actions')
        col.prop_search(s,'motion',bpy.data,'actions',text='Action')
        col.operator('figden.apply_action',icon='ACTION')
        col.operator('figden.refresh_actions',icon='FILE_REFRESH')
        rig=context.active_object
        if rig and rig.name==context.scene.get('FIGDEN_CONTROL_RIG'):
            box=col.box()
            box.label(text='Anatomical Action Management')
            ad=rig.animation_data
            box.label(text='Active: '+(ad.action.name if ad and ad.action else 'None'))
            box.operator('figden.pro_action_manage',text='Duplicate Working Action').operation='DUPLICATE'
            box.operator('figden.pro_action_manage',text='Assign Selected Action').operation='ASSIGN'
            box.operator('figden.pro_action_manage',text='Detach Active Action').operation='DETACH'
            box=col.box()
            box.label(text='Dense Animation Baking')
            box.operator('figden.pro_animation',text='Bake Independent Action').operation='BAKE'
            box.label(text='Assign baked copy using Action Management')
            box=col.box()
            box.label(text='Independent Root Trajectory')
            box.operator('figden.pro_animation',text='Create Root Carrier').operation='CARRIER'
            box.operator('figden.pro_animation',text='Remove Root Carrier').operation='REMOVE'
            box.label(text='Trajectory only; not attached to rig')
        col.label(text=f'{len(bpy.data.actions)} actions loaded')

CLASSES=(FIGDEN_Clip,FIGDEN_Settings,FIGDEN_OT_detect,FIGDEN_OT_rig,FIGDEN_OT_bind,
         FIGDEN_OT_pose_mode,FIGDEN_OT_key_pose,FIGDEN_OT_action,
         FIGDEN_OT_refresh,FIGDEN_OT_validate,FIGDEN_OT_generate,FIGDEN_OT_generate_motion,FIGDEN_OT_sequence,FIGDEN_OT_preview,FIGDEN_OT_pro_action_manage,FIGDEN_OT_pro_animation,FIGDEN_PT_main) + PRODUCTION_CLASSES + STAGE_CLASSES + AUDIO_CLASSES + ADVANCED_CLASSES + FACIAL_CLASSES + PERFORMANCE_CLASSES + RELEASE_CLASSES + CALIBRATION_CLASSES + RETARGET_CLASSES + LOCOMOTION_CLASSES + BEAT_CLASSES + DANCE_CLASSES + MOCAP_CLASSES + DELIVERY_CLASSES + EDITOR_CLASSES + STUDIO_CLASSES + CREATIVE_CLASSES + LIBRARY_CLASSES + VIDEO_CLASSES + MATCH_CLASSES + LEARNING_AUTO_CLASSES + BACKUP_CLASSES + NEURAL_CLASSES + AUTODANCE_CLASSES + RIG_COMPAT_CLASSES + DIRECTOR_CLASSES + EXPRESSIVE_CLASSES + CONTACT_ASSIST_CLASSES + WEBCAM_CLASSES + LIVE_CLASSES + FORMATION_CLASSES + NAVIGATION_CLASSES + PRO_CLASSES + PRO_CHARACTER_CLASSES + PRO_PHYSICS_CLASSES

# Professional sidebar categories; preserve panel IDs and draw methods.
PRO_PANEL_CATEGORIES = {
    "FIGDEN_PT_pro_character": "FIGDEN | Character Studio",
    "FIGDEN_PT_advanced": "FIGDEN | Rig & Physics",
    "FIGDEN_PT_universal_rig": "FIGDEN | Rig & Physics",
    "FIGDEN_PT_pro_physics": "FIGDEN | Rig & Physics",
    "FIGDEN_PT_pending": "FIGDEN | Rig & Physics",
    "FIGDEN_PT_main": "FIGDEN | Animation Studio",
    "FIGDEN_PT_retarget": "FIGDEN | Animation Studio",
    "FIGDEN_PT_release": "FIGDEN | Animation Studio",
    "FIGDEN_PT_library": "FIGDEN | Animation Studio",
    "FIGDEN_PT_locomotion": "FIGDEN | Animation Studio",
    "FIGDEN_PT_style_models": "FIGDEN | AI Motion",
    "FIGDEN_PT_autodance": "FIGDEN | AI Motion",
    "FIGDEN_PT_expressive": "FIGDEN | AI Motion",
    "FIGDEN_PT_audio": "FIGDEN | Mocap & Face",
    "FIGDEN_PT_face": "FIGDEN | Mocap & Face",
    "FIGDEN_PT_performance": "FIGDEN | Mocap & Face",
    "FIGDEN_PT_mocap": "FIGDEN | Mocap & Face",
    "FIGDEN_PT_webcam": "FIGDEN | Mocap & Face",
    "FIGDEN_PT_production": "FIGDEN | Choreography",
    "FIGDEN_PT_exact_beat": "FIGDEN | Choreography",
    "FIGDEN_PT_real_dance": "FIGDEN | Choreography",
    "FIGDEN_PT_editor": "FIGDEN | Choreography",
    "FIGDEN_PT_formation": "FIGDEN | Choreography",
    "FIGDEN_PT_navigation": "FIGDEN | Choreography",
    "FIGDEN_PT_stage": "FIGDEN | Film Production",
    "FIGDEN_PT_delivery": "FIGDEN | Film Production",
    "FIGDEN_PT_studio": "FIGDEN | Film Production",
    "FIGDEN_PT_creative": "FIGDEN | Film Production",
    "FIGDEN_PT_director": "FIGDEN | Film Production",
    "FIGDEN_PT_pro_home": "FIGDEN | Project & System",
    "FIGDEN_PT_pro_dependencies": "FIGDEN | Project & System",
}

# One sidebar tab, with eight collapsible studio sections.
PRO_STUDIO_GROUPS = (
    ("Character Studio", "Character Studio"),
    ("Rig & Physics", "Rig & Physics Studio"),
    ("Animation Studio", "Animation Studio"),
    ("AI Motion", "AI Motion Studio"),
    ("Mocap & Face", "Mocap & Facial Studio"),
    ("Choreography", "Choreography Studio"),
    ("Film Production", "Film Production"),
    ("Project & System", "Project & System"),
)

def _studio_draw(self, context):
    pass

def _studio_panel(index, label):
    ident = "FIGDEN_PT_studio_section_" + str(index)
    return type(ident, (bpy.types.Panel,), {
        "__module__": __name__,
        "bl_idname": ident,
        "bl_label": label,
        "bl_space_type": "VIEW_3D",
        "bl_region_type": "UI",
        "bl_category": "FIGDEN",
        "bl_order": index,
        "bl_options": set() if index == 0 else {"DEFAULT_CLOSED"},
        "draw": _studio_draw,
    })

PRO_STUDIO_PANELS = tuple(_studio_panel(i, label)
                          for i, (_, label) in enumerate(PRO_STUDIO_GROUPS))
PRO_STUDIO_PARENTS = {"FIGDEN | " + key: panel.bl_idname
                      for (key, _), panel in zip(PRO_STUDIO_GROUPS, PRO_STUDIO_PANELS)}
CLASSES = PRO_STUDIO_PANELS + CLASSES

def register():
    panels = [cls for cls in CLASSES if issubclass(cls, bpy.types.Panel) and cls not in PRO_STUDIO_PANELS]
    panel_ids = {cls.bl_idname for cls in panels}
    missing = panel_ids - PRO_PANEL_CATEGORIES.keys()
    stale = PRO_PANEL_CATEGORIES.keys() - panel_ids
    if missing or stale:
        raise RuntimeError(f"FIGDEN panel mapping mismatch: missing={sorted(missing)}, stale={sorted(stale)}")
    for cls in panels:
        cls.bl_category = "FIGDEN"
        cls.bl_parent_id = PRO_STUDIO_PARENTS[PRO_PANEL_CATEGORIES[cls.bl_idname]]
    for cls in CLASSES:
        bpy.utils.register_class(cls)
    bpy.types.Scene.figden_settings=PointerProperty(type=FIGDEN_Settings)
    bpy.app.handlers.load_pre.append(stop_camera)
    bpy.app.handlers.save_pre.append(stop_camera)

def unregister():
    stop_camera()
    for handlers in (bpy.app.handlers.load_pre,bpy.app.handlers.save_pre):
        if stop_camera in handlers: handlers.remove(stop_camera)
    if hasattr(bpy.types.Scene,'figden_settings'):
        del bpy.types.Scene.figden_settings
    for cls in reversed(CLASSES):
        bpy.utils.unregister_class(cls)


