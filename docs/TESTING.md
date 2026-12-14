# Release validation

Made by Michael Baltazar Chambi

User-reported results: earlier MPFB rig 163 deform bones and 19,158 weighted vertices; v0.9.19 two eight-second clips with 0.5-second overlap generated in 0.0526 s, 372 frames at 24 FPS, scale 1.0, source frames 1–193. Not automated CI.

Pending: fresh install and save/reopen across platforms; all preset visual checks; JSON round-trip and migration; short source repeat; full-song audio and crossfade; retarget deformation; lip accuracy; foot contacts; studio build/rebuild/clear, camera cuts, fog and reactive lights; short render and FBX/GLB reimport; licensing audit.

Smoke test in Blender console: `import bpy, figden_motion_studio as f; print(f.bl_info); print(len(f.MOTION_ITEMS))`. Expected 0.9.20 and 250. Record actual outputs, OS, Blender version and screenshots. Do not label stable until acceptance passes.
