# FIGDEN Motion Studio — User manual

Version 1.0.0-rc.7 | Blender 4.5 LTS | Release candidate

![Workflow](images/workflow.svg)

## 1. Start here

Install using [Installation](INSTALLATION.md). Open a saved copy of your character project, switch to Object Mode, press N in the 3D Viewport and choose **FIGDEN**. All tools share this sidebar tab. Save incremental backups before generating or replacing animation.

## 2. Character

Select an MPFB humanoid armature in Character, or select its mesh and click Detect Character. Validate Rig reports deform bones and, when a binding mesh is selected, weighted vertices and armature modifier status. An unrigged mesh can use Create Basic Humanoid Rig and Bind with Automatic Weights in the advanced tab, but the basic rig lacks full MPFB anatomy. Inspect deformation before continuing.

## 3. Animation and music

Choose an animation source:
- Dance: select Afrobeats, Hip Hop, Amapiano, Dancehall, Pop, Slow Groove, Freestyle or Stage. Adjust hip, arms, feet and bounce. These are procedural variations, not recorded dance performances.
- Clips: prepare compatible Actions in the advanced choreography editor first.
- Existing: preserve current animation and soundtrack.

For Dance or Clips, enable full soundtrack, choose a local MP3 or WAV and set volume and BPM. Automatic tempo analysis requires supported PCM WAV; use manual BPM for MP3. Without music, set duration for procedural dance; clip arrangement duration is determined by the editor. Generate animation and scrub the timeline. Existing animation mode does not import a new soundtrack. Avoid unrelated active NLA layers or IK constraints when generating new motion; save them before disabling.

## 4. Stage and camera

Choose Studio, Concert or Cinematic lighting. Select Static, Orbit, Dolly, Pan or Zoom camera movement. Enable automatic camera cuts if desired. Reactive lighting supports Off, BPM pulse and WAV amplitude. For WAV amplitude choose a valid PCM WAV in the audio field. Disable fog for initial tests. Build Music Video Studio creates a tagged collection with floor, platform, backdrop, target, three cameras and three lights. Rebuilding replaces the previous generated studio; do not put personal objects inside that collection. Inspect camera view using Numpad 0 or View > Cameras > Active Camera. Existing camera markers can affect framing.

![Stage](images/stage.svg)

## 5. Prepare and render

Choose landscape or portrait, Draft (50%), Standard (75%) or Cinematic (100%) resolution, and a new output filename in an existing directory. Landscape base is 1920 x 1080; portrait base is 1080 x 1920. Save the blend file first. Click Prepare Complete Music Video and confirm. This runs animation generation (unless Existing), stage construction, output setup and preflight. Earlier steps can remain if a later step fails; reopen a backup if necessary.

Review Validate output in the Blender Text Editor under FIGDEN Production Report. Resolve errors and missing soundtrack warnings. Preview camera, movement, facial timing, sound and cuts. Save a separate draft project and render a short frame range before restoring the full range. Click Render Final MP4 and confirm. Blender renders H.264 video with AAC audio. Wait until completion; inspect the actual MP4 in a media player. Do not assume a canceled render is complete. Use a new filename for each attempt. Render time depends on hardware, scene complexity and frame count.

## 6. Example project

For a 30-second test, use a compatible MPFB rig, Dance / Afrobeats, music disabled, duration 30 seconds, 120 BPM, Concert lighting, Orbit camera, beat reactive lighting, fog off, landscape Draft. Choose a new absolute MP4 path. Prepare, inspect, save and render. For a full song enable soundtrack and select its file. At 24 fps a 30-second video contains about 720 frames.

## 7. Advanced tools

See [Advanced animation](ADVANCED_ANIMATION.md) for presets, retargeting, clip editor, lip sync, IK and beat timing. See [Troubleshooting](TROUBLESHOOTING.md) for recovery and [Release readiness](RELEASE_READINESS.md) for current validation limits.

## 8. Final quality checklist

- Character mesh deforms correctly; no unwanted bone or foot motion.
- Soundtrack is audible, starts at the intended time and ends with the video.
- Camera cuts, lighting and framing are correct.
- Lip sync is visually reviewed if used.
- Output path is new, writable and has sufficient free space.
- Full timeline is restored after test rendering.
- Final MP4 plays from beginning to end with correct orientation and audio.

This manual describes implemented controls, not a guarantee of successful rendering on every platform. Real-character runtime acceptance and visual quality remain unverified.



See [AutoDirector](AUTODIRECTOR.md) for the lightweight intelligent performance workflow.

See [Expressive Motion Studio](EXPRESSIVE_MOTION.md) for timed motion composition, emotion cues, root-assist and webcam.

See [RC8 Performance Tools](PERFORMANCE_RC8.md) for persistent neural models, live webcam preview, group formations and calibrated per-foot baking.

See [RC9 Choreography Tools](CHOREOGRAPHY_RC9.md) for learned remix, group spacing correction and soundtrack-aware rhythm review.

See [RC10 Interaction & Neural Performance](INTERACTION_RC10.md) for full-song neural AutoDance, evaluated mesh review and partner wrist contact.
