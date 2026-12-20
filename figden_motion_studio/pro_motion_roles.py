"""Explicit motion roles for the pinned anatomical control rig."""
from .pro_actions import _animation

FK_ROLES = {
    "root": "root", "spine05": "hips", "spine03": "chest",
    "spine01": "spine.01", "head": "head",
}
for side in ("L", "R"):
    for role, control in (
        ("upperarm01", "upper_arm_fk"), ("lowerarm01", "forearm_fk"),
        ("wrist", "hand_fk"), ("clavicle", "shoulder"),
        ("upperleg01", "thigh_fk"), ("lowerleg01", "shin_fk"),
        ("foot", "foot_fk"), ("toe", "toe_fk"),
    ):
        FK_ROLES[role + "." + side] = control + "." + side

def resolve_anatomical_fk(scene, rig):
    """Resolve names only; does not certify IK state or transform compatibility."""
    _animation(scene, rig)
    missing = [name for name in FK_ROLES.values()
               if rig.pose.bones.get(name) is None]
    if missing:
        raise ValueError("Missing anatomical controls: " + ", ".join(missing))
    return dict(FK_ROLES)
