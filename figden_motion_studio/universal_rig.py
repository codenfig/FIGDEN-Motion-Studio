"""Semantic humanoid mapping. Never renames bones or guesses ambiguous matches."""
import json
import re
from mathutils import Quaternion, Vector

OVERRIDE='figden_semantic_mapping'
FK_STATE='figden_fk_constraint_state'
ALIASES={
    'root': ('pelvis','hips','root','hip'),
    'spine05': ('spine05','spine','lower_spine'),
    'spine03': ('spine03','chest','spine1','upper_spine'),
    'spine01': ('spine01','upper_chest','spine2'),
    'neck01': ('neck01','neck'),
    'head': ('head',),
    'jaw': ('jaw',),
}
for side,word in (('L','Left'),('R','Right')):
    for native,figden,mixamo in (
        ('clavicle','shoulder','Shoulder'),('upperarm01','upper_arm','Arm'),
        ('lowerarm01','forearm','ForeArm'),('wrist','hand','Hand'),
        ('upperleg01','thigh','UpLeg'),('lowerleg01','shin','Leg'),
        ('foot','foot','Foot'),('toe1-1','toe','ToeBase')):
        ALIASES[native+'.'+side]=(native+'.'+side,figden+'.'+side,word+mixamo,
            figden+'_'+side,side+'_'+figden,word+'_'+figden)
    for i,finger in enumerate(('thumb','index','middle','ring','little'),1):
        for j in (1,2,3):
            mix='Pinky' if finger=='little' else finger.title()
            ALIASES[f'finger{i}-{j}.{side}']=(f'finger{i}-{j}.{side}',
                f'finger_{finger}.{j:02d}.{side}',f'{word}Hand{mix}{j}')

BODY_REQUIRED=('root','spine05','head')+tuple(
    n+'.'+s for s in ('L','R') for n in ('upperarm01','lowerarm01','upperleg01','lowerleg01','foot'))
DANCE_ROLES=('root','spine05','spine03','spine01','head')+tuple(
    n+'.'+s for s in ('L','R') for n in ('upperleg01','lowerleg01','foot','clavicle','upperarm01','lowerarm01','wrist'))

def normalized(name):
    key=re.sub(r'[^a-z0-9]','',name.rsplit(':',1)[-1].lower())
    return key[9:] if key.startswith('mixamorig') else key

def resolve(rig, overrides=None):
    """Return canonical MPFB semantic role -> actual bone name (one-to-one)."""
    if rig.type!='ARMATURE':
        raise ValueError('Select an armature')
    names=set(rig.pose.bones.keys())
    if overrides is None:
        overrides=json.loads(rig.get(OVERRIDE,'{}'))
    if not isinstance(overrides,dict) or any(k not in ALIASES or not isinstance(v,str) or v not in names for k,v in overrides.items()):
        raise ValueError('Invalid semantic mapping: use listed roles and existing bone names')
    if len(set(overrides.values()))!=len(overrides):
        raise ValueError('A bone cannot be mapped to more than one role')
    result=dict(overrides)
    used=set(result.values())
    lookup={}
    for name in names:
        lookup.setdefault(normalized(name),[]).append(name)
    for role,aliases in ALIASES.items():
        if role in result: continue
        if role=='root' and 'upperarm01.L' in names and 'root' in names:
            aliases=('root',)+tuple(a for a in aliases if a!='root')
        for alias in aliases:
            matches=[alias] if alias in names else lookup.get(normalized(alias),[])
            matches=[n for n in matches if n not in used]
            if len(matches)==1:
                result[role]=matches[0]
                used.add(matches[0])
                break
    return result

def require(mapping,roles):
    missing=[n for n in roles if n not in mapping]
    if missing:
        raise ValueError('Unmapped humanoid roles: '+', '.join(missing)+'; open Universal Rig Compatibility')

def family(rig,mapping=None):
    mapping=resolve(rig) if mapping is None else mapping
    if mapping.get('upperarm01.L')=='upperarm01.L': return 'MPFB'
    if mapping.get('upperarm01.L')=='upper_arm.L': return 'FIGDEN'
    if normalized(mapping.get('upperarm01.L',''))=='leftarm': return 'Mixamo'
    return 'Custom humanoid'

def travel_bone(rig,mapping=None):
    mapping=resolve(rig) if mapping is None else mapping
    hip=rig.pose.bones.get(mapping.get('root',''))
    if not hip: return None
    # Prefer an explicit ancestor root control, otherwise the mapped hip.
    parent=hip
    while parent.parent: parent=parent.parent
    return parent if normalized(parent.name)=='root' else hip

def ik_tip(rig,role,mapping=None):
    mapping=resolve(rig) if mapping is None else mapping
    # Native MPFB has split lower limbs; the distal segment ends at ankle/wrist.
    distal=role.replace('01','02')
    if mapping.get(role)==role and distal in rig.pose.bones:
        return rig.pose.bones[distal]
    return rig.pose.bones.get(mapping.get(role,''))

def active_ik(rig):
    return [(b,c) for b in rig.pose.bones for c in b.constraints
            if c.type=='IK' and not c.mute and c.influence>0]

def require_fk(rig,bones=None):
    """Refuse active constraints that would override authored FK curves."""
    selected=None if bones is None else {b.name for b in bones}
    for b,c in active_ik(rig):
        chain=b
        count=0
        while chain and (not c.chain_count or count<c.chain_count):
            if selected is None or chain.name in selected:
                raise ValueError('Active IK on '+b.name+'; use Universal Rig > Switch to FK for motion, or disable calibrated IK')
            chain=chain.parent
            count+=1
    for b in rig.pose.bones:
        if selected is not None and b.name not in selected: continue
        if any(not c.mute and c.influence>0 and c.type!='IK' for c in b.constraints):
            raise ValueError('Active constraint on '+b.name+'; use an FK control mapping or disable the overriding constraint')

def preset_tracks(rig,tracks,mapping=None):
    mapping=resolve(rig) if mapping is None else mapping
    result=[]
    missing=[]
    for role,axis,angles in tracks:
        if role in mapping:
            result.append((role,mapping[role],axis,angles))
        elif role.startswith('finger1-3.') or role.startswith('clavicle.') or role=='neck01':
            missing.append(role)  # optional anatomy (two-joint thumb, shoulder, neck)
        else:
            raise ValueError('Missing required motion role: '+role)
    if not result: raise ValueError('No compatible bones for this motion')
    return result,missing

def rotation_offset(bone,role,axis,angle,native):
    # Retain legacy MPFB local axes. Other rigs use rest-orientation-aware
    # armature axes for flex/sway and local long-axis twist/finger curls.
    vec=Vector(tuple(float(a==axis) for a in 'XYZ'))
    if not native and not role.startswith('finger') and axis!='Y':
        if axis=='Z' and role.startswith(('upperarm','lowerarm','clavicle')):
            vec=Vector((0,1,0))
        vec=bone.bone.matrix_local.to_quaternion().inverted() @ vec
    return Quaternion(vec,angle)

def switch_fk(rig):
    if FK_STATE in rig:
        raise ValueError('FK switch already active; restore original IK first')
    constraints=active_ik(rig)
    if not constraints: return 0
    # Mute only IK constraints, leaving targets, influence, drivers and pole settings intact.
    # Dynamic foot locks should be removed with their owning operator instead.
    if any(c.name=='FIGDEN Dynamic Foot Lock' for _,c in constraints):
        raise ValueError('Remove dynamic foot locks before switching to FK')
    state=[(b.name,c.name,c.mute) for b,c in constraints]
    rig[FK_STATE]=json.dumps(state)
    changed=[]
    try:
        for b,c in constraints:
            changed.append(c)
            c.mute=True
    except Exception:
        for c in changed: c.mute=False
        del rig[FK_STATE]
        raise
    return len(state)

def restore_ik(rig):
    state=json.loads(rig.get(FK_STATE,'[]'))
    missing=[]
    for name,con,muted in state:
        bone=rig.pose.bones.get(name)
        constraint=bone.constraints.get(con) if bone else None
        if constraint and constraint.type=='IK': constraint.mute=muted
        else: missing.append(name+'/'+con)
    if FK_STATE in rig: del rig[FK_STATE]
    return len(state)-len(missing),missing
