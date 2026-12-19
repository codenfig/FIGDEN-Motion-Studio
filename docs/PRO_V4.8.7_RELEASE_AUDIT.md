# FIGDEN Pro V4.8.7 release qualification

## Decision
Conditional GO for internal candidate preparation only; NO-GO for public distribution or commercial production certification. Evidence is developer-supplied Blender 4.5.16 macOS runtime logs, not independently reproduced CI.

## Evidence baseline
| Commit | Regression | Observed result |
|---|---|---|
| c4617d8 | Integrity/interface | 31 panels, 118 operators, 2 property groups; no duplicate or unresolved operator IDs |
| 5b9189a | Mixed character | Legacy sphere creation/binding/keying/action assignment; mixed dance rejection 3/3; formation rejection; workflow switch |
| f99dc9b | Snap/visibility | 48/48 static transitions, 12/12 visibility switches, max individual error 2.2358391686508113e-5 |
| dab6cfd | Animation | Copy/edit/rollback/commit; bake and original replay 77/77 each; carrier reconstruction 77/77; bake error 0; invalid ranges 4/4 |
| f98393d | Persistence | Two processes; 77/77 replay error 0; six presets and native restoration error 0; action slot/curve signatures preserved |
| bae341c | Guards | 37/37 legacy mutation guards; invalid root link rejected |

Fixture: FIGDEN-Pro-Human-V4.6-Absolute-Advanced.blend, 594 control bones, 163 source bones, 74 control drivers, 19158 base vertices, 13380 evaluated vertices, five shape keys. Source SHA unchanged in reported runs. Persistence copy: FIGDEN-Pro-V4.8.7e-20261219-235010.blend and matching JSON. Logs remain on developer machine; do not imply archived CI evidence.

## Source and packaging findings
- __init__.py still declares numeric 1.0.0 and RC8 warning/RELEASE_VERSION. README and installation instructions also RC8.
- scripts/package.py emits RC8 filename, packages top-level Python modules and documentation, checks ZIP CRC and selected modules. Its literal bl_category='FIGDEN' checks for creative/library are legacy assumptions requiring review against current UI. Do not overwrite prior RC archives.
- LICENSE.md declares GPL-3.0-or-later for original source. Full GPL text is required in distribution; current packaging script does not explicitly include it. docs/THIRD_PARTY.md is unsigned. No redistribution clearance inferred.
- Existing release readiness document requires clean install, CI, manual checks and platform verification. None is waived by these regressions.

## Integration scope
MPFB and pinned Rigger are external dependencies used in development; fixture-specific adapter tested, not universal compatibility. Wiggle Bones and Better Ragdoll are not certified solver integrations. Kimodo, FreeMoCap, Rhubarb, AnimAide, CrowdMaster, Flamenco and Blender Studio Tools are not certified as completed Pro integrations. Existing legacy features are not blanket-certified by the sphere probe. Do not bundle external executables, models, characters, music or motion assets without documented rights. Pin versions and audit code, assets and transitive terms before redistribution.

## V4.8.8 gates
1. Preserve RC9 and source fixture; use separate candidate archive and consistent version labels.
2. Run source compilation, unit suite, interface and anatomical regressions; retain logs and exact commit.
3. Review package contents, include full GPL text and notices, exclude unapproved external assets; deterministic ZIP and SHA256.
4. Clean isolated Blender 4.5.16 install/register/unregister/reopen; verify actual imported path, required modules and optional dependency failure handling. Do not disrupt active render or installed working copy.
5. Update installation, rollback, supported workflows and limitations; record actual results before candidate sign-off.

## Known limitations
Static snap scenarios only; root-translation dense bake and persistence only; sampled rather than continuous equivalence; carrier is independent, not automatic attachment; no comprehensive GUI/undo, complex NLA, renamed rigs or cross-platform validation. Rokoko LZ4/boto3 errors external and unresolved. Guard coverage is limited to tested operators/services. No commercial readiness or public release approval.
