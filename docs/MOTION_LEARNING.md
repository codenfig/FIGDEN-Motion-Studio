# FIGDEN Motion Learning
Author: Michael Baltazar Chambi

## Setup
Use Blender 4.5 LTS and a compatible mapped humanoid rig. Set the external Python executable in FIGDEN. In a separate Python 3.11 environment install numpy<2, mediapipe==0.10.21 and opencv-contrib-python==4.11.0.86. Verify wheel availability for your platform. Install FFmpeg and ensure it is visible in Blender and the worker PATH.

## Learn and reuse
Select the target rig, choose a category and source BPM. Learn Dancing Video extracts landmarks locally and saves an Action. Learn Multiple Dancing Videos processes up to 100 videos sequentially; Esc cancels remaining work. Reconstruction runs on Blender's main thread. Original footage is not copied. Temporary pose JSON and decoded audio are removed on normal cleanup. A crash can leave temporary files.
For Mixamo, use Learn Multiple Mixamo FBX Files in Object Mode. Each file must contain one animated armature. Review mapping and root translation settings. Imported objects are removed after each attempt; orphan datablocks may remain. Use only assets you have rights to use.
Automatic source tempo is estimated from video audio when FFmpeg is available; otherwise the entered BPM is used. FBX has no soundtrack tempo inference. Suggest Dance Category uses labelled examples and energy/BPM similarity; review before saving.

## Persistent assets and feedback
Assets are stored under ~/Documents/FIGDEN/MotionLibrary/assets as paired UUID .blend and JSON files. Prefer and Less often update bounded preference scores used by matching. Backup creates a ZIP with checksums; Restore merges without overwriting conflicts. Use only trusted backups: checksums detect corruption, not malicious content. Backups include preferences but not source footage or project files.

## Perform
Choose a category and WAV or MP3 soundtrack, then Match Learned Dance to Song. Review generated NLA clips, speed and transitions. For foot correction first calibrate leg IK poles and set existing IK influence to zero; use Correct Learned Dance Foot Contact. Review sliding and contact thresholds. Root travel from video is approximate screen-plane displacement, not metric 3D motion.

## Experimental neural synthesis
Add 2–20 compatible Euler or quaternion Actions with identical complete rotation channels to the Clip Editor. Set duration and choose Experimental Neural Dance Synthesis in FIGDEN. A small NumPy phase-conditioned neural network fits sampled rotations and interpolates example indices using the Neural example blend setting (0–1). It creates a separate Action for review; save manually if suitable. Quaternion samples are aligned and normalized. For one-off synthesis, model weights are not retained. RC8 also supports explicit Train & Save Style Model with local weights, validated rig profile and backup support; see [RC8 Performance Tools](PERFORMANCE_RC8.md). This is not a music-conditioned generative model, does not reconstruct root translation or foot contacts, and has no demonstrated genre generalization.

## Acceptance checklist
- Register all operators and run existing 250-preset smoke tests.
- Save, reload, back up and restore a motion; reject conflicting or corrupt archives.
- Rate a motion and verify preference survives restart.
- Learn a short licensed video, then batch two videos and cancel a third.
- Import two Mixamo FBX examples; inspect mapping, motion and cleanup.
- Analyze equivalent PCM WAV and MP3; compare estimated BPM.
- Match a full song; inspect speed changes, NLA boundaries, foot contact and audio sync.
- Train neural experiment on compatible examples; inspect generated Action for artifacts.
- Export FBX/GLB and render a complete MP4 on target hardware.
- Verify no original video is copied into the permanent library.

Automated smoke tests do not establish visual quality or Intel macOS compatibility. Keep release-candidate status until these checks pass.


For cross-rig learning and portable motion descriptors, see [Universal Rig Compatibility](UNIVERSAL_RIG.md).


RC7 can also capture pose through the local webcam worker: see [Expressive Motion Studio](EXPRESSIVE_MOTION.md). No camera footage file is written.
