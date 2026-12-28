# RC8 — Performance Tools

All tools are in the existing **FIGDEN** sidebar in Blender 4.5.

## Persistent neural style models

1. Select an FK rig. Load 2–20 compatible Actions with identical complete rotation channels into the Clip Editor; choose a name and seed under Saved Neural Style Models.
2. Train & Save Style Model. The file in Documents/FIGDEN/MotionLibrary/assets stores phase-network weights, normalization bounds, quaternion references and a rig-basis signature, not source video or full training clips.
3. After restarting Blender, choose the saved model file, set blend and duration, and generate. The resulting Action is available to inspect, apply and save in the motion library. Blend interpolates the training example order; generation is deterministic for a saved model and settings. It does not learn root travel, physics, choreography semantics or arbitrary text prompts.
4. Library Backup / Restore includes model files in the schema-2 archive; RC8 can restore older schema-1 archives. Restore refuses corrupt files, inconsistent manifests and conflicting existing files. Earlier releases cannot restore schema-2 archives.

Use the original compatible rest rig and rotation modes. Store models only on a trusted local device; learned parameters may retain characteristics of the example motion. The model is not an anonymization guarantee.

## Live webcam pose preview (experimental)

Select external Python with OpenCV and MediaPipe (the same environment used for video learning). On macOS/Linux, select an unanimated FK rig in Object Mode; switch off playback and avoid active drivers/NLA. Set camera index and preview duration (1–120 seconds), then Start Live Webcam Preview. Confirm access if macOS asks for camera permission. Stand fully in frame. The worker transmits pose landmarks through a local pipe, and Blender updates the rig on its main thread at up to approximately 20 Hz. ESC or the duration limit restores the initial pose and releases the camera. No video, landmark file or Action is saved by preview. Use Capture Webcam Motion to retain a derived Action instead. Low visibility, occlusion, facing direction and camera latency can degrade results. This is single-camera pose approximation, not production motion capture. Preview currently blocks editing interactions in its Blender window while running.

## Group formations and spacing

Select 2–12 independent, unparented armatures in Object Mode (meshes bound to each rig must be parented to it). Choose Line, V, Grid, or Circle and spacing as a multiple of character height. Arrange Group Formation preserves the group center, Z and orientations. Existing compatible FK Actions are preserved; active NLA, object constraints/drivers and unsupported object-level animation are rejected. Review Group Spacing samples up to 301 timeline frames and flags close horizontal hip pairs using a configurable fraction of average height. It is an approximate proximity check, not mesh collision detection or dynamic avoidance; inspect arms, props, and fast excursions visually.

## Calibrated per-foot correction

The Dynamic Locomotion panel retains the temporary dynamic locks and now offers Bake Calibrated Per-Foot Correction. Select a single active Action on an FK rig with both FIGDEN leg IK constraints calibrated with pole targets, influence zero, explicit independent 2–4-bone chains. Set ground height, contact height/speed, minimum contact frames. Bake creates transient independent ankle targets during detected contacts, evaluates the leg IK and writes local rotations onto a copied Action; it removes generated locks and retains the original Action. The integer-frame Action must contain 3–6001 frames. Nonrotation changes or unsupported chains are rejected. Inspect knees, foot roll, ankle sliding and transitions after baking; the tool is not a guarantee of production-quality grounding.

## Acceptance checklist

- Train a model, restart, select it and generate at two blend values; check copied original and archive round-trip.
- Run webcam preview with permissions, verify pose responsiveness and ESC restoration, then close/reopen Blender. Confirm no camera footage is created.
- Arrange two or more rigged characters, verify bodies and meshes move together, then run spacing review throughout dance.
- On a calibrated actual character, compare original and baked Action (both ankles, knee bending, foot roll, corrective transitions).
- Verify music synchronization, quiet-section intensity and hip rhythm on the user's own project.
