"""Read-only recognition of the tested Rigger control layout.

Recognition is structural, not proof of provenance or animation compatibility.
No dependency on Rigger imports and no pose or action writes.
"""
from math import isfinite

CONTROLS = {"pelvis": "hips", "chest": "chest", "head": "head",
            "jaw": "jaw", "root_probe": "root"}
SWITCHES = {}
for side in ("L", "R"):
    for role, name in (
        ("upper_arm_fk", "upper_arm_fk"), ("forearm_fk", "forearm_fk"),
        ("hand_ik", "hand_ik"), ("thigh_fk", "thigh_fk"),
        ("shin_fk", "shin_fk"), ("foot_ik", "foot_ik"),
        ("eye", "eye"), ("index_base", "finger2-1"),
    ):
        CONTROLS[f"{role}.{side}"] = f"{name}.{side}"
    for limb in ("hand", "foot"):
        SWITCHES[f"{limb}.{side}"] = f"{limb}_ik.{side}"

def inspect_rig(obj):
    """Return a control report or None for unsupported layouts."""
    if obj is None or getattr(obj, "type", None) != "ARMATURE":
        return None
    bones = obj.pose.bones
    for name in CONTROLS.values():
        bone = bones.get(name)
        if bone is None or bone.bone.use_deform:
            return None
    modes = {}
    for limb, name in SWITCHES.items():
        value = bones[name].get("ik_fk")
        if type(value) not in (int, float) or not isfinite(value) or not 0 <= value <= 1:
            return None
        modes[limb] = {"value": value, "mode": "FK" if value == 0 else "IK" if value == 1 else "BLEND"}
    return {"controls": dict(CONTROLS), "limbs": modes,
            "root_motion_verified": False, "snapping_verified": False}
