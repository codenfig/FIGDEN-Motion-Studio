# Advanced animation reference

Open the FIGDEN sidebar in the 3D Viewport. Save a copy before modifying Actions, NLA tracks or constraints.

## Motion library
Choose a preset, duration, intensity and loop. Head Turn also exposes a local axis. Generate Motion creates an Action; Generate All Motions builds a combined sequence of 250 selectable presets and parameterized variants. Save Actions with fake user before switching or closing. Local axes and pose quality depend on the rig. Procedural walk, run, jump and dance are prototypes, not physically accurate locomotion.

## Motion capture and retargeting
Import a licensed FBX/BVH source. Select source and target armatures, map Mixamo names or supply target-to-source mapping JSON. Retarget Motion bakes rotations and optional root travel to a separate Action. Inspect the result, then apply the Action. Retargeting does not guarantee contact, scale or facial correspondence. Avoid active constraints that interfere with baking.

## Clip editor
Discover compatible Actions, add or duplicate rows, reorder, remove and set duration, speed and crossfade. Source start/end are frame offsets relative to Action start; zero end means original end. Timeline duration is nominal seconds divided by speed. Generate the arrangement; enable repeat to soundtrack end when needed. Save/load JSON schema 2 (schema 1 accepted). JSON references Action names; it does not embed animation data. Save the blend file too.

## Audio and beats
Use MP3 with manual BPM or 16-bit PCM WAV for tempo and amplitude analysis. Exact beat sequence uses BPM, phase and beats per clip with fractional frame boundaries. Beat markers are estimated grid markers, not a guarantee of musical onset accuracy. Seeded automatic choreography is reproducible for identical settings.

## Facial animation
Detect facial backend. Shape mode needs compatible mapped expression keys; MPFB bone mode uses experimental offsets. Install Rhubarb separately, choose executable and audio, optionally supply transcript, recognize mouth cues, then generate phoneme lip sync. Preview native mouth shapes and tune jaw, upper/lower lip, width, forward, tongue, timing offset and smoothing. Save/load calibration JSON. Layer expression, blink and gaze using compatible Actions. Speech recognition is not guaranteed to align sung lyrics.

## IK and foot locking
Create IK targets, calibrate poles and inspect limb bending. Static foot lock fixes targets; dynamic foot lock samples contact height and speed over the timeline and creates weighted constraints. Disable conflicting IK before applying dynamic locks. Tune thresholds and remove generated locks if feet freeze or knees twist. These are experimental contact corrections, not a full locomotion solver.

## Delivery
Preflight checks rig, bound mesh, animation, timeline and selected scene conditions. Character export supports FBX and GLB; soundtrack is not embedded. Export to a new filename, reimport into a clean scene and inspect motion. Use the Creative Studio MP4 workflow for video.
