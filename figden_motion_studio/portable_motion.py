"""Store rest-frame semantic descriptors, not source meshes or source video."""
import math
import bpy
from mathutils import Quaternion, Euler, Vector
from bpy_extras.anim_utils import action_get_channelbag_for_slot
from .universal_rig import resolve, travel_bone

def profile(rig,action,slot):
    by_name={v:k for k,v in resolve(rig).items()}
    travel=travel_bone(rig)
    bag=action_get_channelbag_for_slot(action,slot)
    data={}
    for c in bag.fcurves:
        path,prop=c.data_path.rsplit('.',1)
        bone=rig.path_resolve(path)
        role=by_name.get(bone.name)
        if prop=='location' and travel==bone: role='travel'
        data[c.data_path]={'role':role,'name':bone.name,'mode':bone.rotation_mode,
                           'basis':list((rig.matrix_world @ bone.bone.matrix_local).to_quaternion())}
    height=max(b.head_local.z for b in rig.data.bones)-min(b.head_local.z for b in rig.data.bones)
    return {'paths':data,'height':height}

def targets(rig,descriptor):
    mapping=resolve(rig)
    travel=travel_bone(rig,mapping)
    result={}
    for path,entry in descriptor['paths'].items():
        prop=path.rsplit('.',1)[-1]
        role=entry['role']
        name=travel.name if role=='travel' and travel else mapping.get(role)
        # Unmapped anatomical channels are intentionally not guessed.
        bone=rig.pose.bones.get(name or '')
        if not bone or bone.rotation_mode=='AXIS_ANGLE' or prop not in ('rotation_euler','rotation_quaternion','location'):
            raise ValueError('Cannot transfer learned channel: '+path)
        if prop=='location' and (role!='travel' or bone.parent or bone.bone.use_connect):
            raise ValueError('Cross-rig translation needs an unconnected top-level root/hip')
        result[path]=(bone,prop,entry)
    return result

def compatible(rig,meta):
    # Old assets remain eligible for validation on load.
    descriptor=meta.get('rig_profile')
    if not descriptor: return True
    if matches_profile(rig,descriptor): return True
    try:
        targets(rig,descriptor)
        return True
    except (ValueError,KeyError,TypeError):
        return False

def matches_profile(rig,descriptor):
    """Check actual names, modes and rest orientation before reusing raw channels."""
    for path,entry in descriptor['paths'].items():
        try:
            bone=rig.path_resolve(path.rsplit('.',1)[0])
            if entry['mode']!=bone.rotation_mode or abs(Quaternion(entry['basis']).dot((rig.matrix_world @ bone.bone.matrix_local).to_quaternion()))<.99999:
                return False
        except (ValueError,KeyError,TypeError): return False
    return True

def convert(rig,action,descriptor):
    """Bake sampled semantic rotations into target rest frames, preserving the asset."""
    source=action_get_channelbag_for_slot(action,action.slots[0])
    plan=targets(rig,descriptor)
    lo,hi=action.frame_range
    if hi-lo>54000: raise ValueError('Learned clip exceeds portable bake limit')
    height=max(b.head_local.z for b in rig.data.bones)-min(b.head_local.z for b in rig.data.bones)
    ratio=height/max(float(descriptor['height']),1e-6)
    grouped={}
    for curve in source.fcurves:
        if curve.data_path not in plan: raise ValueError('Missing learned channel descriptor')
        grouped.setdefault(curve.data_path,{})[curve.array_index]=curve
    new=bpy.data.actions.new(action.name+' / Retargeted')
    try:
        slot=new.slots.new(id_type='OBJECT',name=rig.name)
        bag=new.layers.new('Semantic transfer').strips.new(type='KEYFRAME').channelbag(slot,ensure=True)
        frames=sorted({float(lo),float(hi),*range(math.ceil(lo),math.floor(hi)+1)})
        for path,curves in grouped.items():
            bone,prop,entry=plan[path]
            basis=(rig.matrix_world @ bone.bone.matrix_local).to_quaternion().inverted() @ Quaternion(entry['basis'])
            is_rot=prop.startswith('rotation_')
            target_prop=('rotation_quaternion' if bone.rotation_mode=='QUATERNION' else 'rotation_euler') if is_rot else 'location'
            n=4 if prop=='rotation_quaternion' else 3
            # Do not infer missing component values from an unrelated rest pose.
            if set(curves)!=set(range(n)): raise ValueError('Portable transfer requires complete vector channels: '+path)
            previous=None
            samples=[]
            for frame in frames:
                values=[curves[i].evaluate(frame) for i in range(n)]
                if is_rot:
                    q=Quaternion(values) if prop=='rotation_quaternion' else Euler(values,entry['mode']).to_quaternion()
                    if q.magnitude<1e-8: q=Quaternion()
                    q.normalize()
                    q=basis @ q @ basis.inverted()
                    if target_prop=='rotation_quaternion':
                        if previous is not None and q.dot(previous)<0: q.negate()
                        vals=q
                    else:
                        vals=q.to_euler(bone.rotation_mode,previous) if previous is not None else q.to_euler(bone.rotation_mode)
                    previous=vals.copy()
                else:
                    vals=(basis @ Vector(values))*ratio
                samples.append((frame,vals))
            for i in range(len(samples[0][1])):
                curve=bag.fcurves.new(bone.path_from_id(target_prop),index=i)
                curve.keyframe_points.add(len(samples))
                curve.keyframe_points.foreach_set('co',[v for frame,vals in samples for v in (frame,vals[i])])
                for k in curve.keyframe_points: k.interpolation='LINEAR'
                curve.update()
        for key in action.keys():
            if key.startswith('figden_') and key!='figden_semantic_mapping': new[key]=action[key]
        return new
    except Exception:
        bpy.data.actions.remove(new)
        raise
