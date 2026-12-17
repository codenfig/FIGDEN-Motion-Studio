# RC10 — Neural performance and character interaction

## Neural AutoDance

Train and save a full-body style model from 2–20 compatible, complete rotation-channel Actions in the Clip Editor (RC8). Select the same compatible rest rig and rotation modes. In **AutoDance — Music Choreography**, choose **Neural model**, select the saved model, choose beats per learned cycle, variation, seed, intensity and soundtrack, then Generate AutoDance. The explicit Neural source requires mapped root, spine, head, arms, legs and feet to be represented in the model. The standalone **Saved Neural Style Models → Generate Neural Style Performance** operator also supports partial-body models and manual duration; partial-body Actions are not full-body dances.

The engine continuously advances through learned phases on the integrated beat timeline, changes style blend with smoothly interpolated seeded phrase variation, and reduces movement amplitude around the learned phase-average pose during quieter sections. The model's output is clipped to learned component ranges, quaternion channels remain normalized, and the song-length Action is baked without retaining source video. The generated Action and one FIGDEN soundtrack are assigned together; earlier Actions are retained. Mute unrelated sounds first.

Optional phrase control examples:

- `blend 0.2 gentle 8 beats; blend 0.8 energetic 16 beats`
- `mchanganyiko 0.2 taratibu 8 mapigo; mchanganyiko 0.8 haraka 16 mapigo`

Blend position 0–1 refers to the order of examples used in training; it is **not** a named dance genre. The prompt pattern repeats until the timeline ends, with a one-beat style transition. The generator is limited to 600,000 scalar keys and 12,000 time samples; long/high-channel performances may need splitting or a longer learned cycle. This remains a small phase-conditioned network trained on local examples, not unrestricted generative text-to-motion; no root travel, physics, finger contacts or unfamiliar styles are inferred by the model. Choose realistic training examples and inspect the output, especially planted feet and limbs.

## Evaluated mesh collision review

Select 2–12 characters in Object Mode. Each must have visible mesh objects parented to its armature or bound via an Armature modifier. In **Character Interaction & Mesh Review**, choose a frame step and click **Review Evaluated Mesh Collisions**. The diagnostic evaluates actual deformed mesh vertices and triangles in world space, uses bounding-box broad-phase rejection followed by BVH triangle-overlap tests, and samples possible closed-shell containment using ray parity. The Blender Text Editor report lists affected mesh pairs, observation types and sampled frames. The timeline is restored and animations are not changed.

Review is capped at 121 sampled frames, 48 visible meshes, 100,000 evaluated triangles per mesh and 400,000 per frame. Hide unnecessary meshes or review a shorter range. This is not continuous collision detection, physics, self-collision detection, or exhaustive containment; touching/coplanar surfaces, incomplete shells, complex topology, and intersections between samples can be ambiguous or missed. The report does not automatically modify meshes, avoid arms, or solve contacts. The separate RC9 group-spacing correction acts on horizontal hip proximity.

## Calibrated partner wrist contact

Select exactly two independent armatures, with one specified as the FIGDEN character. Both must have a single active FK body Action covering the scene range (5–6001 integer frames). Prepare calibrated FIGDEN arm IK constraints with zero influence, pole target and explicit 2–4 bone chain ending at the mapped upper arm. Remove active overriding IK, drivers, and NLA. Select the wrist on each performer, place the playhead at the desired contact frame, and specify approach/release and hold times. An optional Empty provides a fixed world-space contact point at the contact frame; without it the tool uses the midpoint between the original wrists. Position performers within reach and tune elbow poles before baking.

**Bake Shared Wrist Contact** temporarily solves the two arm IK chains, samples the local rotations into copies of the body Actions, verifies the actual evaluated wrist target during the full hold, then removes temporary targets and constraints. Unreachable or unverified solutions are rejected and original Actions retained. The original leg, torso, and root curves remain unchanged. Inspect elbow pose, palm orientation, fingers, body collisions and contact timing. This is a wrist joint reach/hold/release, not a force simulation, handshake finger animation or an automatic collision-free relationship.

## Acceptance

The Blender 4.5 tests exercise full-song neural generation and deterministic repeatability from stored weights, surface overlap/closed containment/separated meshes, calibrated wrist-contact baking, cleanup and unreachable-target rejection. Real Mac webcam performance, exact choreography quality, production mesh contacts, and final audiovisual sync still need manual character-specific verification.
