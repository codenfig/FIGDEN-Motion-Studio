# FIGDEN Motion Studio Pro 4.8.8-rc.1

Internal candidate only. Blender 4.5 LTS; tested fixture on macOS 4.5.16. Numeric add-on version remains 1.0.0 for compatibility.

Build from repository root with python3 scripts/package_pro.py --license /path/to/gpl-3.0.txt using the complete unmodified GNU GPLv3 text from https://www.gnu.org/licenses/gpl-3.0.txt . Original source is GPL-3.0-or-later; see LICENSE.md and docs/THIRD_PARTY.md. External MPFB, Rigger, Rhubarb and other integrations are not bundled or automatically installed. Their code, asset, model and dependency terms require separate review. No public redistribution clearance.

Use the isolated verification script before installing into a working profile. For manual installation in a separate Blender profile use Preferences > Add-ons > Install from Disk, select the Pro ZIP, enable FIGDEN Motion Studio Pro. Open a disposable copy of the validated V4.6 fixture. Select the professional control rig, enter Pose Mode, open the sidebar Rig & Physics category. Use anatomical visibility and snap controls; do not use legacy mutation tools on anatomical rigs. Action and baking tools require supported single-slot actions. Root carriers are independent objects, not automatically attached.

Rollback: disable and remove the candidate from the isolated profile. Preserve the existing RC9 archive, working profile, source fixture and validation logs. Never overwrite the original character. Do not terminate unrelated Blender rendering processes.

Known limits: static snap and sampled root translation regressions only; complex NLA, arbitrary rotation baking, graphical undo, other rigs and platforms not certified. Optional integrations may be unavailable. Rokoko LZ4 and boto3 issues remain external. See docs/PRO_V4.8.7_RELEASE_AUDIT.md for evidence and release gates.
