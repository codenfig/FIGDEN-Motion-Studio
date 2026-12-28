# FIGDEN Motion Studio

![FIGDEN](docs/images/banner.svg)

**Made by Michael Baltazar Chambi**

**v1.0.0-rc.10 · Blender 4.5 LTS · Internal release candidate**

Blender-native humanoid animation, choreography and music video production.

## Features

RC10 adds full-song saved neural-model AutoDance, evaluated world-space mesh intersection review and calibrated partner wrist-contact baking. See [RC10 Interaction & Neural Performance](docs/INTERACTION_RC10.md).

RC9 adds prompt-directed learned-motion remix, bounded animated group spacing correction, and soundtrack-aligned body/hip rhythm review. See [RC9 Choreography Tools](docs/CHOREOGRAPHY_RC9.md).

RC8 adds persistent phase-conditioned style models, temporary live webcam pose preview, group formations and proximity review, and calibrated per-foot baking. See [RC8 Performance Tools](docs/PERFORMANCE_RC8.md).

RC7 adds explicit text-to-preset composition, timed English/Kiswahili lyric cues, additive body gestures on a copied Action, separate mapped facial expression actions, bounded root-based foot contact assist, quaternion neural blending, and experimental opt-in webcam-to-motion capture.

RC6 adds the local AutoDirector: energy-based music regions, keyword-controlled direction, seeded phrase variation, procedural style fusion, synchronized group choreography, section-aware camera cuts and sampled motion review. No cloud model or GPU is required.

250 selectable procedural presets and variants, semantic FIGDEN / MPFB / Mixamo humanoid rig mapping, IK and foot locking, Mixamo retargeting, facial animation and optional Rhubarb lip sync, beat choreography, NLA clip editor, stage and lighting, camera direction, FBX/GLB export and MP4 configuration. Presets are not 250 unique recorded dances.

![Workflow](docs/images/workflow.svg)

## Documentation

| Guide | Contents |
|---|---|
| [Expressive Motion Studio](docs/EXPRESSIVE_MOTION.md) | Motion prompts, timed emotions, webcam capture, foot assist and neural blend |
| [AutoDirector](docs/AUTODIRECTOR.md) | Prompt cues, music sections, group dance, style fusion, motion review |
| [Universal Rig Compatibility](docs/UNIVERSAL_RIG.md) | Bone mapping, FK/IK and portable actions |
| [Installation](docs/INSTALLATION.md) | Prerequisites and packaging |
| [User manual](docs/USER_GUIDE.md) | Complete guided video production |
| [Advanced animation](docs/ADVANCED_ANIMATION.md) | Motion, facial, IK and retargeting |
| [Troubleshooting](docs/TROUBLESHOOTING.md) | Recovery and common errors |
| [Third-party terms](docs/THIRD_PARTY.md) | Dependency licensing review |
| [Architecture](docs/ARCHITECTURE.md) | Module structure |
| [Testing](docs/TESTING.md) | Evidence and acceptance checklist |
| [Changelog](docs/CHANGELOG.md) | Development history |
| [Release readiness](docs/RELEASE_READINESS.md) | Automated gates and manual acceptance |
| [Creator](AUTHORS.md) | Attribution |

## Quick start

Package the figden_motion_studio folder as a ZIP, install from disk in Blender Add-ons preferences, enable FIGDEN, select a compatible rig and open the FIGDEN sidebar. See installation guide for commands.

## Status and licensing

Initial Linux CI smoke and packaging passed in [run 11](https://github.com/codenfig/FIGDEN-Motion-Studio/actions/runs/49286996086). Expanded regression and visual acceptance remain pending. Original FIGDEN source is [GPL-3.0-or-later](LICENSE.md), subject to [third-party compatibility review](docs/THIRD_PARTY.md). Full license text must accompany distribution. No stable commercial release yet.

![Architecture](docs/images/architecture.svg)

**Made by Michael Baltazar Chambi**

## Creative Studio
Open the FIGDEN sidebar. Select a compatible rig, choose Dance, Clips or Existing animation, configure soundtrack, stage, camera and output. Save a backup, Prepare Complete Music Video, inspect the production report and camera preview, then Render Final MP4. Preparation may partially modify the scene if a later step fails. Rendering requires local Blender and compatible graphics hardware.


