"""Non-destructive sampled root-motion proximity correction for FK group choreography."""
import bpy
import math
from mathutils import Vector
from bpy_extras.anim_utils import action_get_channelbag_for_slot
from .formation import selected_rigs,rest_extent
from .universal_rig import resolve,require,require_fk,travel_bone
from .expressive import active_clip,replace_vector
from .spacing_core import separate,smooth_offsets,metrics
from .director import report_text

def group_avoidance(context,rigs):
    scene=context.scene; s=scene.figden_settings
    start,end=scene.frame_start,scene.frame_end
    if not 2<=end-start<=10000: raise ValueError('Use a 3–10001 frame timeline')
    heights=[]; models=[]
    for rig in rigs:
        ad,source,slot,lo,hi=active_clip(rig)
        if rig.parent or rig.constraints or ad.drivers or lo!=start or hi!=end:
            raise ValueError('Each rig needs an independent FK Action covering the full scene range: '+rig.name)
        require_fk(rig)
        m=resolve(rig); require(m,('root',)); root=travel_bone(rig,m)
        if not root or root.parent or root.bone.use_connect or any(root.lock_location):
            raise ValueError('Group correction requires an unlocked top-level travel bone: '+rig.name)
        heights.append(rest_extent(rig)[0]); models.append((rig,ad,source,slot,root,m['root']))
    # Dense samples relative to timeline length. Relax the resolution for long songs.
    step=max(1,math.ceil((end-start)/1800))
    # Preserve original root-location key times when building sampled corrections.
    keyframes=set()
    for rig,ad,source,slot,root,hip in models:
        bag=action_get_channelbag_for_slot(source,slot)
        for curve in bag.fcurves:
            if curve.data_path==root.path_from_id('location'):
                keyframes.update(float(k.co.x) for k in curve.keyframe_points if start<=k.co.x<=end)
    frames=sorted({start,end,*range(start,end+1,step),*keyframes})
    if len(frames)>12000: raise ValueError('Too many root keyframes for group correction')
    old_frame=(scene.frame_current,scene.frame_subframe)
    points=[]; locations=[]; inverses=[]; offsets=[]
    outputs=[]
    old_motion=s.motion
    before_count=after_count=0; before_min=after_min=math.inf; peak=0.
    try:
        prior=None
        for f in frames:
            scene.frame_set(math.floor(f),subframe=f%1)
            graph=context.evaluated_depsgraph_get()
            ps=[]; ls=[]; inv=[]
            for rig,ad,source,slot,root,hip in models:
                e=rig.evaluated_get(graph)
                p=e.matrix_world@e.pose.bones[hip].head
                ps.append((p.x,p.y)); ls.append(e.pose.bones[root.name].location.copy())
                inv.append((e.matrix_world@root.bone.matrix_local).to_3x3().inverted())
            points.append(ps); locations.append(ls); inverses.append(inv)
            # Seed with a decayed predecessor to reduce side swapping for coincident dancers.
            seed=[[.7*v for v in p] for p in prior] if prior is not None else None
            correction=separate(ps,heights,s.formation_proximity,s.avoidance_max,seed)
            offsets.append(correction); prior=correction
        if not any(metrics(p,heights,s.formation_proximity)[1] for p in points):
            raise ValueError('No close hip pairs detected at sampled frames')
        offsets=smooth_offsets(offsets,heights,s.formation_proximity,s.avoidance_max,points)
        for p,c in zip(points,offsets):
            d,n=metrics(p,heights,s.formation_proximity)
            before_count+=n; before_min=min(before_min,d)
            peak=max(peak,max(math.hypot(*v) for v in c))
        for j,(rig,ad,source,slot,root,hip) in enumerate(models):
            output=source.copy()
            outputs.append((ad,output,source,slot))
            output.name=source.name+' / Group Spacing'
            bag=action_get_channelbag_for_slot(output,output.slots[0])
            tracks=[tuple(loc[j]+inv[j]@Vector((c[j][0],c[j][1],0))) for loc,inv,c in zip(locations,inverses,offsets)]
            replace_vector(bag,root.path_from_id('location'),frames,tracks)
            output['figden_group_spacing']=True
        # Assign every copy before verifying actual evaluated transforms.
        for ad,output,source,slot in outputs:
            source.use_fake_user=True; output.use_fake_user=True
            ad.action=output; ad.action_slot=output.slots[0]
        for f in frames:
            scene.frame_set(math.floor(f),subframe=f%1); graph=context.evaluated_depsgraph_get()
            ps=[]
            for rig,ad,source,slot,root,hip in models:
                e=rig.evaluated_get(graph); p=e.matrix_world@e.pose.bones[hip].head
                ps.append((p.x,p.y))
            d,n=metrics(ps,heights,s.formation_proximity)
            after_count+=n; after_min=min(after_min,d)
        if after_count>=before_count and after_min<=before_min+1e-5:
            raise ValueError('No measured spacing improvement within the correction limit')
        if after_count>before_count:
            raise ValueError('Correction increased close-pair observations; original Actions retained')
        if s.character in rigs:
            s.motion=s.character.animation_data.action.name
        return {'before':before_count,'after':after_count,'minimum_before':before_min,'minimum_after':after_min,
                'samples':len(frames),'peak':peak}
    except Exception:
        for ad,output,source,slot in outputs:
            if ad.action==output:
                ad.action=source; ad.action_slot=slot
            bpy.data.actions.remove(output)
        s.motion=old_motion
        raise
    finally:
        scene.frame_set(old_frame[0],subframe=old_frame[1])

class FIGDEN_OT_group_avoidance(bpy.types.Operator):
    bl_idname='figden.group_avoidance'
    bl_label='Correct Animated Group Spacing'
    bl_options={'REGISTER','UNDO'}
    def execute(self,context):
        try:
            r=group_avoidance(context,selected_rigs(context))
            lines=['FIGDEN GROUP SPACING — sampled horizontal hip proximity (not mesh collision)',
                f"Close pair observations: {r['before']} → {r['after']}",
                f"Minimum hip distance: {r['minimum_before']:.4f} → {r['minimum_after']:.4f}",
                f"Sampled frames: {r['samples']}; peak root offset: {r['peak']:.3f}",
                'Original Actions retained. Inspect fast crossing, limbs, props and foot contact; run per-foot correction afterwards if needed.']
            name=report_text(context.scene,'Group Spacing Correction',lines)
            s=context.scene.figden_settings
            s.formation_report=f"Close pairs: {r['before']} → {r['after']}; see {name}"
            self.report({'WARNING'} if r['after'] else {'INFO'},s.formation_report)
            return {'FINISHED'}
        except Exception as exc:
            self.report({'ERROR'},str(exc)); return {'CANCELLED'}

CLASSES=(FIGDEN_OT_group_avoidance,)
