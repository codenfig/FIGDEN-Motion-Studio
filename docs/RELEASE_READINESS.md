# FIGDEN 1.0.0-rc.10
Made by Michael Baltazar Chambi

Internal release candidate; not stable or approved for public distribution. Blender metadata uses numeric (1,0,0) with a separate RC label.

## Automated gates
Run python -m unittest discover -s tests -v, python scripts/package.py, and Blender background smoke test as documented in tests/blender_smoke.py. GitHub Actions executes these on pushes and manual dispatch. A configured workflow is not evidence of passing tests.

## Manual gates
- Intel Mac 4.5.16: install ZIP, registration, save/reopen, studio build/rebuild/clear and render with audio.
- MPFB: 250 presets, natural-speed NLA, repeat and JSON migration, retargeting, facial layers, IK and foot contact visual checks.
- Full-song playback and final render, FBX/GLB reimport.
- Windows, Linux and Apple Silicon compatibility before claiming support.
- Verify actual screenshots and docs against runtime.
- Confirm repository license, copyright and third-party asset permissions. GPL-3.0-or-later declaration exists in LICENSE.md; full GPL text and third-party audit remain outstanding. Do not distribute until resolved.
- Review CI logs, archive SHA256, and sign off before merge/tag/public release.

No public release or tag is created by this workflow. Artifacts are internal test packages.

RC6 adds AutoDirector on top of Universal Rig Compatibility; test all three sources and actual MP4 rendering before sign-off.



RC7 extends RC6 with [Expressive Motion Studio](EXPRESSIVE_MOTION.md); verify real-camera permissions/visibility and character-specific visual quality before a stable release.

RC8 adds [Performance Tools](PERFORMANCE_RC8.md). The live camera hardware path and production-quality calibrated contact correction require manual verification on real characters. Saved neural models are small phase-conditioned interpolators rather than unrestricted generative text-to-motion models. Group spacing review is not dynamic collision avoidance.

RC9 adds [Choreography Tools](CHOREOGRAPHY_RC9.md). It recombines compatible learned examples rather than creating unrestricted neural motion; group correction uses hip proximity rather than mesh collisions. Rhythm diagnostics are measured heuristics, not perceptual synchronization guarantees.

RC10 adds [Interaction & Neural Performance](INTERACTION_RC10.md). Real character IK calibration, production geometry and device-specific visual acceptance remain manual gates; the saved model still learns phase-conditioned rotations rather than unrestricted text-to-motion.
