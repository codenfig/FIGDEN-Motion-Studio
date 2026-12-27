# SPDX-License-Identifier: GPL-3.0-or-later
"""Recognise humanoid skeletons, whatever their bones are called.

Works out which bone is the hips, chest, left forearm and so on, for FIGDEN,
MPFB (default, game engine, CMU, Mixamo, Rigify), Mixamo, Unreal and most BVH
naming schemes. Hips and chest are found from the hierarchy, not from names.
"""
import re
from mathutils import Matrix, Vector

SIDES = ('L', 'R')
LIMBS = ('clavicle', 'upper_arm', 'forearm', 'hand', 'thigh', 'shin', 'foot', 'toe')
OPTIONAL = {'clavicle.L', 'clavicle.R', 'toe.L', 'toe.R'}
SLOTS = ('hips', 'chest', 'head') + tuple(f'{b}.{s}' for s in SIDES for b in LIMBS)

# Normalised names (lower case, no separators, side removed). First match wins.
ALIASES = {
    'head': ('head', 'spine006'),
    'clavicle': ('clavicle', 'collar', 'shoulder', 'shoulder01'),
    'upper_arm': ('upperarm', 'upperarm01', 'uparm', 'arm', 'shldr'),
    'forearm': ('forearm', 'lowerarm', 'lowerarm01', 'lowarm', 'elbow'),
    'hand': ('hand', 'wrist'),
    'thigh': ('thigh', 'upleg', 'upperleg', 'upperleg01'),
    'shin': ('shin', 'calf', 'lowerleg', 'lowerleg01', 'lowleg', 'leg', 'knee'),
    'foot': ('foot', 'ankle'),
    'toe': ('toe', 'toebase', 'ball', 'toes', 'toe0'),
}
_FINGER = re.compile(r'(?:hand|f)?(?:(thumb)|(index|middle|ring|pinky|little)|finger(\d))(\d+)$')


def split_side(name):
    """'mixamorig:LeftArm' -> ('arm', 'L');  'upper_arm.L' -> ('upperarm', 'L')."""
    base = name.split(':')[-1]
    side = None
    m = re.match(r'^(left|right)[ ._-]*(.+)$', base, re.I)
    if m:
        side, base = m.group(1)[0].upper(), m.group(2)
    else:
        m = re.match(r'^(.+?)[ ._-]+(l|r|left|right)$', base, re.I)
        if m:
            base, side = m.group(1), m.group(2)[0].upper()
        else:
            m = (re.match(r'^(l|r)[ ._-]+(.+)$', base, re.I)
                 or re.match(r'^([LRlr])([A-Z].+)$', base))
            if m:
                side, base = m.group(1).upper(), m.group(2)
    return re.sub(r'[^a-z0-9]', '', base.lower()), side


def _ancestors(bone):
    out = [bone]
    while out[-1].parent:
        out.append(out[-1].parent)
    return out


def _common_ancestor(bones):
    chains = [_ancestors(b) for b in bones]
    names = [{b.name for b in c} for c in chains[1:]]
    return next((b for b in chains[0] if all(b.name in n for n in names)), None)


def auto_map(rig):
    """Return {slot: bone name}; slots that cannot be recognised are left out."""
    bones = rig.data.bones
    index = {}
    for b in bones:
        index.setdefault(split_side(b.name), b.name)
    found = {}
    for part, names in ALIASES.items():
        for side in ((None,) if part == 'head' else SIDES):
            hit = next((index[(n, side)] for n in names if (n, side) in index), None)
            if hit:
                found[part if side is None else f'{part}.{side}'] = hit
    for side in SIDES:
        # Some naming schemes call the upper arm "shoulder": never use a bone twice.
        if found.get(f'clavicle.{side}') == found.get(f'upper_arm.{side}'):
            found.pop(f'clavicle.{side}', None)

    def get(*slots):
        return [bones[found[s]] for s in slots if s in found]

    arms, legs = get('upper_arm.L', 'upper_arm.R'), get('thigh.L', 'thigh.R')
    head = get('head')
    if head and len(legs) == 2:
        hips = _common_ancestor(legs + head)
        if hips:
            found['hips'] = hips.name
    if head and len(arms) == 2:
        chest = _common_ancestor(arms + head)
        if chest and chest.name != found.get('hips'):
            found['chest'] = chest.name
    return found


def get_map(rig):
    """Automatic map with the user's manual corrections on top."""
    found = auto_map(rig)
    for item in getattr(rig, 'figden_pro_bones', ()):
        if item.bone and item.name in SLOTS and item.bone in rig.data.bones:
            found[item.name] = item.bone
    return found


def missing_slots(mapping):
    return [s for s in SLOTS if s not in mapping and s not in OPTIONAL]


def check_rig(rig):
    """Return the bone map, or raise ValueError with something the user can act on."""
    if rig is None or rig.type != 'ARMATURE':
        raise ValueError('Select a character with a rig first')
    if any(b.name.startswith('ORG-') for b in rig.data.bones):
        raise ValueError('This is a generated Rigify control rig. '
                         'Use the MPFB default rig or the Rigify metarig instead')
    mapping = get_map(rig)
    missing = missing_slots(mapping)
    if missing:
        raise ValueError('Bones not recognised: ' + ', '.join(missing)
                         + '. Set them in the Bone Mapping panel')
    return mapping


def find_fingers(rig):
    """[(bone name, side, 'index' or 'other')]; thumbs are left alone."""
    out = []
    for b in rig.data.bones:
        base, side = split_side(b.name)
        m = _FINGER.match(base)
        if not (m and side) or m.group(1):
            continue
        # MPFB default: finger2-1 normalises to finger21; finger1-x is the thumb.
        if m.group(3) == '1':
            continue
        if 1 <= int(m.group(4)) <= 3:
            index = m.group(2) == 'index' or m.group(3) == '2'
            out.append((b.name, side, 'index' if index else 'other'))
    return out


def _snap(v):
    axis = max(range(3), key=lambda i: abs(v[i]))
    out = Vector((0, 0, 0))
    out[axis] = 1.0 if v[axis] > 0 else -1.0
    return out


def body_axes(rig, mapping):
    """Matrix from body space (X = character's left, -Y = forward, Z = up) to armature space."""
    bones = rig.data.bones

    def head(slot):
        return bones[mapping[slot]].head_local

    up = _snap(head('head') - (head('foot.L') + head('foot.R')) / 2)
    left = head('thigh.L') - head('thigh.R')
    left = _snap(left - up * left.dot(up))
    return Matrix((left, up.cross(left), up)).transposed()
