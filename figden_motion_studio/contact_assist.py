"""Bounded root-only stabilization of estimated foot contacts on a copied Action."""
import bpy
import math
from mathutils import Vector
from bpy_extras.anim_utils import action_get_channelbag_for_slot
from .advanced import rig_for
from .universal_rig import resolve,require,require_fk,travel_bone
from .expressive import active_clip,sample_frames,replace_vector,assign_copy
from .expressive_core import contact_offsets

def stabilize(context,rig):
    scene=context.scene; s=scene.figden_settings
    ad,source,slot,lo,hi=active_clip(rig)
    mapping=resolve(rig); require(mapping,('foot.L','foot.R','root'))
    root=travel_bone(rig,mapping)
    if not root or root.parent or root.bone.use_connect or any(root.lock_location):
        raise ValueError('Foot assist requires an unlocked top-level root or hip')
    feet=[rig.pose.bones[mapping['foot.'+side]] for side in ('L','R')]
    chain={root.name:root}
    for foot in feet:
        bone=foot
        while bone:
            chain[bone.name]=bone
            if bone==root: break
            bone=bone.parent
        if bone!=root: raise ValueError('Both feet must descend from the mapped root')
    require_fk(rig,chain.values())
    # Root translation only; reject constraints or object-level drivers that could defeat correction.
    if rig.constraints or ad.drivers: raise ValueError('Use an unconstrained rig without animation drivers')
    rest=[rig.matrix_world @ p for b in rig.data.bones if b.use_deform for p in (b.head_local,b.tail_local)]
    if not rest: raise ValueError('Rig has no deform bones')
    height=max(p.z for p in rest)-min(p.z for p in rest)
    if height<.01: raise ValueError('Invalid character height')
    ground=min((rig.matrix_world @ p).z for b in feet for p in (b.bone.head_local,b.bone.tail_local))
    anchors=['tail' if (rig.matrix_world @ b.bone.tail_local).z<(rig.matrix_world @ b.bone.head_local).z else 'head' for b in feet]
    fps=scene.render.fps/scene.render.fps_base
    frames=sample_frames(lo,hi)
    times=[(frame-lo)/fps for frame in frames]
    trajectory=[[],[]]
    locations=[]; inverses=[]
    old=(scene.frame_current,scene.frame_subframe)
    try:
        for frame in frames:
            whole=math.floor(frame); scene.frame_set(whole,subframe=frame-whole)
            evaluated=rig.evaluated_get(context.evaluated_depsgraph_get())
            for i,(foot,anchor) in enumerate(zip(feet,anchors)):
                xyz=evaluated.matrix_world @ getattr(evaluated.pose.bones[foot.name],anchor)
                trajectory[i].append(tuple(xyz))
            locations.append(evaluated.pose.bones[root.name].location.copy())
            inverses.append((evaluated.matrix_world @ root.bone.matrix_local).to_3x3().inverted())
    finally:
        scene.frame_set(old[0],subframe=old[1])
    offsets,runs=contact_offsets(times,trajectory,height,ground,tolerance=s.foot_assist_tolerance,
                                max_speed=s.foot_assist_speed,minimum=max(.12,s.foot_min_frames/fps),
                                max_offset=s.foot_assist_max,strength=s.foot_assist_strength)
    peak=max(Vector(v).length for v in offsets)
    if not runs or peak<1e-5: raise ValueError('No correctable near-ground drift detected; inspect contact tolerances')
    out=source.copy()
    try:
        out.name=source.name+' / Foot Assist'
        bag=action_get_channelbag_for_slot(out,out.slots[0])
        values=[tuple(loc+inv@Vector(delta)) for loc,inv,delta in zip(locations,inverses,offsets)]
        replace_vector(bag,root.path_from_id('location'),frames,values)
        out['figden_foot_contact_runs']=runs
        out['figden_foot_peak_root_offset']=peak
        assign_copy(context,rig,ad,source,out)
        return out,runs,peak
    except Exception:
        bpy.data.actions.remove(out); raise

class FIGDEN_OT_stabilize_contacts(bpy.types.Operator):
    bl_idname='figden.stabilize_contacts'
    bl_label='Stabilize Foot Contacts (Root Assist)'
    bl_options={'REGISTER','UNDO'}
    def execute(self,context):
        try:
            action,runs,peak=stabilize(context,rig_for(context))
            self.report({'INFO'},f'{runs} contact runs; peak root correction {peak:.3f}; inspect both feet')
            return {'FINISHED'}
        except Exception as exc:
            self.report({'ERROR'},str(exc)); return {'CANCELLED'}

CLASSES=(FIGDEN_OT_stabilize_contacts,)
