# Universal Rig Compatibility — RC5

Select the armature (or bound mesh) in FIGDEN. Open **Universal Rig Compatibility → Detect Rig Mapping**. Read the mapping in Blender's Text Editor (FIGDEN Rig Mapping). Save mapping overrides on this rig only using semantic-role-to-actual-bone JSON; empty JSON resets overrides. No bones are renamed.

Known layouts: FIGDEN Character Creator 57-bone, native MPFB, basic FIGDEN, Mixamo aliases and manually mapped FK humanoids. Mapping is deterministic and case/namespace tolerant; ambiguous names are not guessed. This is not arbitrary automatic rigging or a guarantee for every Rigify/control rig. Use actual animatable FK controls and inspect deform results. Rig should be upright in its armature coordinates (Z up, X lateral).

| Role | Native MPFB | FIGDEN |
|---|---|---|
| Hip | root | pelvis |
| Lower spine | spine05 | spine |
| Chest | spine03 | chest |
| Neck | neck01 | neck |
| Shoulder | clavicle.L/R | shoulder.L/R |
| Upper / lower arm | upperarm01 / lowerarm01 | upper_arm / forearm |
| Hand | wrist | hand |
| Thigh / shin | upperleg01 / lowerleg01 | thigh / shin |
| Toes | toe1-1 | toe |
| Finger joints | finger2-1.L etc. | finger_index.01.L etc. |

Existing IK constraints can override FK animation. Choose **Switch to FK for Motion** explicitly when required; this mutes active IK, preserving targets/influence/poles on the rig. Keep FK enabled for generated FK playback; **Restore Original IK** re-enables original IK and may change playback. Do not switch while unrelated animation is active without saving a project copy. Other active overriding constraints must be resolved by the user. FIGDEN-created dynamic foot locks require calibrated, zero-influence FIGDEN IK with poles; existing controller IK is not silently duplicated or automatically calibrated.

AutoDance and video learning use mapped anatomy. Procedural presets and sequences resolve target bones and keep rotation modes. Missing optional shoulder/neck/thumb-tip tracks are skipped; unsupported face-only motions are not fabricated. Generate All Motions skips unsupported presets and records their IDs on the action. Existing face shape-key mapping remains available. No jaw/face controls are invented.

Mixamo/other humanoid retargeting uses semantic source/target matches, rest-basis conversion and optional top-level root travel. Newly learned assets retain a semantic descriptor and rest rotations, enabling compatible cross-rig action conversion; assets lacking descriptors remain name/mode-specific. Unsupported/partial transform channels or non-root translation may be incompatible. Existing learned videos are never copied; only derived pose/animation data is retained. Test converted actions visually before use.

## Verify

Run `python -m unittest discover -s tests -v`, then `blender --background --factory-startup --python-exit-code 1 --python tests/universal_rig_smoke.py` in Blender 4.5+. The regression creates the exact 57 bone names, a native-style MPFB fixture, and tests mapping, reversible IK, preset generation, portable transfer and soundtrack choreography. Synthetic rest positions do not replace real character acceptance: check foot sliding, hand/knee bends, pelvis motion, audio timing, skin deformation and IK restoration on your existing character before production.

Install the RC5 ZIP from `python scripts/package.py` or update the existing addon from the branch. Do not install the source archive as an addon. Back up projects and the motion library before updates.
