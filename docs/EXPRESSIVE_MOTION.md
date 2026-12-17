# FIGDEN Expressive Motion Studio — RC7

Open N > FIGDEN > Expressive Motion Studio. No online AI model or large GPU is required. Save a project backup first. The new features preserve RC5 rig mapping and RC6 AutoDirector.

## Motion prompts

Example: **Walk for 2 seconds, then wave left for 2 seconds, then celebrate for 2 seconds**. Kiswahili example: **Tembea 2 sekunde, kisha salimia kushoto 2 sekunde, halafu shangilia 2 sekunde**. The local parser supports known actions and explicit preset IDs; unsupported clauses produce an error rather than invent a motion. Durations are .25–60 seconds (at least four frames), 100 clauses and 30 minutes total. Omitting a duration uses the existing duration setting. Gentle/energetic or polepole/haraka keywords change cue strength. This is timed text-to-preset composition, not a trained generative text-to-motion model. Walk/run/jump remain the existing in-place prototypes.

## Emotion and timestamped lyrics

Set a manual emotion or enable Use timed lyrics and point to a user-provided UTF-8 LRC file. Tags such as `[00:12.50]` supply actual cue timing; metadata and optional LRC offset are supported. English and Kiswahili word lists suggest joy, love, sadness, anger, energy, calm or neutral. This is lexical matching, not translation, lyric transcription, lip-sync or a context-aware emotion classifier. Cue reports and actions contain timing/emotion categories rather than copied lyric text.

Generate a body Action first. Add Expressive Gestures copies the active single-slot/single-layer body Action, samples selected mapped upper-body rotation channels and adds bounded pose offsets. The original is kept; legs and root curves are not edited, although torso gestures may affect descendants visually. Active overriding constraints or NLA tracks must be resolved first. Manual cue timing starts at the current frame; lyrics start at the timeline start. Only overlapping cues are applied. Inspect poses; select the earlier Action to revert.

Create Facial Emotion Action is separate and does not overwrite body animation. Map facial shape keys in Facial Studio, or use an appropriate native MPFB facial rig. Missing features are reported; no jaw or facial bones are fabricated. For shape keys, use the existing Layer Selected Facial Shape-Key Action control (set current frame to the intended start; existing active facial Actions must be stashed). Bone facial actions require appropriate separate layering. Manual/lyric facial emotion does not replace Rhubarb phoneme lip-sync.

## Foot Contact Assist

Select a body Action and choose Stabilize Foot Contacts (Root Assist). The algorithm samples the evaluated feet, estimates near-ground low-speed contact runs, then applies bounded horizontal translation to the top-level mapped pelvis/root in a new copied Action. It preserves original keyframes on all other channels. It is a lightweight root-only stabilization, not full per-foot IK, ground collision, or a guarantee of no sliding. It may not work on connected hips, independently parented feet, constrained/driven rigs or actions with active NLA. Tune contact height/speed, strength and maximum root displacement relative to character height. Review both feet and use the original Action if the result is unsuitable. Existing calibrated dynamic IK foot locks remain available.

## Webcam Motion Capture (experimental)

Open Webcam Motion Capture, select the external Python executable containing OpenCV and MediaPipe Pose (see [Motion Learning](MOTION_LEARNING.md)), your target rig, camera index (normally 0) and 1–120 seconds recording duration. Confirm Capture Webcam Motion and allow macOS camera access when requested. After model initialization there is a 3-second warm-up; stand fully visible in the frame. Esc cancels. This is capture-to-animation, not real-time avatar streaming. The camera worker processes frames in memory and writes only a temporary landmark JSON; on success the existing video-pose learning pipeline saves the derived Action and library metadata, and the temporary directory is removed. No camera video file or audio recording is created. Hardware permission, lighting and pose visibility must be tested locally. A crash or forced termination can leave temporary landmark data; do not treat this as a secure-erasure guarantee.

## Neural dance synthesis

Add two to twenty example Actions with identical complete rotation channels to the Clip Editor. Euler and quaternion rotations are supported, including hemisphere continuity and normalized quaternion output. The seed makes training reproducible with the same inputs; the blend slider conditions the existing small NumPy neural network between indexed examples. Generate and review a separate Action. Save it to the permanent library if useful. This is experimental pose interpolation; it does not retain model weights, synthesize root motion, perform text-conditioned neural generation, or certify dance style.

## Regression tests

Run `python -m unittest discover -s tests -v` and the Blender 4.5 `tests/expressive_smoke.py` alongside existing tests. Actual macOS camera access, facial deformation, foot-contact realism and musical quality remain manual acceptance items.
