"""Measure music/motion relationships against the actual active soundtrack."""
import bpy
import math
from pathlib import Path
from .advanced import rig_for
from .audio import envelope,estimate_bpm
from .universal_rig import resolve,require,BODY_REQUIRED
from .director import report_text
from .rhythm_core import energy_response,beat_phase,alignment

def soundtrack(scene):
    start,end=scene.frame_start,scene.frame_end+1
    editor=scene.sequence_editor
    strips=[st for st in (editor.strips if editor else []) if st.type=='SOUND' and not st.mute
            and st.frame_final_start<end and st.frame_final_end>start]
    if len(strips)!=1: raise ValueError('Review requires exactly one audible sound strip overlapping the timeline')
    st=strips[0]
    if st.volume<=0: raise ValueError('Sound strip volume is zero')
    if any(abs(float(getattr(st,k,default))-default)>1e-4 for k,default in (('pitch',1.),('speed_factor',1.),('sound_offset',0.))):
        raise ValueError('Review supports normal-speed, unshifted sound strips only')
    if abs(st.frame_final_start-st.frame_start)>1e-4:
        raise ValueError('Review supports untrimmed sound starts only')
    path=bpy.path.abspath(st.sound.filepath)
    if not Path(path).is_file(): raise ValueError('Sound strip file is missing')
    return st,path

def review(context,rig):
    scene=context.scene; s=scene.figden_settings
    ad=rig.animation_data
    if not ad or not (ad.action or any(not t.mute for t in ad.nla_tracks)): raise ValueError('Apply a dance first')
    mapping=resolve(rig); require(mapping,BODY_REQUIRED)
    names=[mapping[n] for n in BODY_REQUIRED]
    root=mapping['root']
    st,path=soundtrack(scene)
    levels,dt=envelope(path)
    if len(levels)*dt>1800: raise ValueError('Limit review to 30 minutes of audio')
    bpm=estimate_bpm(levels,dt) if s.rhythm_auto_bpm else s.bpm
    phase=beat_phase(levels,dt,bpm)
    fps=scene.render.fps/scene.render.fps_base
    start=max(scene.frame_start,math.ceil(st.frame_final_start))
    end=min(scene.frame_end,math.ceil(st.frame_final_end)-1)
    if (end-start)/fps<4: raise ValueError('Review requires at least four seconds of overlapping animation and music')
    # Sample at about 20 Hz (up to 3601 samples), retaining real source time.
    step=max(1,round(fps/20),math.ceil((end-start)/3600))
    frames=sorted({start,end,*range(start,end+1,step)})
    old=scene.frame_current,scene.frame_subframe
    times=[]; rms=[]; joint=[]; hip=[]; previous=None
    try:
        for f in frames:
            scene.frame_set(f); e=rig.evaluated_get(context.evaluated_depsgraph_get())
            rotations={}
            for n in names:
                b=e.pose.bones[n]; rotations[n]=(b.parent.matrix.inverted_safe()@b.matrix if b.parent else b.matrix).to_quaternion()
            if previous:
                prior,prev=previous
                delta=(f-prior)/fps
                t=((prior+f)*.5-st.frame_start)/fps
                if t<0 or t>=len(levels)*dt: raise ValueError('Sound strip timing does not match decoded source')
                # Local averaging reduces single-RMS-bin noise.
                i=max(0,min(len(levels)-1,round(t/dt))); radius=max(1,round(.12/dt))
                seg=levels[max(0,i-radius):min(len(levels),i+radius+1)]
                velocities={n:math.degrees(2*math.acos(max(0.,min(1.,abs(rotations[n].dot(prev[n]))))))/delta for n in names}
                times.append(t); rms.append(sum(seg)/len(seg))
                joint.append(sum(velocities.values())/len(velocities)); hip.append(velocities[root])
            previous=(f,rotations)
    finally:
        scene.frame_set(old[0],subframe=old[1])
    coverage=(end-start+1)/(scene.frame_end-scene.frame_start+1)
    return {'bpm':bpm,'phase':phase,'samples':len(times),'coverage':coverage,
            'energy':energy_response(rms,joint),'body':alignment(times,joint,bpm,phase),
            'hip':alignment(times,hip,bpm,phase),'hip_speed':sum(hip)/len(hip),
            'strip_start':st.frame_start}

class FIGDEN_OT_rhythm_review(bpy.types.Operator):
    bl_idname='figden.rhythm_review'
    bl_label='Review Music & Dance Alignment'
    def execute(self,context):
        try:
            r=review(context,rig_for(context))
            lines=['FIGDEN MUSIC & DANCE REVIEW — sampled diagnostics; not perceptual beat-sync validation',
                   f"Audio overlap: {r['coverage']*100:.1f}% of scene; strip source starts at frame {r['strip_start']:.1f}",
                   f"Reference tempo: {r['bpm']:.2f} BPM; estimated phase {r['phase']:.3f}s; samples {r['samples']}",
                   f"Mean hip angular motion: {r['hip_speed']:.1f} deg/s"]
            energy=r['energy']
            if energy:
                lines.append(f"Quiet/loud joint angular speed: {energy['quiet']:.1f} / {energy['loud']:.1f} deg/s")
                lines.append('Loud-to-quiet speed ratio: '+(f"{energy['ratio']:.2f}×" if energy['ratio'] is not None else 'unavailable (quiet speed near zero)'))
            else: lines.append('Quiet/loud comparison unavailable: insufficient audio contrast')
            for key,label in [('body','Body'),('hip','Hip')]:
                a=r[key]
                if a: lines.append(f"{label} accent proximity: {a['within']*100:.1f}% within ±{a['tolerance_ms']:.0f} ms; median distance {a['median_ms']:.0f} ms; {a['events']} peaks; uniform-phase baseline {a['uniform_baseline']*100:.1f}%")
                else: lines.append(label+' accent proximity unavailable: insufficient movement peaks')
            lines+=['','These figures use estimated audio beats and angular-speed peaks, not a true downbeat or dancing-style detector.',
                    'Some intended moves accent subdivisions or offbeats. Verify phase, quiet sections, hips and full-song synchronization by eye and ear. No animation was changed.']
            name=report_text(context.scene,'Rhythm Review',lines)
            context.scene.figden_settings.rhythm_summary=f"{r['coverage']*100:.0f}% audio coverage; see {name}"
            self.report({'INFO'},context.scene.figden_settings.rhythm_summary)
            return {'FINISHED'}
        except Exception as exc:
            self.report({'ERROR'},str(exc)); return {'CANCELLED'}

CLASSES=(FIGDEN_OT_rhythm_review,)
