"""Visibility service for the validated V4.6 anatomical rig."""
import re
GROUPS=("Face","Hands","Feet","Secondary")
BODY={"Root","Torso","Head","Arm IK","Arm FK","Leg IK","Leg FK"}
NATIVE=BODY|{"Extra","Deform","Mechanism","Quick Rig"}
PRESETS={"Body":BODY,"Face":{"FIGDEN Face"},
         "Hands":{"FIGDEN Hands","Arm IK","Arm FK"},
         "Feet":{"FIGDEN Feet","Leg IK","Leg FK"},"Root":{"Root"},
         "Full Rig":BODY|{"FIGDEN "+k for k in GROUPS}}
def classify(name):
    if name.startswith(("finger","metacarpal")): return "Hands"
    if re.match(r"toe[1-5]-",name): return "Feet"
    if name.startswith(("jaw","special","oris","tongue","levator","eye","orbicularis","temporalis","oculi","risorius")): return "Face"
    return "Secondary"
def apply_preset(scene,rig,preset):
    if preset not in PRESETS: raise ValueError("Unknown visibility preset")
    if scene.get("FIGDEN_VERSION")!="4.6" or scene.get("FIGDEN_CONTROL_RIG")!=rig.name or rig.type!="ARMATURE" or rig.mode=="EDIT" or rig.data.users!=1:
        raise ValueError("Requires an unshared V4.6 anatomical control rig outside Edit Mode")
    cols=rig.data.collections
    names={c.name for c in rig.data.collections_all}
    if names!=NATIVE or len(rig.data.bones)!=594 or any(c.parent or c.is_solo for c in cols):
        raise ValueError("Unexpected collection layout or active solo")
    original=list(cols["Extra"].bones)
    groups={k:[b for b in original if classify(b.name)==k] for k in GROUPS}
    if [len(groups[k]) for k in GROUPS]!=[59,38,26,14] or any(len(b.collections)!=1 for b in original):
        raise ValueError("Unexpected anatomical membership")
    visibility={c.name:c.is_visible for c in cols}
    created=[]
    try:
        for k,bones in groups.items():
            c=cols.new("FIGDEN "+k)
            created.append(c)
            for b in bones:
                c.assign(b)
                cols["Extra"].unassign(b)
        for c in cols: c.is_visible=c.name in PRESETS[preset]
    except Exception:
        for b in original: cols["Extra"].assign(b)
        for c in reversed(created): cols.remove(c)
        for c in cols: c.is_visible=visibility[c.name]
        raise
    return visibility
def validate_partition(scene,rig,visibility):
    if scene.get("FIGDEN_CONTROL_RIG")!=rig.name or scene.get("FIGDEN_VERSION")!="4.6" or rig.type!="ARMATURE" or rig.mode=="EDIT" or rig.data.users!=1:
        raise ValueError("Unexpected rig")
    cols=rig.data.collections
    if set(visibility)!=NATIVE or {c.name for c in rig.data.collections_all}!=NATIVE|{"FIGDEN "+k for k in GROUPS}:
        raise ValueError("Unexpected collection layout")
    if list(cols["Extra"].bones) or any(c.parent or c.is_solo for c in cols):
        raise ValueError("Unexpected Extra membership or solo state")
    for k,n in zip(GROUPS,(59,38,26,14)):
        bones=list(cols["FIGDEN "+k].bones)
        if len(bones)!=n or any(classify(b.name)!=k or len(b.collections)!=1 for b in bones):
            raise ValueError("Unexpected partition membership")
    return cols

def restore_native(scene,rig,visibility):
    cols=validate_partition(scene,rig,visibility)
    for k in GROUPS:
        c=cols["FIGDEN "+k]
        for b in list(c.bones): cols["Extra"].assign(b)
        cols.remove(c)
    for c in cols: c.is_visible=visibility[c.name]


def switch_preset(scene,rig,preset,saved):
    if preset not in PRESETS: raise ValueError("Unknown visibility preset")
    cols=validate_partition(scene,rig,saved)
    before={c.name:c.is_visible for c in cols}
    try:
        for c in cols: c.is_visible=c.name in PRESETS[preset]
    except Exception:
        for c in cols: c.is_visible=before[c.name]
        raise
