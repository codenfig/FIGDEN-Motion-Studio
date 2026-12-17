"""Calibrated, non-destructive two-character wrist contact baking."""
import bpy
import math
from mathutils import Vector
from bpy_extras.anim_utils import action_get_channelbag_for_slot
from .advanced import rig_for
from .formation import selected_rigs,rest_extent
from .universal_rig import resolve,require_fk,ik_tip
from .expressive import active_clip,replace_vector
from .director import report_text
from .neural_performance_core import smoothstep

TAG='FIGDEN Temporary Wrist Contact'

def arm_plan(rig,side,start,end):
    ad,source,slot,lo,hi=active_clip(rig)
    if lo!=start or hi!=end or rig.parent or rig.constraints or ad.drivers:
        raise ValueError('Each performer needs an independent FK Action spanning the scene: '+rig.name)
    require_fk(rig)
    mapping=resolve(rig)
    tip=ik_tip(rig,'lowerarm01.'+side,mapping)
    shoulder=rig.pose.bones.get(mapping.get('upperarm01.'+side,''))
    base=tip.constraints.get('FIGDEN IK') if tip else None
    if not base or base.type!='IK' or not base.pole_target or base.influence!=0 or not 2<=base.chain_count<=4:
        raise ValueError('Calibrate disabled FIGDEN arm IK and pole on '+rig.name+' / '+side)
    chain=[]; b=tip
    for _ in range(base.chain_count):
        if not b or b.rotation_mode=='AXIS_ANGLE' or any(b.lock_rotation):
            raise ValueError('Use unlocked Euler/quaternion arm bones')
        chain.append(b)
        b=b.parent
    if chain[-1]!=shoulder:
        raise ValueError('Arm IK chain must end at the mapped upper arm, not the torso')
    if any(c.name==TAG for b in rig.pose.bones for c in b.constraints): raise ValueError('Existing temporary wrist constraint')
    return {'rig':rig,'ad':ad,'source':source,'slot':slot,'tip':tip,'base':base,'chain':chain}

def wrist_world(plan,graph):
    e=plan['rig'].evaluated_get(graph)
    return e.matrix_world@e.pose.bones[plan['tip'].name].tail

def local_rotation(e,bone,previous):
    p=e.pose.bones[bone.name]; parent=p.parent
    args={}
    if parent: args={'parent_matrix':parent.matrix,'parent_matrix_local':parent.bone.matrix_local}
    local=bone.bone.convert_local_to_pose(p.matrix,bone.bone.matrix_local,invert=True,**args)
    loc,q,scale=local.decompose()
    if (loc-p.location).length>.001 or (scale-p.scale).length>.001 or not all(math.isfinite(v) for v in q):
        raise ValueError('Arm IK changed local scale or translation; rotation-only bake is unsafe')
    if bone.rotation_mode=='QUATERNION':
        if previous is not None and q.dot(previous)<0: q.negate()
        return q
    return q.to_euler(bone.rotation_mode,previous) if previous is not None else q.to_euler(bone.rotation_mode)

def reach(context,rigs):
    scene=context.scene; s=scene.figden_settings
    if len(rigs)!=2: raise ValueError('Select exactly two armatures')
    leader=rig_for(context)
    if leader not in rigs: raise ValueError('Select the FIGDEN character as one of the two performers')
    partner=next(r for r in rigs if r!=leader)
    plans=[arm_plan(leader,s.interaction_hand_a,scene.frame_start,scene.frame_end),
           arm_plan(partner,s.interaction_hand_b,scene.frame_start,scene.frame_end)]
    start,end=scene.frame_start,scene.frame_end
    if not 4<=end-start<=6000: raise ValueError('Use a 5–6001 frame Action timeline')
    fps=scene.render.fps/scene.render.fps_base
    center=scene.frame_current
    fade=max(1,round(s.interaction_approach*fps))
    hold=max(0,round(s.interaction_hold*fps))
    a,b=center-fade,center+hold+fade
    if a<start or b>end: raise ValueError('Move playhead so the approach, hold and release fit inside the timeline')
    old_frame=(scene.frame_current,scene.frame_subframe); old_motion=s.motion
    target=None; constraints=[]; outputs=[]
    old_fakes=[p['source'].use_fake_user for p in plans]
    heights=[rest_extent(p['rig'])[0] for p in plans]
    tolerance=s.interaction_tolerance*sum(heights)/2
    def weight(frame):
        if frame<a or frame>b: return 0.
        if frame<center: return smoothstep((frame-a)/fade)
        if frame<=center+hold: return 1.
        return smoothstep((b-frame)/fade)
    def cleanup():
        for bone,con in constraints: bone.constraints.remove(con)
        constraints.clear()
        if target: bpy.data.objects.remove(target,do_unlink=True)
    try:
        scene.frame_set(center); graph=context.evaluated_depsgraph_get()
        wrists=[wrist_world(p,graph) for p in plans]
        before=(wrists[0]-wrists[1]).length
        marker=s.interaction_target
        if marker:
            if marker.type!='EMPTY' or marker.name not in scene.objects: raise ValueError('Contact target must be an Empty in this scene')
            position=marker.evaluated_get(graph).matrix_world.translation.copy()
        else: position=(wrists[0]+wrists[1])*.5
        for p in plans:
            e=p['rig'].evaluated_get(graph); chain=[e.pose.bones[x.name] for x in p['chain']]
            origin=e.matrix_world@chain[-1].head
            lengths=[((e.matrix_world@x.tail)-(e.matrix_world@x.head)).length for x in chain]
            distance=(position-origin).length
            if distance>sum(lengths)+tolerance or distance<max(0,2*max(lengths)-sum(lengths))-tolerance:
                raise ValueError('Shared target unreachable for '+p['rig'].name)
        target=bpy.data.objects.new(TAG,None); context.collection.objects.link(target); target.location=position
        for p in plans:
            base=p['base']; bone=p['tip']
            con=bone.constraints.new('IK'); constraints.append((bone,con)); con.name=TAG
            con.target=target; con.pole_target=base.pole_target; con.pole_subtarget=base.pole_subtarget
            con.pole_angle=base.pole_angle; con.chain_count=base.chain_count; con.use_stretch=False; con.influence=0.
        frames=list(range(start,end+1))
        values=[{x.name:[] for x in p['chain']} for p in plans]
        prev=[{} for _ in plans]
        for frame in frames:
            scene.frame_set(frame)
            for _,con in constraints: con.influence=weight(frame)
            context.view_layer.update()
            graph=context.evaluated_depsgraph_get()
            for i,p in enumerate(plans):
                e=p['rig'].evaluated_get(graph)
                for bone in p['chain']:
                    value=local_rotation(e,bone,prev[i].get(bone.name))
                    prev[i][bone.name]=value.copy(); values[i][bone.name].append(tuple(value))
            if center<=frame<=center+hold:
                if any((wrist_world(p,graph)-position).length>tolerance for p in plans):
                    raise ValueError('Calibrated arms could not maintain wrist target; reposition performers or adjust poles')
        for i,p in enumerate(plans):
            out=p['source'].copy(); outputs.append(out); out.name=p['source'].name+' / Partner Reach'
            bag=action_get_channelbag_for_slot(out,out.slots[0])
            for bone in p['chain']:
                prop='rotation_quaternion' if bone.rotation_mode=='QUATERNION' else 'rotation_euler'
                replace_vector(bag,bone.path_from_id(prop),frames,values[i][bone.name])
            out['figden_partner_contact_frame']=center
            out['figden_partner_contact_hold']=hold
        cleanup(); target=None
        for p,out in zip(plans,outputs):
            p['source'].use_fake_user=True; out.use_fake_user=True
            p['ad'].action=out; p['ad'].action_slot=out.slots[0]
        worst=0.; separation=0.
        for f in range(center,center+hold+1):
            scene.frame_set(f); graph=context.evaluated_depsgraph_get()
            w=[wrist_world(p,graph) for p in plans]
            worst=max(worst,*[(p-position).length for p in w])
            separation=max(separation,(w[0]-w[1]).length)
        if worst>tolerance: raise ValueError('Baked wrist contact failed validation; originals restored')
        s.motion=outputs[0].name
        return {'before':before,'after':separation,'error':worst,'frame':center,'hold':hold,'tolerance':tolerance}
    except Exception:
        for i,(p,out) in enumerate(zip(plans,outputs)):
            if p['ad'].action==out:
                p['ad'].action=p['source']; p['ad'].action_slot=p['slot']
            p['source'].use_fake_user=old_fakes[i]
            bpy.data.actions.remove(out)
        s.motion=old_motion
        raise
    finally:
        if target or constraints: cleanup()
        scene.frame_set(old_frame[0],subframe=old_frame[1])

class FIGDEN_OT_partner_reach(bpy.types.Operator):
    bl_idname='figden.partner_reach'
    bl_label='Bake Shared Wrist Contact'
    bl_options={'REGISTER','UNDO'}
    def execute(self,context):
        try:
            r=reach(context,selected_rigs(context))
            lines=['FIGDEN PARTNER WRIST CONTACT — calibrated two-arm reach',
                f"Contact frame: {r['frame']}; hold {r['hold']} frames",
                f"Original wrist separation: {r['before']:.4f}; maximum baked hold separation: {r['after']:.4f}",
                f"Maximum target error: {r['error']:.4f}; tolerance: {r['tolerance']:.4f}",
                'Original Actions retained. Contact refers to the wrist joint, not fingers or palm orientation. Inspect elbow bending and mesh intersections.']
            name=report_text(context.scene,'Partner Contact',lines)
            self.report({'INFO'},f'Baked shared wrist contact; see {name}')
            return {'FINISHED'}
        except Exception as exc:
            self.report({'ERROR'},str(exc)); return {'CANCELLED'}

class FIGDEN_PT_interaction(bpy.types.Panel):
    bl_label='Character Interaction & Mesh Review'
    bl_idname='FIGDEN_PT_interaction'
    bl_space_type='VIEW_3D'
    bl_region_type='UI'
    bl_category='FIGDEN'
    bl_options={'DEFAULT_CLOSED'}
    def draw(self,context):
        s=context.scene.figden_settings; l=self.layout
        l.prop(s,'character')
        l.prop(s,'interaction_hand_a'); l.prop(s,'interaction_hand_b')
        l.prop(s,'interaction_target')
        l.prop(s,'interaction_approach'); l.prop(s,'interaction_hold'); l.prop(s,'interaction_tolerance')
        l.label(text='Select two calibrated FK armatures; playhead = contact')
        l.operator('figden.partner_reach')
        l.separator()
        l.prop(s,'mesh_collision_step'); l.operator('figden.mesh_collision_review')
        if s.mesh_collision_summary: l.label(text=s.mesh_collision_summary)

CLASSES=(FIGDEN_OT_partner_reach,FIGDEN_PT_interaction)
