# SPDX-License-Identifier: GPL-3.0-or-later
"""Plain-text animation: 'walk 3, turn around, wave' becomes a finished sequence."""
import re
import bpy
from . import sequence
from . import moves, moves_more  # noqa: F401  (register their motions in LIBRARY)
from .motions import LIBRARY

# (motion, repeats). Ready-made scenes for one-click animation.
SCENES = (
    ('RAP_SHOW', 'Rap Show', 'Walk on stage, rap, freestyle, celebrate',
     'stage walk 2, rap 2, freestyle, rap, celebrate 3'),
    ('SINGER', 'Singer', 'Walk on, greet, sing, bow', 'walk 3, wave, sing 2, bow'),
    ('DANCE', 'Dance Routine', 'Two-step, groove, shuffle, groove',
     'two step 3, groove 3, shuffle 6, groove 2'),
    ('AFRO_PARTY', 'Afro Party', 'Afro dance, amapiano, body wave',
     'happy walk 3, afro dance 4, amapiano 2, body wave 2, hands up 3'),
    ('FASHION', 'Fashion Show', 'Catwalk, pose, turn, walk back',
     'catwalk 4, hands on hips, turn, catwalk 4'),
    ('WORKOUT', 'Workout', 'Jumping jacks, squats, boxing, stretch',
     'jumping jacks 6, squats 4, boxing 5, stretch'),
    ('ENTRANCE', 'Walk In and Wave', 'Walk up, stop, wave hello', 'walk 4, idle, wave'),
    ('MEETING', 'Meet Someone', 'Walk up, shake hands, think, nod along',
     'walk 3, handshake, think, point'),
    ('WINNER', 'Winner', 'Run in, jump, celebrate', 'run 5, jump, celebrate 4'),
    ('BAD_NEWS', 'Bad News', 'Stand, think, become sad', 'idle, think, sad 2'),
    ('SNEAKY', 'Sneak Around', 'Sneak in, turn round, run away', 'sneak 2, turn, run 6'),
)
SCENE_ITEMS = [('CUSTOM', 'My Own Words', 'Type the actions yourself')] + [s[:3] for s in SCENES]
SCRIPTS = {s[0]: s[3] for s in SCENES}

# Longest phrases are matched first, so "stage walk" wins over "walk".
WORDS = {
    'WALK': 'walk walks walking step', 'RUN': 'run runs running sprint',
    'MARCH': 'march marching', 'SNEAK': 'sneak sneaking creep tiptoe',
    'TURN': 'turn turning turn_around spin', 'JUMP': 'jump jumping leap hop',
    'IDLE': 'idle stand standing wait waiting stop rest breathe',
    'HEAD_NOD': 'nod nodding head_nod', 'RAP_PERFORMANCE': 'rap raps rapping rapper',
    'FREESTYLE_GESTURE': 'freestyle freestyling', 'STAGE_WALK': 'stage_walk swagger strut',
    'TWO_STEP': 'two_step twostep', 'GROOVE': 'groove dance dancing vibe',
    'SHUFFLE': 'shuffle shuffling running_man', 'WAVE_HELLO': 'wave waving hello hi greet bye goodbye',
    'POINT': 'point pointing', 'HANDSHAKE': 'handshake shake_hands shake shaking_hands',
    'BOW': 'bow bowing', 'CELEBRATE': 'celebrate celebrating cheer cheering win happy excited',
    'THINK': 'think thinking wonder', 'SAD': 'sad cry crying upset',
    'SINGING': 'sing sings singing', 'MICROPHONE_HOLD': 'hold_mic hold_microphone mic microphone',
    'APPLAUSE': 'clap claps clapping applause applaud',
    'JOG': 'jog jogging', 'CATWALK': 'catwalk runway model_walk', 'HAPPY_WALK': 'happy_walk skip',
    'TIRED_WALK': 'tired_walk tired exhausted', 'LIMP': 'limp limping hurt',
    'SIDE_STEP': 'side_step sidestep', 'AFRO_DANCE': 'afro_dance afro afrobeat bongo',
    'AMAPIANO': 'amapiano', 'HIP_SWAY': 'hip_sway sway swaying', 'BODY_WAVE': 'body_wave body_roll',
    'DISCO': 'disco', 'TWIST': 'twist', 'ROBOT': 'robot', 'SALSA': 'salsa',
    'CLAP_DANCE': 'clap_dance', 'HANDS_UP': 'hands_up', 'CROSS_ARMS': 'cross_arms fold_arms',
    'NOD_YES': 'yes nod_yes agree', 'SHAKE_NO': 'no shake_no disagree', 'SHRUG': 'shrug',
    'TALK': 'talk talking speak speaking explain', 'SALUTE': 'salute', 'BLOW_KISS': 'kiss blow_a_kiss',
    'PHONE_CALL': 'phone phone_call call', 'LOOK_AROUND': 'look_around look search',
    'HANDS_ON_HIPS': 'hands_on_hips pose', 'LAUGH': 'laugh laughing', 'ANGRY': 'angry mad furious',
    'SCARED': 'scared afraid fear', 'BOXING': 'box boxing punch fight', 'KICK': 'kick kicking',
    'SQUATS': 'squat squats exercise', 'JUMPING_JACKS': 'jumping_jacks star_jumps',
    'STRETCH': 'stretch stretching', 'GUITAR': 'guitar', 'DJ': 'dj',
}
# Everything else answers to its own name.
for _k, _m in LIBRARY.items():
    if _k not in WORDS:
        WORDS[_k] = re.sub(r'[^a-z0-9]+', '_', _m.label.lower()).strip('_')
PHRASES = sorted(((w.replace('_', ' '), key) for key, words in WORDS.items()
                  for w in words.split()), key=lambda p: -len(p[0]))
SHORT = {'JOG': 4, 'CATWALK': 3, 'HAPPY_WALK': 3, 'TIRED_WALK': 2, 'LIMP': 2, 'SIDE_STEP': 4,
         'AFRO_DANCE': 3, 'HIP_SWAY': 2, 'BODY_WAVE': 2, 'DISCO': 2, 'TWIST': 4, 'CLAP_DANCE': 2,
         'HANDS_UP': 2, 'BOXING': 3, 'SQUATS': 3, 'JUMPING_JACKS': 5, 'GUITAR': 3,
         'APPLAUSE': 6, 'CELEBRATE': 3, 'WALK': 3, 'RUN': 4, 'MARCH': 3, 'SHUFFLE': 4,
         'HEAD_NOD': 3, 'TWO_STEP': 2, 'GROOVE': 2, 'STAGE_WALK': 2, 'SNEAK': 2}


def parse(text, bpm=90.0):
    """Return [(motion key, repeats, speed)]. Raises ValueError naming words it cannot use."""
    steps, unknown = [], []
    for part in re.split(r'[,;.\n>+]|\bthen\b|\band\b', text.lower()):
        part = ' '.join(re.sub(r'[^a-z0-9 ]', ' ', part).split())
        if not part:
            continue
        key = next((k for w, k in PHRASES if re.search(rf'\b{re.escape(w)}\b', part)), None)
        if key is None:
            unknown.append(part)
            continue
        m = LIBRARY[key]
        speed = 1.4 if re.search(r'\b(fast|quick|quickly)\b', part) else (
            .7 if re.search(r'\b(slow|slowly)\b', part) else 1.0)
        number = re.search(r'\b(\d+)\s*(s|sec|secs|second|seconds)?\b', part)
        repeats = SHORT.get(key, 1)
        if number:
            repeats = int(number.group(1))
            if number.group(2):
                repeats = round(repeats / m.cycle_seconds(bpm, speed))
        steps.append((key, min(max(repeats, 1), 100) if m.loop else 1, speed))
    if unknown:
        raise ValueError('I do not know: ' + ', '.join(unknown)
                         + '. Try walk, run, dance, rap, sing, wave, jump, sad...')
    if not steps:
        raise ValueError('Type some actions first, for example: walk, turn, wave')
    return steps


def build(rig, steps, fps, bpm, intensity=1.0, fade=8, travel=True, step=2, contact=True):
    """Replace the character's sequence with these steps. Returns the last strip."""
    sequence.clear(rig)
    if rig.animation_data:
        rig.animation_data.action = None
    for a in [a for a in bpy.data.actions if a.name.startswith('FIGDEN ') and not a.users]:
        bpy.data.actions.remove(a)
    strip = None
    for key, repeats, speed in steps:
        strip = sequence.add_strip(rig, key, fps, 1, fade, cycles=repeats, speed=speed, bpm=bpm, contact=contact,
                                   intensity=intensity, travel=travel, step=step)
    return strip
