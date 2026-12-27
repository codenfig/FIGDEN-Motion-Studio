# SPDX-License-Identifier: GPL-3.0-or-later
"""Help for the people who use the add-on: the manual, and a report they can send when something fails."""
import os
import platform
import traceback
import webbrowser
from pathlib import Path
import bpy

# Fill these in before release. An empty line is simply not shown.
EMAIL = ''
WEBSITE = ''

HERE = os.path.dirname(__file__)
MANUAL = os.path.join(HERE, 'manual.pdf')
LAST = {'error': ''}


def remember(where):
    """Keep the details of an unexpected error for the support report."""
    LAST['error'] = f'{where}\n{traceback.format_exc()}'
    print(LAST['error'])


def version():
    from . import bl_info
    return '.'.join(map(str, bl_info['version']))


def report(context):
    """No file names, scene content or personal folders: only what is needed to find a fault."""
    scene = context.scene
    s = scene.figden_pro_settings
    rig = s.character
    lines = [f'FIGDEN Motion Studio Pro {version()}', f'Blender {bpy.app.version_string}', f'System {platform.system()} {platform.release()} {platform.machine()}',
             f'Characters in scene {sum(bool(o.get("figden_character")) for o in scene.objects)}',
             f'Character {rig.get("figden_character", "own") if rig else "none"}, motion {(rig.get("figden_motion") if rig else None) or "none"}',
             '', 'Last error', LAST['error'].strip() or 'none']
    text = '\n'.join(lines)
    for private, instead in ((HERE, '<add-on>'), (os.path.expanduser('~'), '<home>')):
        text = text.replace(private, instead)
    return text


def open_manual():
    if not os.path.isfile(MANUAL):
        raise ValueError('The manual is missing. Install the add-on again from its ZIP')
    webbrowser.open(Path(MANUAL).as_uri())
