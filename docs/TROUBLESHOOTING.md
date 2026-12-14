# Troubleshooting and recovery

| Symptom | Checks and recovery |
|---|---|
| Add-on not visible | Enable it in Preferences > Add-ons; check ZIP contains figden_motion_studio/__init__.py; restart Blender. |
| FIGDEN Create missing | Verify RC2 module version and remove stale duplicate installations. |
| ImportError | Close Blender, reinstall a fresh package, inspect console traceback. |
| Character not detected | Select mesh or armature in Object Mode; use Detect Character. |
| Missing bones | Use a compatible MPFB rig; basic rig does not support all presets. |
| No compatible Actions | Generate or import/retarget motion, save Actions, check bone paths and rotation modes. |
| Motion distorted | Inspect local axes, rig rest pose, existing constraints and NLA; restore backup if needed. |
| Audio analysis fails | Convert to 16-bit PCM WAV or disable analysis and enter BPM manually. |
| No audio | Check sound strip, mute, volume, path and AUDIO_SYNC. |
| Lip sync mismatch | Review Rhubarb cues, transcript, facial backend and calibration; singing may need manual edits. |
| Foot sliding or frozen feet | Review contact thresholds, poles and constraint influence; remove dynamic lock if necessary. |
| Slow preview | Solid shading, Draft quality, fog off, simpler meshes and lights. |
| Camera framing wrong | Check rig orientation, camera markers and generated target; adjust camera manually. |
| Prepare fails | Read operator error; earlier steps may remain. Undo where possible or reopen saved backup. |
| Render fails | Save project, check camera, preflight, output directory, free space and graphics compatibility. |
| Output already exists | Choose a new filename; do not overwrite an important render. |
| Video incomplete | Check render cancellation/errors, restore full frame range and render to a new path. |

On macOS convert audio using:

```sh
afconvert -f WAVE -d LEI16@44100 input.mp3 output.wav
```

When reporting a defect, include Blender version, OS, FIGDEN release, exact operator, reproduction steps, traceback, expected and actual result. Do not upload private project assets without permission. See [Testing](TESTING.md).
