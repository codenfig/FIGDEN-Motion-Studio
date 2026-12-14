# Release validation

Made by Michael Baltazar Chambi

User-reported results: earlier MPFB rig 163 deform bones and 19,158 weighted vertices; v0.9.19 two eight-second clips with 0.5-second overlap generated in 0.0526 s, 372 frames at 24 FPS, scale 1.0, source frames 1–193. Not automated CI.

Pending: fresh install and save/reopen across platforms; all preset visual checks; JSON round-trip and migration; short source repeat; full-song audio and crossfade; retarget deformation; lip accuracy; foot contacts; studio build/rebuild/clear, camera cuts, fog and reactive lights; short render and FBX/GLB reimport; licensing audit.

Smoke test in Blender console: `import bpy, figden_motion_studio as f; print(f.bl_info); print(len(f.MOTION_ITEMS))`. Expected numeric version (1,0,0), RELEASE_VERSION 1.0.0-rc.1 and 250. Record actual outputs, OS, Blender version and screenshots. Do not label stable until acceptance passes.

## Automated checks
Run `python -m unittest discover -s tests -v` and `python scripts/package.py` from repository root. Run `blender --background --factory-startup --python-exit-code 1 --python tests/blender_smoke.py`. See [release gates](RELEASE_READINESS.md). Results must be inspected in GitHub Actions.
