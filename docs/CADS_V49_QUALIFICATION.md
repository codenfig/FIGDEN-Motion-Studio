# CADS V4.9 qualification ledger

2026-12-22. Branch: feature/pro-anatomical-rig-adapter.

- Reference, influence and volume synthetic regression suite: CI success at 6488e4faa837d791859be2b8de1fd596a6552c7a, [run 51019665404](https://github.com/codenfig/FIGDEN-Motion-Studio/actions/runs/51019665404). Verified jobs: static-package (unittest discovery and packaging), blender-smoke (five smoke scripts). This is not production anatomical acceptance.
- Experimental V2 projection: 9c0c8292abf7effd3b6c25fc5052e8a7b9f74303; synthetic tests: 649d83026a00c5b5e3a2f0394e5e8c16d505b5f3. CI verified at 8c1fbda2752a3bddb52e43f6ebbdc3619b3beb74: [run 51031931953](https://github.com/codenfig/FIGDEN-Motion-Studio/actions/runs/51031931953), both static-package and blender-smoke jobs successful, including unittest discovery, packaging and five smoke scripts. Verified 2026-12-22. No production wiring. No volume or collision constraints in this prototype.
- Open acceptance gates: original anatomical Blender template, original calibrated production edge reference with stable vertex identities, production evaluated rest geometry and 494-frame deformation cache are not established as accessible to this run. Need matching coordinate spaces, topology and production threshold semantics; compare V1 and V2 on identical inputs and report per-frame and subframe metrics. No acceptance thresholds inferred from synthetic tests.
- Stages 1–4 remain unqualified for production; later stages pending. Preserve V1 and original assets. Do not merge to main.

## 2026-12-22: experimental tetrahedral volume projection
- Documentation baseline 0a88444b0ca07d70887b24658320ec4227fde618: push CI completed successfully, run 51107005164.
- Optional signed tetrahedral volume projection implemented at 343f3416936197cbf20037efccd17e5fe32f7312; synthetic tests added at a4aa61eeadcfde93abb4fe069a8e6b00532fa6c3. CI status at recording: []. No local test execution claimed.
- This supersedes the earlier prototype's lack of volume constraints, but does not establish anatomical region volume preservation. Collision handling, mixed-constraint tests, calibrated tetrahedral topology, production assets and full 494-frame acceptance remain outstanding. Stage 4 remains open; no production gates passed.

## 2026-12-22: volume test CI correction
- Baseline 333889c0bd2be82d41f9a43d5f859af6e62bab30: [run 51120260029](https://github.com/codenfig/FIGDEN-Motion-Studio/actions/runs/51120260029) failed static-package unittest discovery (44 entries, one import error: package initialization requires bpy). Packaging skipped; blender-smoke passed all five scripts. Volume tests did not execute.
- Corrective commit d2a3f2c8bb2b34cbb2f05a7b2e4531722d467ec6 loads the standalone solver using the existing edge test pattern and adds mixed edge/volume convergence coverage. Push workflow status at observation: [{"id":51133699184,"status":"queued","conclusion":null}]. No local execution claimed; stage 4 remains open.

## 2026-12-22: corrective CI verification
- [Run 51133699184](https://github.com/codenfig/FIGDEN-Motion-Studio/actions/runs/51133699184): static-package and blender-smoke both completed successfully; unittest discovery, packaging and all five smoke scripts succeeded. Six synthetic volume cases are present in the corrected test module. No local execution or production acceptance claimed. Collision handling and production geometry gates remain open.

## 2026-12-23: experimental unilateral contacts
- Branch head inspected: 2030d918afb205299755b0c19dda93252d00f9e9. Rechecked run 51133699184: static-package and blender-smoke successful.
- Point-plane contact projection: 4fb057f3ac3f2048c942d5fcb25627bec0add717; synthetic contact tests: d7c18fb33c936e1860d4ea5900af995f01e958f4. Push CI observation: []. No local execution claimed.
- Contacts require caller-supplied unit normals and offsets; no mesh collision detection, self-collision, friction or continuous collision detection. Pinned or displacement-limited vertices may remain penetrating. Stage 4 remains open; production gates unchanged. No production wiring.

## 2026-12-23: collision CI verification
- Push CI for e5dbca61a77e441da629153a2862c0062971b29e: [run 51183415165](https://github.com/codenfig/FIGDEN-Motion-Studio/actions/runs/51183415165), completed successfully. Verified static-package job 158083518633 (unittest discovery and packaging) and blender-smoke job 158083518183 (runtime installation and all five smoke scripts). No local execution claimed. Stage 4 remains experimental; production gates unchanged.


## 2026-12-23: residual diagnostics
- Inspected branch head d793f78258be7bb7ef1d6dcd1739ed79798e06b6; rechecked run 51194876325, jobs 158122967771 and 158122968422 both successful.
- Residual diagnostics commit ea3d5775816868c6d7504012cae26ad84fe6510e; five synthetic regression methods in b2150911f3b6cf582f31cb9fa7f0e4f485d640b8. Push workflow observation: []. No local execution claimed; new tests not qualified.
- Reports absolute edge and penetration distances and signed-volume absolute errors in cubic units, counts, maxima, RMS, inverted tetrahedra and penetrating contacts. No automatic feasibility or acceptance determination. Stage 4 remains open; production geometry, topology, stable vertex identities and 494-frame cache remain unverified. No production wiring or asset changes.


## 2026-12-23: residual diagnostics CI verification
- Push CI for 5d37589b3b481e57854faea8529d0a88a69b203e: [run 51216495546](https://github.com/codenfig/FIGDEN-Motion-Studio/actions/runs/51216495546), completed successfully. Static-package job 158195666625 passed unittest discovery, packaging and artifact upload; blender-smoke job 158195667183 passed runtime installation and all five smoke scripts. Suite-level evidence only; no local execution or production qualification claimed. Stage 4 remains open; production assets and 494-frame cache remain unverified.

## 2026-12-23: explicit tolerance checks
- Prior baseline 62650081ebca83f7662406579e3316e65cabcc74: push workflow 51226757553 returned completed/success (workflow-level evidence).
- Solver commit b6b0fa6dcd1971b483ea630b10a7f7c141258bbe adds explicit absolute tolerances, exact zero-volume detection and scaled RMS calculation. Tests commit 4afb084ed714d17853c383dfce68baf10e80e95d adds four synthetic methods. New tests not yet executed or verified in this run.
- Tolerance checks are not feasibility proofs; near-degenerate geometry requires calibrated thresholds. Stage 4 remains open. Production reference geometry, stable identities, calibrated topology and 494-frame cache remain unverified. No production wiring or asset changes.

## 2026-12-23: convergence CI verification
- Push CI for e65133262ddfd76b0a555c1acc8f79964f08d8ab: [run 51236237427](https://github.com/codenfig/FIGDEN-Motion-Studio/actions/runs/51236237427), completed/success. Static-package job 158261406174 passed unittest discovery, packaging and artifact upload; blender-smoke job 158261406814 passed runtime installation and all five smoke scripts. Suite-level evidence only; individual test logs not inspected and no local execution claimed. Stage 4 remains open; production geometry, calibrated thresholds and 494-frame cache remain unverified.

## 2026-12-23: numeric guards
- Prior baseline 642b69b24a8b1acdb202cb04c2ed5c4a8a9032bb: push workflow [51244642898](https://github.com/codenfig/FIGDEN-Motion-Studio/actions/runs/51244642898) completed/success; workflow-level evidence only.
- Solver commit 306ec9a008aebb2c94b42b71d089403a521be6af rejects noninteger edge indices and nonfinite cumulative displacement. Test commit 91220218df5479372c8d62458d625e546e0791fc adds three synthetic methods. Push CI observation: {"result":{"workflow_runs":[]}}. No local execution claimed.
- Scale-aware degeneracy and comprehensive overflow protection remain outstanding. Stage 4 remains open; original anatomical template, calibrated reference, stable vertex identities, validated topology and 494-frame cache remain unverified. No production wiring or asset changes.

## 2026-12-23: numerical guard CI verification
- [Run 51264384947](https://github.com/codenfig/FIGDEN-Motion-Studio/actions/runs/51264384947): static-package job 158353838487 and blender-smoke job 158353838045 completed successfully, including unittest discovery, packaging, artifact upload, runtime installation and five smoke scripts. Suite-level evidence only; individual test logs not inspected. Stage 4 remains open; no production acceptance or local execution claimed.


## 2026-12-23: multiscale numerical diagnostics
- Baseline 02e20d56b52735ab73a9c844715c0b4dc349dc24: run 51341989948 jobs 158615345254 and 158615345714 completed successfully, including unittest discovery and five Blender smoke scripts.
- Solver 7a1d81715b22812136206ed47485804d601ae25a: remove absolute edge cutoff, normalize edge direction and classify tetrahedral degeneracy using longest-edge-normalized determinant (experimental threshold 1e-12).
- Tests 1ebbe05837c23428e3c8f47f34ae64cb01e88f11: multiscale edge and near-coplanar diagnostics. Push CI observation: {"result":{"workflow_runs":[{"id":51404554529,"name":"RC validation","status":"queued","conclusion":null,"run_number":190,"jobs_url":"https://api.github.com/repos/codenfig/FIGDEN-Motion-Studio/actions/runs/51404554529/jobs","logs_url":"https://api.github.com/repos/codenfig/FIGDEN-Motion-Studio/actions/runs/51404554529/logs","workflow_id":453539027}]}}. No local execution claimed.
- Stage 4 remains open: volume projection denominator and overflow safeguards remain outstanding. Production assets and 494-frame cache remain unverified; no acceptance gate passed.

## 2026-12-23: multiscale CI failure and correction
- Inspected branch HEAD 2ab71441d88eba5b858db7c0cdde796ddf4e0a15. Run 51404554529: static-package job 158832415023 failed (67 discovery entries, one failure and one import error); packaging and upload skipped. Blender-smoke job 158832415890 passed all five scripts.
- Logs confirm missing bpy during multiscale test import and mixed edge/volume/contact failure (vertex z approximately zero instead of 1). Multiscale tests did not execute.
- Corrective commits 46a39be0e9cdea69867cae5405ec46b33f85642d (standalone test import) and 56c484fba1c9fbadaafc4397366d3ef14171fcc2 (relative edge collapse guard). The latter is a candidate correction, not verified; new CI and local tests not yet verified. Stage 4 remains open; production gates unchanged.

## 2026-12-24: corrective CI and normalized volume projection
- Push CI for ad7b91b1d060319cf9a6201302f0fc57caa06b4a: [run 51428269424](https://github.com/codenfig/FIGDEN-Motion-Studio/actions/runs/51428269424) completed successfully. Verified static-package job 158914167958 (unittest discovery, packaging, artifact upload) and blender-smoke job 158914166957 (runtime and all five smoke scripts). Suite-level evidence; individual logs not inspected.
- Solver commit 78c2dc8af89a3d0e4c327b093e5e48f87fa39cec normalizes tetrahedral edges and target volume before gradient projection, rescales corrections, removes absolute denominator cutoff and rejects nonfinite normalized targets/corrections. Test commit 956cafd4a53fdd1c7916af0fce98533136095ab9 adds ten signed volume cases across five scales. Push CI observation: {"result":{"workflow_runs":[]}}. No local tests executed; new code remains unverified.
- Stage 4 remains open. Extreme target/geometry ratios and residual arithmetic require further validation. Production assets, calibrated topology, stable identities, thresholds and 494-frame cache remain unverified; no production acceptance or wiring.

## 2026-12-24: residual diagnostics
- Inspected HEAD c7a35256a1b180549e74ef0651638161d3487bc3 and verified run 51440693669: static-package job 158956958443 and blender-smoke job 158956959098 both successful, including unittest discovery, packaging, artifact upload, runtime installation and five smoke scripts. Individual test logs not inspected.
- Solver commit 7bf748dd66a8e22cd3058c4d864c29d7a51d2099 reconstructs dimensional volume with frexp/ldexp, classifies inversion using normalized determinant and skips projection for fully pinned tetrahedra. Test commit ef6613806b56d9c15cc626093fdb34798f267aa5 adds two methods covering three extreme-scale cases. New tests not executed locally; CI pending verification. Normalized determinant still has finite precision limits.
- Stage 4 remains open. No production gate passed. Original anatomical template, calibrated reference geometry, stable identities, topology, thresholds and 494-frame cache have not been verified; production visual and temporal tests not executed.

## 2026-12-24: extreme-scale CI verification
- Inspected HEAD 44e40aca5058c0834ddec1664db67efa58882d41. Run [51471633473](https://github.com/codenfig/FIGDEN-Motion-Studio/actions/runs/51471633473): static-package job 159061985373 and blender-smoke job 159061985856 both successful. Static job logs explicitly report 71 tests in 0.335s, OK, including test_residual_intermediate_overflow, test_residual_orientation_underflow, test_edge_projection, test_tetrahedral_degeneracy and test_volume_projection. Packaging, artifact upload and five Blender smoke scripts succeeded. No local execution claimed.
- Stage 4 remains open. Source inspection identifies normalized target and gradient denominator arithmetic as remaining extreme-ratio limitations. Production inputs and thresholds remain unverified; no production acceptance or wiring.

## 2026-12-24: extreme-ratio projection fallback
- Baseline fe3e3cea01e6ee744378befea0348955bb806c69 inspected. Solver commit 104667f56d6b63e7021a3ad7e3c4f5cfcd8f8cb3 adds exact rational fallback for extreme dimensional projection arithmetic; ordinary path retained. Test commit 6fca212a0f60bcbf4a76b309007dff000a2fed20 adds three synthetic regression methods. Push CI observation: {"result":{"workflow_runs":[]}}. No local execution claimed; new tests not verified.
- Stage 4 remains open; fallback performance, remaining floating-point limits, production reference geometry, topology, thresholds and 494-frame cache require validation. No production acceptance or wiring.


## 2026-12-24: extreme-ratio CI verification
- Verified branch HEAD a091241001ded6a5b074335f286034070e759997, push [run 51641270894](https://github.com/codenfig/FIGDEN-Motion-Studio/actions/runs/51641270894), completed/success. Static-package job 159624287317 logs report 74 tests in 0.249s, OK, explicitly including test_projection_extreme_target_ratio, test_projection_tiny_mobility and test_projection_tiny_movable_gradient. Packaging and artifact upload succeeded. Blender-smoke job 159624287952 passed all five smoke scripts.
- Stage 4 synthetic regression verified; fallback performance and production acceptance remain open. No local execution, production wiring, asset publication or production gate passage claimed.

## 2026-12-25: synthetic fallback timing probe
- Reverified branch baseline 4359bbabc9d0c14adca1b69abc4583f9a22d76ff and prior qualification ledger. Benchmark commit 80ad18a164be81f41a6c3c78c5b42cdc59f7498f adds unittest-discoverable ordinary and tiny-mobility projection timing, five repeats of 494 synthetic frames per case, pinned-vertex and target checks, and JSON timing output. No timing threshold or production acceptance inferred.
- Push CI observation: {"result":{"workflow_runs":[]}}. No local execution or new passing tests claimed. Stage 4 remains open; production inputs and calibrated thresholds remain unverified. Synthetic frames are not the production 494-frame cache.

## 2026-12-25: synthetic benchmark CI verification
- Push runs 51707812291 and 51707824595 completed/success for 80ad18a164be81f41a6c3c78c5b42cdc59f7498f and d281b30a628f9986a65e78341cb1c47be3e6f78c respectively. [Run 51707824595](https://github.com/codenfig/FIGDEN-Motion-Studio/actions/runs/51707824595), static-package job 159844480475 logs: test_synthetic_benchmark ok; 75 tests in 0.666s, OK. Packaging and upload succeeded; blender-smoke job 159844480199 passed all five scripts.
- Five repeats of 494 synthetic projections per case: ordinary ns/frame [18677.115384615383,18284.139676113362,18401.623481781375,18419.178137651823,18190.5]; tiny mobility [134644.37246963562,134705.028340081,134676.46558704454,136305.4109311741,134870.45748987855]. Medians 18.402 and 134.705 microseconds, respectively (about 7.32x). Includes fixture creation and correctness checks; not isolated fallback profiling or production mesh throughput. No local execution claimed.
- Stage 4 remains open for production qualification; stages 1–3 also lack production acceptance. Stage 5 requires original calibrated reference, stable vertex identities, matching topology and actual 494-frame cache plus calibrated thresholds and identical-input V1/V2 comparison. Synthetic timing is not a production gate. No production wiring or asset changes.

## 2026-12-25: preparatory cache identity validation
- Baseline 43455d1c45e84041ea8da83ccc14f5afb1bab928; run 51722363602 both jobs successful, including unittest discovery and five smoke scripts.
- Implementation 382a0096f3b982b45ca8c2a2273a03b1a4ab394c; eight synthetic tests f3d381d7cf1dbe27256fc7060132d14a401fe84e. Push workflow lookup initially empty; no new tests executed or verified in this run.
- Strict ordered 494-frame identity, topology fingerprint, coordinate-space and finite-position checks are preparatory only. Metadata is caller supplied; provenance, calibrated units, actual production assets and identical-input solver comparisons remain unverified. Stages 1–5 remain open; no later gate advanced. No production wiring or original asset changes.

## 2026-12-26: cache identity CI verification
- Inspected HEAD 5fec4a62d74f41cc1c55d84bf158af166034cb45. [Run 51820756765](https://github.com/codenfig/FIGDEN-Motion-Studio/actions/runs/51820756765): static-package job 160206910552 and blender-smoke job 160206909990 succeeded. Static logs explicitly show all eight cache tests ok: complete, duplicate_cell, duplicate_frame, missing, nonfinite, reordered_ids, topology_orientation, wrong_space; 83 tests in 0.573s. Packaging, upload and five smoke scripts succeeded. No local execution claimed.
- Production gates 1–5 remain open: original anatomical template, calibrated reference, production topology and stable identities, actual 494-frame cache, identical-input V1/V2 comparison and calibrated thresholds remain unverified. No production acceptance or wiring.

## 2026-12-29: preparatory shared-input manifest
- Baseline 68ddb0efca74ecec5fa4af1850851cc1c1b4b9d7 inspected; prior ledger records 83 Python tests and five Blender smoke scripts.
- Implementation 2300efac5ea1d4b85b2b2387c2b62558695e4bf9 hashes exact reference, topology, influences, motion and shared settings bytes, validates declared physical scale and frame origin, and compares both solver declarations to an independently reconstructed manifest. Six synthetic test methods added at 319637574fe705e9ff91e6bde1f1658bb77a51a6.
- Push CI observation: {"result":{"workflow_runs":[{"id":52423045849,"name":"RC validation","status":"queued","conclusion":null,"run_number":214,"jobs_url":"https://api.github.com/repos/codenfig/FIGDEN-Motion-Studio/actions/runs/52423045849/jobs","logs_url":"https://api.github.com/repos/codenfig/FIGDEN-Motion-Studio/actions/runs/52423045849/logs","workflow_id":453539027}]}}. No local execution or new passing tests claimed. Manifest equality does not attest actual solver execution or calibration; production exporters, original anatomical template, calibrated reference/topology, actual 494-frame caches and thresholds remain unverified. Gates remain open; no production wiring or asset changes.

## 2026-12-29: shared-input manifest CI verification
- Inspected HEAD 2061f492a89d16344a73267e57c4438cd32879bd. [Run 52423045849](https://github.com/codenfig/FIGDEN-Motion-Studio/actions/runs/52423045849): static-package job 162163549186 logs explicitly show all six manifest tests (changed_input, frame_count, invalid_scale, matching, missing_role, scale_mismatch) ok; 89 tests in 0.846s, OK. Packaging and artifact upload succeeded. Blender-smoke job 162163549557 passed all five smoke scripts.
- No local execution claimed. Production calibration, solver-consumption provenance, actual 494-frame caches and thresholds remain unverified; no production gate passed.

## 2027-01-01: displacement CI verification
- Implementation f0427e801d0fdab85d9cbf042d8270b7207c9c90; discovery commit 580d0e48201678df8e7d10dbdaae2834600dce20. [Run 53023014279](https://github.com/codenfig/FIGDEN-Motion-Studio/actions/runs/53023014279): static-package job 164180584812 logs explicitly show test_494_frames, test_invalid and test_zero all ok; 92 tests in 0.839s, OK. Packaging and upload succeeded. Blender-smoke job 164180584600 passed all five scripts.
- Synthetic evidence only; no local execution or production acceptance. Paired-cache integration, signed-volume comparison and inversion reporting remain outstanding. Original anatomical template, calibrated reference/topology, actual paired 494-frame caches, solver-consumption provenance and calibrated thresholds remain unverified. Stages 1–5 remain open; no later gate advanced.

## 2027-01-01: paired-cache diagnostic preparation
- Implementation 01760780a2746ab3bcde927d441fd2651cf9dc36; five synthetic test methods 806e42e77198fee77e87e7f28d8da9e41b6928e9. Validates both 494-frame sequences, reports displacement, rest-relative signed-volume error, inversion and degeneracy cell indices. Exact rational determinants are offline diagnostics; production throughput unmeasured.
- Push CI observation: {"result":{"workflow_runs":[{"id":53150750804,"name":"RC validation","status":"in_progress","conclusion":null,"run_number":221,"jobs_url":"https://api.github.com/repos/codenfig/FIGDEN-Motion-Studio/actions/runs/53150750804/jobs","logs_url":"https://api.github.com/repos/codenfig/FIGDEN-Motion-Studio/actions/runs/53150750804/logs","workflow_id":453539027}]}}. No local tests executed; no new passing tests claimed without logs. Production reference, topology, cache provenance, thresholds and visual validation remain unverified. Stages 1–5 open; no later gate advanced. No production wiring or assets changed.

## 2027-01-01: paired-cache CI verification
- Inspected HEAD a2a462bdcc6706db1db0a194d0927ca4b62b64ba. [Run 53150750804](https://github.com/codenfig/FIGDEN-Motion-Studio/actions/runs/53150750804), static-package job 164589145414 logs explicitly show all five paired-cache tests (degenerate_reference, full_sequence, identity_mismatch, inversion_and_collapse, missing_frame) ok; 97 tests in 0.808s, OK. Packaging and upload steps succeeded. Blender-smoke job 164589145705 reports all five smoke script steps successful.
- No local execution claimed. Synthetic diagnostic evidence only. Production reference geometry, topology, actual paired caches, solver-consumption provenance, calibrated thresholds, throughput and visual validation remain unverified. Gates 1–5 remain open; no later acceptance gate advanced. No solver or asset changes.

## 2027-01-02: explicit regression limit preparation
- Inspected HEAD 04398ce5aa0609ded41b4d87ae906bf09294fe80. Implementation 2a3d99412eef6b0528ebdb6faeaf04c8903d6c5a; four synthetic test methods 537572ee1b4a5b0d0565ce4ac6e61c722b94d963. Checks ordered 494-frame report, explicit nonnegative finite displacement and volume-error limits, candidate inversion and degeneracy; reports frame violations. Calibration identifier is caller supplied, not attestation. Output remains diagnostic_only.
- Push CI observation: {"result":{"workflow_runs":[]}}. No local execution or new passing tests claimed. Production calibration, solver-consumption provenance, actual paired caches, throughput and visual validation remain unverified. Stages 1–5 open; no later acceptance gate advanced. No production wiring or asset changes.

## 2027-01-02: regression limits CI verification
- Push CI for c4cd74a9a14b3c0581172327b08e1dd6cb65b14a: [run 53200657392](https://github.com/codenfig/FIGDEN-Motion-Studio/actions/runs/53200657392), completed/success. Static-package job 164746815853 logs explicitly show test_boundary, test_invalid, test_nonfinite_metric and test_violations all ok; 101 tests in 0.636s, OK. Packaging and artifact upload succeeded. Blender-smoke job 164746816358 passed all five smoke scripts.
- No local execution or production acceptance claimed. Production calibration, solver-consumption provenance, original reference/topology, actual paired 494-frame caches, throughput and visual validation remain unverified. Gates 1–5 remain open; no later gate advanced.
