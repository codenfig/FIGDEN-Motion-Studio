"""Sample evaluated world-space root motion without editing Actions."""
import math
from .pro_actions import _animation

def sample_root_motion(context, rig, frames):
    scene = context.scene
    ad = _animation(scene, rig)
    if ad.action is None or ad.action_slot is None:
        raise ValueError("Active slotted Action required")
    frames = tuple(float(f) for f in frames)
    if not frames or len(frames)>10000 or any(not math.isfinite(f) or abs(f)>100000 for f in frames):
        raise ValueError("Invalid sample range")
    if any(b<=a for a,b in zip(frames,frames[1:])):
        raise ValueError("Frames must be strictly increasing")
    if rig.pose.bones.get("root") is None:
        raise ValueError("Missing root control")
    previous = scene.frame_current, scene.frame_subframe
    result = []
    try:
        for f in frames:
            base = math.floor(f)
            scene.frame_set(base, subframe=f-base)
            context.view_layer.update()
            ev = rig.evaluated_get(context.evaluated_depsgraph_get())
            world = ev.matrix_world @ ev.pose.bones["root"].matrix
            if not result:
                inverse = world.inverted()
            delta = world @ inverse
            if any(not math.isfinite(v) for row in delta for v in row):
                raise ValueError("Non-finite root transform")
            result.append((f, delta.copy()))
    finally:
        scene.frame_set(previous[0], subframe=previous[1])
        context.view_layer.update()
    return result
