"""Lightweight local AutoDirector: prompt cues, group dance and motion review."""
import bpy
import json
import math
import os
from .advanced import rig_for
from .audio import envelope, estimate_bpm
from .dance import dance_many
from .director_core import sections, prompt_settings
from .universal_rig import resolve, require, BODY_REQUIRED

PREFIX='FIGDEN Music / '
MARKER_KEY='figden_music_marker_names'
TEXT_OWNER='figden_director_report'

def report_text(scene,kind,lines):
    name='FIGDEN '+kind+' / '+scene.name
    block=bpy.data.texts.get(name)
    if not block or block.get(TEXT_OWNER)!=kind:
        block=bpy.data.texts.new(name)
        block[TEXT_OWNER]=kind
    block.clear()
    block.write('\n'.join(lines)+'\n')
    return block.name

def mark_sections(scene,regions,origin=1):
    # Only replace names created by this tool. Never delete camera cuts.
    old=set(json.loads(scene.get(MARKER_KEY,'[]')))
    for marker in list(scene.timeline_markers):
        if marker.name in old and marker.name.startswith(PREFIX) and not marker.camera:
            scene.timeline_markers.remove(marker)
    fps=scene.render.fps/scene.render.fps_base
    names=[]
    previous=None
    used={marker.name for marker in scene.timeline_markers}
    for i,region in enumerate(regions):
        if region['kind']==previous: continue
        base=PREFIX+f"{i+1:03d} {region['kind']}"
        name=base
        suffix=1
        while name in used:
            suffix+=1; name=base+f' ({suffix})'
        used.add(name)
        marker=scene.timeline_markers.new(name,frame=origin+round(region['start']*fps))
        names.append(marker.name)
        previous=region['kind']
    scene[MARKER_KEY]=json.dumps(names)
    return len(names)

def music_report(scene,regions,bpm,origin):
    totals={}
    for r in regions: totals[r['kind']]=totals.get(r['kind'],0.)+r['end']-r['start']
    lines=['FIGDEN MUSIC STRUCTURE (energy heuristic, not a verse/chorus transcription)',
           f'Estimated BPM: {bpm:.2f}' if bpm else 'Estimated BPM: unavailable (use manual tempo)',
           'Energy regions: '+', '.join(f'{k} {v:.1f}s' for k,v in totals.items()),
           f'Marker origin frame: {origin}','']
    lines.extend(f"{r['start']:7.2f}s – {r['end']:7.2f}s   {r['kind']:8s}  energy {r['energy']:.2f}" for r in regions)
    return report_text(scene,'Music Analysis',lines)

def apply_prompt(s,strict=True):
    updates=prompt_settings(s.director_prompt)
    if not updates and strict:
        raise ValueError('No recognized cues. Try Afrobeats, gentle verse, energetic chorus, cinematic, orbit or close-up.')
    for field,value in updates.items(): setattr(s,field,value)
    return updates

def mark_from_action(scene,action):
    s=scene.figden_settings
    raw=action.get('figden_music_sections')
    if not raw: return
    regions=json.loads(raw)
    if s.director_add_markers: mark_sections(scene,regions,1)
    music_report(scene,regions,action.get('figden_dance_bpm'),1)
    s.director_analysis_summary=f'{len(regions)} energy windows; {action.get("figden_dance_bpm",0):.1f} BPM'

class FIGDEN_OT_music_structure(bpy.types.Operator):
    bl_idname='figden.music_structure'
    bl_label='Analyze Music Structure'
    bl_options={'REGISTER','UNDO'}
    def execute(self,context):
        scene=context.scene
        s=scene.figden_settings
        try:
            path=bpy.path.abspath(s.audio_path)
            if not os.path.isfile(path): raise ValueError('Select an existing soundtrack')
            values,dt=envelope(path)
            if len(values)*dt>1800: raise ValueError('Limit music analysis to 30 minutes')
            regions=sections(values,dt)
            try: bpm=estimate_bpm(values,dt)
            except ValueError: bpm=None
            if bpm: s.bpm=bpm
            origin=scene.frame_start
            count=mark_sections(scene,regions,origin) if s.director_add_markers else 0
            name=music_report(scene,regions,bpm,origin)
            s.director_analysis_summary=f'{len(regions)} windows, {count} markers'
            self.report({'INFO'},s.director_analysis_summary+'; see '+name)
            return {'FINISHED'}
        except Exception as exc:
            self.report({'ERROR'},str(exc)); return {'CANCELLED'}

class FIGDEN_OT_apply_direction(bpy.types.Operator):
    bl_idname='figden.apply_direction'
    bl_label='Interpret Performance Prompt'
    bl_options={'REGISTER','UNDO'}
    def execute(self,context):
        try:
            updates=apply_prompt(context.scene.figden_settings)
            self.report({'INFO'},'Applied '+', '.join(updates))
            return {'FINISHED'}
        except Exception as exc:
            self.report({'ERROR'},str(exc)); return {'CANCELLED'}

class FIGDEN_OT_directed_dance(bpy.types.Operator):
    bl_idname='figden.directed_dance'
    bl_label='Generate Directed Performance'
    bl_options={'REGISTER','UNDO'}
    def execute(self,context):
        scene=context.scene
        s=scene.figden_settings
        updates=prompt_settings(s.director_prompt)
        fields=set(updates)|{'dance_music','beat_analyze_audio','director_music_cuts','studio_switch','studio_reactive'}
        old={key:getattr(s,key) for key in fields}
        try:
            rig=rig_for(context)
            if s.director_prompt.strip(): apply_prompt(s)
            s.dance_music=True
            s.beat_analyze_audio=True
            action=dance_many(context,[rig])[0]
        except Exception as exc:
            for key,value in old.items(): setattr(s,key,value)
            self.report({'ERROR'},str(exc)); return {'CANCELLED'}
        # The generated dance is kept if optional secondary tools fail.
        try:
            mark_from_action(scene,action)
            if s.director_build_studio:
                from .studio import build,quality
                s.director_music_cuts=True
                s.studio_switch=True
                s.studio_reactive='AUDIO'
                build(context)
                quality(context)
        except Exception as exc:
            self.report({'WARNING'},'Dance generated; optional markers/studio failed: '+str(exc))
            return {'FINISHED'}
        self.report({'INFO'},'Directed procedural performance created; review animation before rendering')
        return {'FINISHED'}

class FIGDEN_OT_group_dance(bpy.types.Operator):
    bl_idname='figden.group_dance'
    bl_label='Dance Selected Characters'
    bl_options={'REGISTER','UNDO'}
    def execute(self,context):
        scene=context.scene
        s=scene.figden_settings
        old=(s.dance_music,s.beat_analyze_audio)
        try:
            if context.mode!='OBJECT': raise ValueError('Select multiple armatures in Object Mode')
            rigs=sorted([o for o in context.selected_objects if o.type=='ARMATURE'],key=lambda o:o.name)
            if not 2<=len(rigs)<=12: raise ValueError('Select 2–12 armature objects')
            leader=s.character if s.character in rigs else (context.active_object if context.active_object in rigs else rigs[0])
            rigs.remove(leader); rigs.insert(0,leader)
            if s.dance_music: s.beat_analyze_audio=True
            actions=dance_many(context,rigs,varied=s.director_group_mode=='VARIED')
            s.character=leader
        except Exception as exc:
            s.dance_music,s.beat_analyze_audio=old
            self.report({'ERROR'},str(exc)); return {'CANCELLED'}
        try: mark_from_action(scene,actions[0])
        except Exception as exc: self.report({'WARNING'},'Dance generated; music markers unavailable: '+str(exc))
        self.report({'INFO'},f'Animated {len(rigs)} performers on one timeline; positions unchanged')
        return {'FINISHED'}

def motion_review(context,rig):
    """Sample evaluated transforms. Diagnostics only, not a dance-quality guarantee."""
    scene=context.scene
    if scene.frame_end<=scene.frame_start: raise ValueError('Set an animation frame range')
    ad=rig.animation_data
    if not ad or (not ad.action and not any(not t.mute for t in ad.nla_tracks)):
        raise ValueError('Generate or apply an animation first')
    mapping=resolve(rig)
    require(mapping,BODY_REQUIRED)
    names=[mapping[n] for n in BODY_REQUIRED]
    feet=[mapping['foot.'+side] for side in ('L','R')]
    rest_points=[rig.matrix_world @ p for b in rig.data.bones if b.use_deform for p in (b.head_local,b.tail_local)]
    if not rest_points: raise ValueError('No deform bones')
    height=max(p.z for p in rest_points)-min(p.z for p in rest_points)
    if height<.01: raise ValueError('Invalid character height')
    ground=min((rig.matrix_world @ p).z for n in feet for p in (rig.data.bones[n].head_local,rig.data.bones[n].tail_local))
    anchors={n: 'tail' if (rig.matrix_world @ rig.data.bones[n].tail_local).z<(rig.matrix_world @ rig.data.bones[n].head_local).z else 'head' for n in feet}
    fps=scene.render.fps/scene.render.fps_base
    start,end=scene.frame_start,scene.frame_end
    step=max(1,round(fps/12),math.ceil((end-start)/1199))
    frames=list(range(start,end,step))+[end]
    old=(scene.frame_current,scene.frame_subframe)
    previous=None
    contacts=slides=penetrations=foot_samples=angular_flags=joint_intervals=moving_intervals=0
    max_speed=0.
    try:
        for frame in frames:
            scene.frame_set(frame)
            evaluated=rig.evaluated_get(context.evaluated_depsgraph_get())
            positions={n:evaluated.matrix_world @ getattr(evaluated.pose.bones[n],anchors[n]) for n in feet}
            rotations={}
            for n in names:
                b=evaluated.pose.bones[n]
                rotations[n]=(b.parent.matrix.inverted_safe() @ b.matrix if b.parent else b.matrix).to_quaternion()
            for p in positions.values():
                foot_samples+=1
                if p.z<ground-.035*height: penetrations+=1
            if previous:
                prevframe,prevpos,prevrot=previous
                elapsed=(frame-prevframe)/fps
                moved=False
                for n,q in rotations.items():
                    angle=math.degrees(2*math.acos(min(1.,max(0.,abs(q.dot(prevrot[n]))))))
                    rate=angle/elapsed
                    max_speed=max(max_speed,rate)
                    joint_intervals+=1
                    if rate>720: angular_flags+=1
                    if angle>1.: moved=True
                if moved: moving_intervals+=1
                for n,p in positions.items():
                    prior=prevpos[n]
                    delta=p-prior
                    horizontal=math.hypot(delta.x,delta.y)/elapsed
                    vertical=abs(delta.z)/elapsed
                    near=max(p.z,prior.z)<=ground+.055*height and min(p.z,prior.z)>=ground-.035*height
                    if near and vertical<.12*height:
                        contacts+=1
                        if horizontal>.12*height: slides+=1
            previous=(frame,positions,rotations)
    finally:
        scene.frame_set(old[0],subframe=old[1])
    slide_rate=slides/contacts if contacts else None
    floor_rate=penetrations/max(1,foot_samples)
    angular_rate=angular_flags/max(1,joint_intervals)
    coverage=moving_intervals/max(1,len(frames)-1)
    # Union of active sound strips clipped to the reviewed timeline (inclusive frame end).
    intervals=sorted((max(start,st.frame_final_start),min(end+1,st.frame_final_end))
                     for st in (scene.sequence_editor.strips if scene.sequence_editor else [])
                     if st.type=='SOUND' and not st.mute and st.frame_final_end>start and st.frame_final_start<end+1)
    audio_frames=0; right=start
    for a,b in intervals:
        audio_frames+=max(0,b-max(a,right)); right=max(right,b)
    audio_coverage=audio_frames/(end-start+1) if intervals else None
    flags=[]
    if slide_rate is None: flags.append('No near-ground contacts detected; contact score unavailable')
    elif slide_rate>.1: flags.append('Possible foot sliding; inspect planted feet and calibrated IK')
    if floor_rate>.05: flags.append('Possible feet below estimated rest ground')
    if angular_flags: flags.append('Rapid joint rotations; inspect transitions')
    if coverage<.1: flags.append('Very little sampled joint motion')
    if audio_coverage is not None and audio_coverage<.98: flags.append('Audio does not cover the complete frame range')
    # This is a review signal, not a perceptual/AI score; do not reward missing contact evidence.
    score=None if slide_rate is None else round(max(0,100-40*slide_rate-30*floor_rate-20*min(1,angular_rate*10)-10*(1-coverage)))
    return {'frames':len(frames),'rig':rig.name,'height':height,'ground':ground,'contacts':contacts,
            'slide_rate':slide_rate,'floor_rate':floor_rate,'angular_rate':angular_rate,'max_speed':max_speed,
            'motion_coverage':coverage,'audio_coverage':audio_coverage,'score':score,'flags':flags}

class FIGDEN_OT_motion_review(bpy.types.Operator):
    bl_idname='figden.motion_review'
    bl_label='Review Motion Quality'
    def execute(self,context):
        scene=context.scene
        s=scene.figden_settings
        try:
            r=motion_review(context,rig_for(context))
            def percent(v): return 'not measured' if v is None else f'{v*100:.1f}%'
            lines=['FIGDEN MOTION REVIEW — sampled heuristics, not a visual-quality guarantee',
                f"Rig: {r['rig']}   Samples: {r['frames']}",
                f"Estimated ground: {r['ground']:.3f}",
                f"Near-ground contact intervals: {r['contacts']}",
                'Possible foot slide/contact rate: '+percent(r['slide_rate']),
                'Below-ground foot samples: '+percent(r['floor_rate']),
                f"Maximum sampled local angular speed: {r['max_speed']:.1f} deg/s",
                'Rapid joint rotation intervals: '+percent(r['angular_rate']),
                'Intervals with joint movement: '+percent(r['motion_coverage']),
                'Soundtrack timeline coverage: '+percent(r['audio_coverage']),
                'Heuristic review score: '+(str(r['score'])+'/100' if r['score'] is not None else 'unavailable'),
                '',*(r['flags'] or ['No heuristic warning triggered; verify animation visually.']),
                '', 'Audio coverage is not a beat-sync or lip-sync measurement. No rig or action was changed.']
            name=report_text(scene,'Motion Review',lines)
            s.director_quality_summary=f"{len(r['flags'])} review warnings; "+(f"{r['score']}/100 heuristic" if r['score'] is not None else 'score unavailable')
            self.report({'WARNING'} if r['flags'] else {'INFO'},s.director_quality_summary+'; see '+name)
            return {'FINISHED'}
        except Exception as exc:
            self.report({'ERROR'},str(exc)); return {'CANCELLED'}

class FIGDEN_PT_director(bpy.types.Panel):
    bl_label='AutoDirector — Intelligent Performance'
    bl_idname='FIGDEN_PT_director'
    bl_space_type='VIEW_3D'
    bl_region_type='UI'
    bl_category='FIGDEN'
    def draw(self,context):
        s=context.scene.figden_settings
        l=self.layout
        l.prop(s,'character')
        l.prop(s,'audio_path')
        l.prop(s,'director_prompt')
        l.operator('figden.apply_direction')
        for prop in ('dance_style','dance_style_secondary','intensity','dance_variety','dance_seed','director_quiet_gain','director_high_gain'):
            l.prop(s,prop)
        if s.dance_style_secondary!='NONE': l.prop(s,'dance_style_mix')
        l.prop(s,'director_add_markers')
        l.operator('figden.music_structure',icon='SOUND')
        if s.director_analysis_summary: l.label(text=s.director_analysis_summary)
        l.prop(s,'director_build_studio')
        if s.director_build_studio:
            for prop in ('studio_style','studio_motion','director_camera_bias'): l.prop(s,prop)
        l.operator('figden.directed_dance',icon='PLAY')
        l.separator()
        l.prop(s,'director_group_mode')
        l.prop(s,'dance_music')
        if not s.dance_music: l.prop(s,'duration')
        l.operator('figden.group_dance')
        l.separator()
        l.prop(s,'director_music_cuts')
        l.prop(s,'director_camera_bias')
        l.operator('figden.studio_build')
        l.operator('figden.motion_review',icon='VIEWZOOM')
        if s.director_quality_summary: l.label(text=s.director_quality_summary)

CLASSES=(FIGDEN_OT_music_structure,FIGDEN_OT_apply_direction,FIGDEN_OT_directed_dance,
         FIGDEN_OT_group_dance,FIGDEN_OT_motion_review,FIGDEN_PT_director)
