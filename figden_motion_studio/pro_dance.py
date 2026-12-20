"""Native procedural dance preview; no external rigging add-ons."""
import bpy
import math
from .pro_actions import _animation, assign_action
from .pro_motion_roles import resolve_anatomical_fk
from .pro_validation import validate_anatomical

def target(context):
    scene = context.scene
    if scene.get("FIGDEN_VERSION") != "4.6":
        return None
    rig = scene.objects.get(scene.get("FIGDEN_CONTROL_RIG", ""))
    selected = scene.figden_settings.character or context.active_object
    if rig and selected and selected.name in (rig.name, "Human", "Human.rig"):
        return rig
    return None

def generate(context, rig):
    from .dance import prepare_music, bake_dance
    scene = context.scene
    s = scene.figden_settings
    human = scene.objects.get("Human")
    validate_anatomical(scene, rig, human)
    ad = _animation(scene, rig)
    if rig.mode not in ("OBJECT", "POSE") or rig.data.pose_position != "POSE":
        raise ValueError("Use Object or Pose mode")
    old, slot = ad.action, ad.action_slot
    if old and not old.get("figden_anatomical_dance"):
        raise ValueError("Detach the existing action before generating anatomical dance")
    mapping = resolve_anatomical_fk(scene, rig)
    bones = {role: rig.pose.bones[name] for role,name in mapping.items()}
    if any(b.bone.use_deform or b.rotation_mode != "QUATERNION" for b in bones.values()):
        raise ValueError("Expected calibrated quaternion controls")
    switches = [rig.pose.bones[n] for n in ("hand_ik.L","hand_ik.R","foot_ik.L","foot_ik.R")]
    modes = [b["ik_fk"] for b in switches]
    saved = {b.name:b.matrix_basis.copy() for b in rig.pose.bones}
    timeline = (scene.frame_start,scene.frame_end,scene.frame_current,scene.frame_subframe,scene.sync_mode)
    settings = (s.motion,s.bpm,s.beat_phase)
    def snapshot():
        rig.update_tag()
        scene.objects["Human.rig"].update_tag()
        context.view_layer.update()
        obj = human.evaluated_get(context.evaluated_depsgraph_get())
        mesh = obj.to_mesh()
        try:
            pts = [obj.matrix_world @ v.co for v in mesh.vertices]
            if len(pts)!=13380 or not all(math.isfinite(x) for p in pts for x in p):
                raise ValueError("Unexpected evaluated geometry")
            return pts
        finally:
            obj.to_mesh_clear()
    before = snapshot()
    action = strip = None
    try:
        for b in switches:
            b["ik_fk"] = 0.0
        if max((a-b).length for a,b in zip(before,snapshot())) > .001:
            raise ValueError("FK switch changes current pose; use the neutral anatomical character")
        plan,strip = prepare_music(context)
        action = bake_dance(context,rig,(mapping,bones,None),plan,s.dance_seed)
        action["figden_anatomical_dance"] = True
        bag = action.layers[0].strips[0].channelbag(action.slots[0])
        for b in switches:
            curve = bag.fcurves.new(b.path_from_id('["ik_fk"]'),index=0)
            for f in (1,plan["end"]):
                curve.keyframe_points.insert(f,0).interpolation = "CONSTANT"
        assign_action(scene,rig,action,action.slots[0].handle)
        scene.frame_start,scene.frame_end = 1,plan["end"]
        scene.frame_set(1)
        snapshot()
        if len(ad.drivers)!=74:
            raise RuntimeError("Native drivers changed")
        if strip:
            strip.volume=s.dance_volume
            strip["figden_dance_audio"]=True
            scene.sync_mode="AUDIO_SYNC"
        s.motion,s.bpm,s.beat_phase=action.name,plan["bpm"],plan["phase"]
        if old: old.use_fake_user=True
        # Preserve previous sound strips, muting rather than deleting them.
        if strip:
            for other in scene.sequence_editor.strips:
                if other!=strip and other.get("figden_dance_audio",False):
                    other.mute=True
        return action
    except Exception:
        ad.action=old
        if old: ad.action_slot=slot
        if action: bpy.data.actions.remove(action)
        if strip: scene.sequence_editor.strips.remove(strip)
        scene.frame_start,scene.frame_end=timeline[:2]
        scene.sync_mode=timeline[4]
        scene.frame_set(timeline[2],subframe=timeline[3])
        for b,v in zip(switches,modes): b["ik_fk"]=v
        for n,m in saved.items(): rig.pose.bones[n].matrix_basis=m
        s.motion,s.bpm,s.beat_phase=settings
        context.view_layer.update()
        raise
