# FIGDEN AutoDirector — RC6

Open N > FIGDEN > AutoDirector — Intelligent Performance. Select a mapped FK humanoid or bound mesh, then choose a WAV or compressed audio file (FFmpeg required). On macOS the decoder also checks the usual Intel and Apple Silicon Homebrew locations. No LLM, cloud service or extra model is required. Make a Blender backup before replacing animation.

## Quick start

1. Enter a performance cue such as **Mix Bongo Flava and Amapiano, gentle verse and energetic chorus, cinematic, wide shots**.
2. Interpret Performance Prompt to preview the settings. Supported keywords include Afrobeats, Amapiano, Hip-hop, Singeli, Bongo Flava, Gwara Gwara, gentle, energetic, cinematic, concert, orbit, static camera, wide shots, close-ups, variation, synchronized and complementary. Mix/blend/fusion enables a second procedural style.
3. Choose Analyze Music Structure for a text report and optional timeline markers. Regions are based on RMS energy, not semantic verse/chorus identification. The prompt's verse and chorus cues are mapped to quiet and high-energy windows; listen and check the result.
4. Choose Generate Directed Performance. It creates procedural animation and one soundtrack strip; an optional stage checkbox also builds the existing generated studio with section-aware camera cuts and reactive lighting. Rendering is manual. Other actions remain available as fake-user actions.
5. Review Motion Quality generates a Text Editor report with estimated foot-contact sliding, floor penetration, angular speed, motion coverage and soundtrack frame coverage. Review score is a heuristic, not a trained evaluator or proof of beat sync.

## Variation and styles

The seed and variation amount control deterministic 8-beat phrase changes, smoothly interpolating arm, hip, foot and bounce parameters without random frame jitter. Zero variation disables seeded variation. Quiet/high gains influence motion strength; the underlying local tempo estimate and phase are retained. Secondary style blend interpolates procedural weight and rhythm parameters. Singeli, Bongo Flava and Gwara Gwara are **inspired procedural prototypes**, not authentic recorded dances or validated culture-specific choreography. Use the learned-motion library for genuine examples; the director does not use an LLM, generate original neural motion or interpret arbitrary instructions.

## Group choreography

In Object Mode select 2–12 mapped armature objects, position them manually, choose Synchronized or Complementary, then Dance Selected Characters. Synchronized shares the phrase seed; complementary uses distinct deterministic seeds with common tempo, soundtrack and timeline. Each rig receives its own action and uses its own mapped bone names. The operator validates the entire selection and bakes all actions before assigning them. It does not reposition characters, solve collisions, create partner interaction or automatically frame a group. Use existing stage cameras or adjust a wide camera manually. As in RC5, switch active IK to FK explicitly if needed and restore IK after review. Existing unrelated NLA tracks must be muted.

## Music analysis and camera direction

The 4-second windows identify quiet, build, high, release and steady regions using relative energy. The studio can cut at region boundaries and fill long shots according to the shot-duration setting; preserve user timeline markers. Soundtrack marker origin is the current timeline start when analyzing separately, and frame 1 for generated dances. Close/wide preferences are simple shot heuristics. There is no trained section classifier, lyric transcription, beat-accuracy guarantee, or automatic render.

## Compatibility and verification

All new functionality stays in the FIGDEN sidebar. Existing learned AutoDance and video learning remain available independently. The production and real-character macOS visual acceptance checks remain necessary. Run `python -m unittest discover -s tests -v`, `python tests/director_smoke.py` in the Blender 4.5 Python runtime, and existing RC5 regression scripts. See [Universal Rig Compatibility](UNIVERSAL_RIG.md).
