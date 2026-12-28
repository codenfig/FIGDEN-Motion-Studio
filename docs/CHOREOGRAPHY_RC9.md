# RC9 — Learned choreography and music review

## Learned Dance Remix

Save at least two compatible, labelled Actions in the Persistent Motion Library. Video learning stores derived motion, never copies the source footage. In **FIGDEN → Learned Dance Remix**, select an FK rig, set BPM, and enter phrases separated by semicolons:

- `gentle hip hop 8 beats; energetic afrobeats 16 beats`
- `taratibu bongo flava 8 mapigo; haraka auto 16 mapigo`

Each phrase specifies 2–64 beats and a saved category or motion name. The words `gentle`, `quiet`, `soft`, `taratibu`, `polepole`, `energetic`, `strong`, `intense`, and `haraka` guide energy selection; `auto` permits any compatible library example. The deterministic ranking uses tempo, duration, preference, example energy and repetition. If a phrase has no eligible example, it fails rather than inventing choreography. The same seed and library yield the same selection.

Compose creates one editable FK Action using sampled quaternion transitions, retimed clip cycles, and accumulated relative root translation. Earlier Actions and library assets are retained. Different source rotation modes/rest profiles are handled by the existing library retargeter. Missing rotation paths settle toward neutral during transitions. Source motions must contain complete rotation vectors and may include top-level root travel; non-root translation and scale channels are not supported. Transition duration is capped at 35% of each cycle. Maximum 64 phrases, 1024 beats, 256 cycles, 600 seconds and 12000 frames. Result uses the chosen tempo; this tool does not automatically add or retime a soundtrack. Use the normal soundtrack and preview tools to review synchronization.

This is learned-example recombination, not an unrestricted generative language or diffusion model. Selection requires useful user labels; unseen dance styles are not hallucinated.

## Animated group spacing correction

Select 2–12 independent FK rigs with one active body Action per rig, all spanning the entire scene frame range. In **Group Formations & Spacing**, choose a close-pair threshold as a fraction of average character height and a maximum correction offset as a fraction of each rig's height. Click **Correct Animated Group Spacing**.

The tool samples horizontal hip centers, pushes close pairs apart within the offset bound, smooths adjacent corrections, and bakes local travel-bone locations into copies of the original Actions. It verifies the actual evaluated spacing before retaining the new Actions and rolls back corrections that worsen close-pair counts or do not improve any measured spacing metric. Original rotation curves and source Actions are retained. The status and Blender Text Editor report show close-pair observations, minimum distances, sample count and largest applied translation.

This is bounded hip-disc proximity correction, **not mesh collision detection or dynamic physics**. It is possible that the threshold cannot be met or a fast crossing occurs between sampled frames. Root movement can change planted feet; inspect pelvis travel, arms and props, then apply calibrated per-foot correction as needed. Active NLA tracks, object constraints, drivers, parented armatures, unavailable top-level travel roots, and mismatched Action ranges are rejected.

## Music & dance alignment review

Generate or apply dance animation with one active, normal-speed soundtrack in the Video Sequencer. In AutoDance choose whether to estimate the BPM or use the current manual BPM. Click **Review Music & Dance Alignment**.

The read-only review samples evaluated joint rotations at approximately 20 Hz (bounded for long timelines) and reads the actual sound file, aligning samples to its timeline origin. The Text Editor report includes:

- Audio timeline overlap and estimated beat phase.
- Mean joint speed in quiet and loud audio quartiles, if sufficient contrast exists.
- Body and hip angular-speed peak distance to the estimated beat grid, with tolerance and uniform-phase baseline.
- Missing-evidence messages when there are too few motion accents or little audio-energy contrast.

A low accent-proximity rate is not necessarily a bad dance: offbeats, subdivisions, tempo ambiguity and deliberate syncopation are common. A high rate does not certify synchronization. Review the video and audio by eye and ear, especially on actual songs and characters. Untrimmed sound starts and default playback speed are required; review does not modify Action, sound or playback.

## Acceptance

Use the automated Blender 4.5 test suite for synthetic root continuity, group spacing reduction, and rhythm report generation. Verify real songs and real characters on macOS; check foot contacts after spacing correction, hip rhythm, meaningful contrast in quiet sections, and audiovisual playback synchronization.
