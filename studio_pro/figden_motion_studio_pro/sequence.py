# SPDX-License-Identifier: GPL-3.0-or-later
"""Chain motions one after another as NLA strips with crossfades."""
from .motions import LIBRARY, generate

PREFIX = 'FIGDEN Sequence'


def tracks(rig):
    ad = rig.animation_data
    return [t for t in ad.nla_tracks if t.name.startswith(PREFIX)] if ad else []


def last_strip(rig):
    strips = [s for t in tracks(rig) for s in t.strips]
    return max(strips, key=lambda s: s.frame_end, default=None)


def add_strip(rig, key, fps, start, fade, **options):
    """Append a motion. It continues from where the previous one ended."""
    prev = last_strip(rig)
    place = (0.0, 0.0, 0.0)
    if prev:
        fade = min(fade, int((prev.frame_end - prev.frame_start) / 2))
        start = round(prev.frame_end) - fade
        place = tuple(prev.action.get('figden_end', place))
    action, _ = generate(rig, key, fps, start=start, place=place, **options)
    ad = rig.animation_data_create()
    ad.action = None        # an active Action would hide the sequence
    ad.use_nla = True
    track = ad.nla_tracks.new()
    track.name = f'{PREFIX} {len(tracks(rig)):02d}'
    strip = track.strips.new(LIBRARY[key].label, start, action)
    if hasattr(strip, 'action_slot') and strip.action_slot is None and action.slots:
        strip.action_slot = action.slots[0]
    strip.name = LIBRARY[key].label     # Blender 4.3 names strips after the Action
    strip.extrapolation = 'HOLD_FORWARD'
    if prev and fade > 0:
        length = strip.frame_end - strip.frame_start
        ease_in(strip, start, min(fade, length))
    return strip


def ease_in(strip, start, length):
    """Fade gently: a straight fade starts and stops the body with a jerk."""
    strip.use_animated_influence = True
    curve = strip.fcurves.find('influence')
    curve.keyframe_points.clear()
    curve.keyframe_points.add(2)
    for p, (f, v) in zip(curve.keyframe_points, ((start, 0), (start + length, 1))):
        p.co = f, v
        p.interpolation = 'BEZIER'
        p.handle_left_type = p.handle_right_type = 'FREE'
        p.handle_left, p.handle_right = (f - length * .45, v), (f + length * .45, v)
    curve.update()


def remove_last(rig):
    strip = last_strip(rig)
    if strip is None:
        return False
    for t in tracks(rig):
        if any(s == strip for s in t.strips):
            rig.animation_data.nla_tracks.remove(t)
            return True
    return False


def clear(rig):
    found = tracks(rig)
    for t in found:
        rig.animation_data.nla_tracks.remove(t)
    return len(found)
