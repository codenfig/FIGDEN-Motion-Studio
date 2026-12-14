# Architecture

Made by Michael Baltazar Chambi

![Architecture](images/architecture.svg)

Scene.figden_settings stores settings; operators generate Actions, NLA tracks, sound strips and tagged studio objects.

| Module | Responsibility |
|---|---|
| __init__.py | Registration and UI |
| rigging.py | Detection, rig and weights |
| motions.py | Action assignment |
| procedural.py | 250 preset variants |
| sequence.py | Bulk F-curves |
| production.py | Custom choreography |
| stage.py | Travel and cameras |
| audio.py | WAV analysis |
| advanced.py | IK and NLA |
| facial.py | Visemes and expressions |
| performance.py | Layered performance |
| release_tools.py | Favorites and diagnostics |
| calibration.py | Poles and Rhubarb |
| retarget.py | Motion transfer |
| locomotion.py | Foot locking |
| beat.py | Exact beat grid |
| dance.py | Procedural dance |
| mocap.py | NLA soundtrack choreography |
| editor.py | Clip editing and JSON |
| delivery.py | Preflight and export |
| studio.py | Stage and lighting |

Inspect registered operators in Blender: `print([c.bl_idname for c in f.CLASSES if issubclass(c,bpy.types.Operator)])` after importing bpy and figden_motion_studio as f.
