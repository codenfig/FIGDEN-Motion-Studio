"""Experimental MPFB anatomical adapter for a fresh Rigger mapping.

Call only on a disposable build before saving. Caller must validate geometry,
dynamic inheritance and persistence. This is not an animation migration API.
"""
import math


def apply_anatomical_adapter(context, source, control, tolerance=1e-5):
    """Apply the V4.4 hybrid constraint layout to a fresh 163-bone source."""
    if not math.isfinite(tolerance) or tolerance <= 0:
        raise ValueError("Invalid tolerance")
    if source == control or source.type != "ARMATURE" or control.type != "ARMATURE":
        raise ValueError("Expected distinct armatures")
    if len(source.data.bones) != 163 or len(control.data.bones) != 594:
        raise ValueError("Unsupported anatomical rig layout")
    mapping = {}
    for bone in source.pose.bones:
        links = [c for c in bone.constraints if getattr(c, "target", None) == control]
        if not links:
            continue
        if len(links) != 3 or len(bone.constraints) != 3:
            raise ValueError("Unexpected constraint stack: " + bone.name)
        by_type = {c.type: c for c in links}
        if set(by_type) != {"COPY_LOCATION", "COPY_ROTATION", "COPY_SCALE"}:
            raise ValueError("Unexpected constraint types: " + bone.name)
        qr = control.pose.bones.get("QR-" + bone.name)
        if qr is None or any(c.subtarget != qr.name or c.mute or c.influence != 1 for c in links):
            raise ValueError("Unexpected mapping: " + bone.name)
        mapping[bone.name] = by_type
    if len(mapping) != 162 or not {"eye.L", "eye.R"} <= mapping.keys():
        raise ValueError("Incomplete mapping")
    def update():
        control.update_tag()
        source.update_tag()
        context.view_layer.update()
    # This API intentionally requires a disposable build: errors after this
    # point must cause the caller to discard the build without saving.
    for links in mapping.values():
        rotation = links["COPY_ROTATION"]
        rotation.owner_space = "LOCAL"
        rotation.target_space = "LOCAL_OWNER_ORIENT"
    update()
    for name in ("eye.L", "eye.R"):
        eye = source.pose.bones[name]
        qr = control.pose.bones["QR-" + name]
        links = mapping[name]
        for constraint in links.values():
            constraint.mute = True
        update()
        child = eye.constraints.new("CHILD_OF")
        child.name = "FIGDEN Calibrated Eye"
        child.influence = 0.0
        child.target = control
        child.subtarget = qr.name
        child.owner_space = "WORLD"
        child.target_space = "WORLD"
        child.inverse_matrix = (control.matrix_world @ qr.matrix).inverted()
        child.influence = 1.0
        update()
        offset = ((source.matrix_world @ eye.matrix).translation -
                  (control.matrix_world @ qr.matrix).translation).length
        if not math.isfinite(offset) or offset > tolerance:
            raise ValueError("Eye rest offset exceeds tolerance: " + name)
        location = links["COPY_LOCATION"]
        location.owner_space = location.target_space = "WORLD"
        location.use_x = location.use_y = location.use_z = True
        location.use_offset = False
        location.influence = 1.0
        eye.constraints.move(list(eye.constraints).index(location), len(eye.constraints)-1)
        location.mute = False
        update()
    return {"mapped_bones": len(mapping), "corrected_eyes": 2,
            "runtime_validated": False}
