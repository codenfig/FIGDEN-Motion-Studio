"""Non-destructive, experimental ankle contact correction."""
import bpy
import math
from .advanced import rig_for
from .facial import curves_action
from .universal_rig import resolve, ik_tip

TAG='FIGDEN Dynamic Foot Lock'

def remove(rig):
    for bone in rig.pose.bones:
        for con in list(bone.constraints):
            if con.name!=TAG or con.type!='IK':
                continue
            target=con.target
            con.driver_remove('influence')
            bone.constraints.remove(con)
            if target and target.get('figden_dynamic_owner')==rig.name:
                action=target.animation_data.action if target.animation_data else None
                bpy.data.objects.remove(target,do_unlink=True)
                if action and action.users==1 and action.use_fake_user:
                    action.use_fake_user=False
                    if action.users==0:
                        bpy.data.actions.remove(action)

class FIGDEN_OT_dynamic_lock(bpy.types.Operator):
    bl_idname='figden.dynamic_foot_lock'
    bl_label='Generate Dynamic Foot Locks'
    bl_options={'REGISTER','UNDO'}
    def execute(self,context):
        from . import _legacy_anatomical_guard
        if _legacy_anatomical_guard(context,self):
            return {'CANCELLED'}
        scene=context.scene
        s=scene.figden_settings
        rig=None
        original=scene.frame_current
        sub=scene.frame_subframe
        created=[]
        try:
            rig=rig_for(context)
            start,end=scene.frame_start,scene.frame_end
            if end-start>10000 or end-start<2:
                raise ValueError('Use a range of 3 to 10001 frames')
            fps=scene.render.fps/scene.render.fps_base
            plans=[]
            mapping=resolve(rig)
            for side in ('L','R'):
                bone=ik_tip(rig,'lowerleg01.'+side,mapping)
                base=bone.constraints.get('FIGDEN IK') if bone else None
                if not base or base.type!='IK' or not base.pole_target or base.influence!=0:
                    raise ValueError('Calibrate leg IK poles and disable existing IK first')
                if bone.constraints.get(TAG):
                    raise ValueError('Remove previous dynamic locks first')
                plans.append((bone,base,side,[]))
            for frame in range(start,end+1):
                scene.frame_set(frame)
                evaluated=rig.evaluated_get(context.evaluated_depsgraph_get())
                for bone,base,side,samples in plans:
                    if base.influence!=0:
                        raise ValueError('Existing IK must remain disabled throughout range')
                    ankle=evaluated.matrix_world @ evaluated.pose.bones[bone.name].tail
                    foot=evaluated.pose.bones.get(mapping.get('foot.'+side,''))
                    if not foot:
                        raise ValueError('Missing foot bone')
                    sole=min((evaluated.matrix_world @ foot.head).z,(evaluated.matrix_world @ foot.tail).z)
                    samples.append((ankle.copy(),sole))
            total=0
            for bone,base,side,samples in plans:
                flags=[]
                for i,(pos,z) in enumerate(samples):
                    prev=samples[max(0,i-1)][0]
                    nxt=samples[min(len(samples)-1,i+1)][0]
                    speed=(nxt-prev).length*fps/max(1,min(len(samples)-1,i+1)-max(0,i-1))
                    flags.append(z<=s.foot_ground+s.foot_height and speed<=s.foot_speed)
                runs=[]
                i=0
                while i<len(flags):
                    if not flags[i]:
                        i+=1
                        continue
                    j=i+1
                    while j<len(flags) and flags[j]:
                        j+=1
                    if j-i>=s.foot_min_frames:
                        runs.append((i,j))
                    i=j
                if not runs:
                    continue
                target=bpy.data.objects.new(TAG+' '+bone.name,None)
                created.append(target.name)
                context.collection.objects.link(target)
                target['figden_dynamic_owner']=rig.name
                target.empty_display_size=.05
                target.empty_display_type='SPHERE'
                # A separate target action stores both position and a driver weight.
                target['lock_weight']=0.0
                positions=[p.copy() for p,z in samples]
                weights=[0.0]*len(samples)
                for a,b in runs:
                    anchor=samples[a][0]
                    for k in range(a,b):
                        positions[k]=anchor.copy()
                        weights[k]=min(1.0,(k-a+1)/2,(b-k)/2)
                tracks={('location',axis):{start+k:p[axis] for k,p in enumerate(positions)} for axis in range(3)}
                tracks[('["lock_weight"]',0)]={start+k:w for k,w in enumerate(weights)}
                tracks[('["lock_weight"]',0)][start-1]=0.0
                tracks[('["lock_weight"]',0)][end+1]=0.0
                action=curves_action(target,TAG+' '+bone.name,tracks,'OBJECT')
                ad=target.animation_data_create()
                ad.action=action
                ad.action_slot=action.slots[0]
                con=bone.constraints.new('IK')
                con.name=TAG
                con.target=target
                con.pole_target=base.pole_target
                con.pole_subtarget=base.pole_subtarget
                con.pole_angle=base.pole_angle
                con.chain_count=base.chain_count
                con.use_stretch=False
                driver=con.driver_add('influence').driver
                driver.type='AVERAGE'
                var=driver.variables.new()
                var.name='weight'
                var.type='SINGLE_PROP'
                var.targets[0].id=target
                var.targets[0].data_path='["lock_weight"]'
                total+=len(runs)
            if not total:
                raise ValueError('No contacts detected; adjust ground, height and speed thresholds')
            self.report({'INFO'},f'{total} contact intervals; inspect ankle sliding and knees')
            return {'FINISHED'}
        except Exception as exc:
            if rig and created:
                remove(rig)
                for name in created:
                    obj=bpy.data.objects.get(name)
                    if obj:
                        bpy.data.objects.remove(obj,do_unlink=True)
            self.report({'ERROR'},str(exc))
            return {'CANCELLED'}
        finally:
            scene.frame_set(original,subframe=sub)

class FIGDEN_OT_remove_dynamic_lock(bpy.types.Operator):
    bl_idname='figden.remove_dynamic_foot_lock'
    bl_label='Remove Dynamic Foot Locks'
    bl_options={'REGISTER','UNDO'}
    def execute(self,context):
        from . import _legacy_anatomical_guard
        if _legacy_anatomical_guard(context,self):
            return {'CANCELLED'}
        try:
            remove(rig_for(context))
            return {'FINISHED'}
        except Exception as exc:
            self.report({'ERROR'},str(exc))
            return {'CANCELLED'}

def bake_calibrated(context,rig):
    """Evaluate independent ankle IK locks, then write local rotations to a copied Action."""
    from .expressive import active_clip,replace_vector,assign_copy
    from .universal_rig import require_fk
    from bpy_extras.anim_utils import action_get_channelbag_for_slot
    scene=context.scene
    ad,source,slot,lo,hi=active_clip(rig)
    if lo!=int(lo) or hi!=int(hi) or not 2<=hi-lo<=6000:
        raise ValueError('Bake requires an integer-frame Action of 3–6001 frames')
    if rig.constraints or ad.drivers: raise ValueError('Use a rig without object constraints or drivers')
    if any(c.name==TAG for b in rig.pose.bones for c in b.constraints): raise ValueError('Remove existing dynamic locks first')
    require_fk(rig)
    mapping=resolve(rig); chain={}
    for side in ('L','R'):
        tip=ik_tip(rig,'lowerleg01.'+side,mapping)
        base=tip.constraints.get('FIGDEN IK') if tip else None
        if not base or base.type!='IK' or not base.pole_target or base.influence!=0 or not 2<=base.chain_count<=4:
            raise ValueError('Calibrate a disabled leg IK with pole and explicit 2–4 bone chain for each foot')
        bone=tip
        for _ in range(base.chain_count):
            if not bone or bone.name==mapping.get('root') or bone.name in chain or bone.rotation_mode=='AXIS_ANGLE' or any(bone.lock_rotation):
                raise ValueError('IK chains must be independent unlocked Euler/quaternion leg bones excluding the root')
            chain[bone.name]=bone
            bone=bone.parent
    old=(scene.frame_start,scene.frame_end,scene.frame_current,scene.frame_subframe)
    frames=list(range(int(lo),int(hi)+1))
    output=None
    locks_started=False
    try:
        scene.frame_end=max(scene.frame_end,int(hi))
        scene.frame_start=int(lo); scene.frame_end=int(hi)
        if 'FINISHED' not in bpy.ops.figden.dynamic_foot_lock():
            raise ValueError('Unable to create calibrated contacts')
        locks_started=True
        values={name:[] for name in chain}
        previous={}
        for f in frames:
            scene.frame_set(f)
            e=rig.evaluated_get(context.evaluated_depsgraph_get())
            for name,bone in chain.items():
                pb=e.pose.bones[name]; parent=pb.parent
                if parent:
                    local=bone.bone.convert_local_to_pose(pb.matrix,bone.bone.matrix_local,parent_matrix=parent.matrix,
                        parent_matrix_local=parent.bone.matrix_local,invert=True)
                else:
                    local=bone.bone.convert_local_to_pose(pb.matrix,bone.bone.matrix_local,invert=True)
                loc,q,scale=local.decompose()
                if (loc-pb.location).length>0.001 or (scale-pb.scale).length>0.001:
                    raise ValueError('IK changed local translation or scale; rotation-only bake not safe for this rig')
                if not all(math.isfinite(v) for v in q): raise ValueError('Invalid evaluated IK pose')
                if bone.rotation_mode=='QUATERNION':
                    value=q
                    if name in previous and q.dot(previous[name])<0: value=-q
                else:
                    value=q.to_euler(bone.rotation_mode,previous[name]) if name in previous else q.to_euler(bone.rotation_mode)
                previous[name]=value.copy(); values[name].append(tuple(value))
        output=source.copy()
        output.name=source.name+' / Calibrated Foot Bake'
        bag=action_get_channelbag_for_slot(output,output.slots[0])
        for name,bone in chain.items():
            prop='rotation_quaternion' if bone.rotation_mode=='QUATERNION' else 'rotation_euler'
            replace_vector(bag,bone.path_from_id(prop),frames,values[name])
        output['figden_calibrated_foot_bake']=True
    except Exception:
        if output: bpy.data.actions.remove(output)
        raise
    finally:
        if locks_started: remove(rig)
        scene.frame_start=min(old[0],scene.frame_start)
        scene.frame_end=max(old[1],scene.frame_end)
        scene.frame_start=old[0]; scene.frame_end=old[1]
        scene.frame_set(old[2],subframe=old[3])
    try:
        assign_copy(context,rig,ad,source,output)
        return output
    except Exception:
        bpy.data.actions.remove(output); raise

class FIGDEN_OT_bake_calibrated_feet(bpy.types.Operator):
    bl_idname='figden.bake_calibrated_feet'
    bl_label='Bake Calibrated Per-Foot Correction'
    bl_options={'REGISTER','UNDO'}
    def execute(self,context):
        from . import _legacy_anatomical_guard
        if _legacy_anatomical_guard(context,self):
            return {'CANCELLED'}
        try:
            bake_calibrated(context,rig_for(context))
            self.report({'INFO'},'Baked independent ankle correction to copied Action; inspect knees and foot roll')
            return {'FINISHED'}
        except Exception as exc:
            self.report({'ERROR'},str(exc)); return {'CANCELLED'}

class FIGDEN_PT_locomotion(bpy.types.Panel):
    bl_label='Dynamic Locomotion'
    bl_idname='FIGDEN_PT_locomotion'
    bl_space_type='VIEW_3D'
    bl_region_type='UI'
    bl_category='FIGDEN'
    def draw(self,context):
        s=context.scene.figden_settings
        for prop in ('foot_ground','foot_height','foot_speed','foot_min_frames'):
            self.layout.prop(s,prop)
        self.layout.operator('figden.dynamic_foot_lock')
        self.layout.operator('figden.remove_dynamic_foot_lock')
        self.layout.operator('figden.bake_calibrated_feet')

CLASSES=(FIGDEN_OT_dynamic_lock,FIGDEN_OT_remove_dynamic_lock,FIGDEN_OT_bake_calibrated_feet,FIGDEN_PT_locomotion)


