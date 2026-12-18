# FIGDEN Pro integration gate

Baseline: RC9 navigation branch. No third-party code or model weights bundled.

| Project | License evidence | Compatibility | Strategy |
|---|---|---|---|
| [MPFB2](https://github.com/makehumancommunity/mpfb2) | GPL-3.0-or-later code, CC0 bundled assets | 4.2+ documented | optional adapter |
| [Rigger](https://github.com/asu37/Rigger) | GPL-3.0-or-later | 4.2+ claimed, upstream tested 5.2 | optional adapter |
| [Wiggle Bones](https://extensions.blender.org/add-ons/wiggle-bones/) | GPL-3.0-or-later | 4.5+ listed | optional adapter |
| [Better Ragdoll](https://extensions.blender.org/add-ons/better-ragdoll/) | GPL-3.0-or-later | 4.2+ listed | optional adapter |
| [Kimodo](https://github.com/nv-tlabs/kimodo) | Apache-2.0 code; separate checkpoint terms | external runtime | isolated inference |
| [FreeMoCap](https://github.com/freemocap/freemocap) | component audit pending | external runtime | motion import |
| [Rhubarb](https://github.com/DanielSWolf/rhubarb-lip-sync) | release audit pending | external executable | lip sync |
| [AnimAide](https://github.com/aresdevo/animaide) | pinned revision audit pending | maintained fork targets 5.1 | reference only |
| [CrowdMaster](https://github.com/johnroper100/CrowdMaster) | audit pending | legacy | reference only |
| [Flamenco](https://projects.blender.org/studio/flamenco) | release audit pending | external manager/worker | render adapter |
| [Blender Studio Tools](https://github.com/paulgolter/blender-studio-tools) | component audit pending | 4.5 unverified | reference only |

## Release gates
- Pin upstream revisions and review licenses, assets, models and transitive dependencies before redistribution.
- Never install dependencies or download model weights automatically.
- Keep existing RC9 operators and files intact until regression tests pass.
- Test clean install, registration, removal, save/reopen and each adapter on Blender 4.5 LTS on macOS.
- UI must distinguish unavailable, detected, and runtime-verified integrations.
- Package only reviewed files; include notices and checksum. No commercial-ready claim before gates pass.
