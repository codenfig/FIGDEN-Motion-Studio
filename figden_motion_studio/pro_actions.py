"""Non-destructive action management for the validated anatomical rig."""
def _animation(scene, rig):
    if (scene.get("FIGDEN_VERSION") != "4.6" or
        scene.get("FIGDEN_CONTROL_RIG") != rig.name or
        rig.type != "ARMATURE" or len(rig.data.bones) != 594):
        raise ValueError("Expected V4.6 anatomical control rig")
    ad = rig.animation_data
    if ad is None or len(ad.drivers) != 74:
        raise ValueError("Native animation data missing")
    if ad.nla_tracks or ad.use_tweak_mode:
        raise ValueError("NLA workflows are not supported")
    return ad

def assign_action(scene, rig, action, slot_handle):
    ad = _animation(scene, rig)
    slots = [s for s in action.slots if s.handle == slot_handle and s.target_id_type == "OBJECT"]
    if len(slots) != 1:
        raise ValueError("Expected one compatible action slot")
    old, old_slot = ad.action, ad.action_slot
    try:
        ad.action = action
        ad.action_slot = slots[0]
        if ad.action != action or ad.action_slot != slots[0]:
            raise RuntimeError("Action assignment failed")
    except Exception:
        ad.action = old
        if old is not None:
            ad.action_slot = old_slot
        raise

def duplicate_action(scene, rig):
    import bpy
    ad = _animation(scene, rig)
    original, slot = ad.action, ad.action_slot
    if original is None or slot is None or len(original.slots) != 1:
        raise ValueError("Expected an active single-slot action")
    working = original.copy()
    try:
        assign_action(scene, rig, working, slot.handle)
    except Exception:
        if working.users == 0:
            bpy.data.actions.remove(working)
        raise
    original.use_fake_user = True
    return working

def detach_action(scene, rig):
    ad = _animation(scene, rig)
    if ad.action is not None:
        ad.action.use_fake_user = True
        ad.action = None
