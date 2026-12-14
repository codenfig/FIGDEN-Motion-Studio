# Production guide

Made by Michael Baltazar Chambi

![Workflow](images/workflow.svg)

1. Select a rigged MPFB human, detect and validate weights. Basic fallback rig lacks full MPFB anatomy.
2. Select motion preset, duration and intensity; generate motion or all 250 selectable variants. Save useful Actions with fake user.
3. Import licensed FBX/BVH, choose source and target, map Mixamo or supply mapping JSON, retarget and inspect before applying.
4. Append Compatible Actions in visual editor. Add, duplicate, reorder, trim and adjust speed. Source offsets are relative to Action start; end zero means original end. Timeline duration = nominal seconds / speed. JSON schema 2 stores references, not assets; schema 1 accepted.
5. Select audio and manual BPM or PCM WAV tempo analysis. Enable full soundtrack and repeat arrangement if desired. Verify AUDIO_SYNC. On macOS convert using `afconvert -f WAVE -d LEI16@44100 input.mp3 output.wav`.
6. Detect facial backend, configure Rhubarb and optional transcript, recognize cues, generate lip sync and calibrate gains. Layer expression, blink and gaze. IK and foot locking require compatible bones and visual checks.
7. In Object Mode build studio, choose lighting style, camera motion, shot duration, background and reactive lighting. Draft and fog off for Intel Mac. Review camera cuts.
8. Configure MP4 output, reapply quality if needed, run preflight and render a short test. FBX/GLB character exports do not embed audio.

![Stage](images/stage.svg)

## Troubleshooting
| Problem | Remedy |
|---|---|
| Old version | Close Blender, rebuild ZIP, verify module path |
| No compatible Actions | Open saved project or generate motion; check bone paths and rotation modes |
| RIFF error | Convert to PCM WAV |
| No sound | Check strip mute, volume and AUDIO_SYNC |
| Slow playback | Solid shading, draft, fog off |
| Lip mismatch | Calibrate gains, transcript and timing |
| Foot sliding | Tune contact thresholds and inspect IK |
| Framing | Check existing camera markers, lights and rig orientation |

Procedural animation is experimental, not trained AI or recorded mocap. Full-song visual quality and studio runtime are pending validation.
