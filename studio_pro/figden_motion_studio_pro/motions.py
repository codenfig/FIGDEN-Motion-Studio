# SPDX-License-Identifier: GPL-3.0-or-later
"""FIGDEN motion library: procedural motions that work on any recognised rig.

Each motion is a function of u (time in cycles) and A (intensity, 1 = normal) that
returns a Pose. Add your own by writing one more function with the @motion decorator.
Distances are in leg lengths and angles in degrees, so nothing depends on scale.
"""
from collections import OrderedDict
from math import cos, exp, pi, sin
from mathutils import Vector
from .contact import Body
from .rigging import child_meshes
from .solver import (Arm, Foot, Pose, Skeleton, assign_action, rest_passive_bones,
                     rot, write_action)

LIBRARY = OrderedDict()
CATEGORIES = (('LOCOMOTION', 'Walk'), ('DANCE', 'Dance'), ('AFRICAN', 'African'), ('HIPHOP', 'Hip-Hop'),
              ('GESTURE', 'Gestures'), ('EMOTION', 'Emotion'), ('IDLE', 'Rest'), ('PERFORMANCE', 'Music'),
              ('SPORT', 'Sport'), ('FIGHT', 'Fight'), ('WORK', 'Work'), ('ACTION', 'Action'))


class Motion:
    def __init__(self, key, func, label, category, seconds, beats, stride, turn, loop, info):
        self.key, self.func, self.label, self.category = key, func, label, category
        self.seconds, self.beats, self.stride = seconds, beats, stride
        self.turn, self.loop, self.info = turn, loop, info

    def cycle_seconds(self, bpm, speed):
        """Music motions follow the BPM. At speed 1 one motion beat is one music beat."""
        return (self.beats * 60 / bpm if self.beats else self.seconds) / speed


def motion(label, category, seconds=2.0, beats=0, stride=None, turn=0, loop=True, info=''):
    def wrap(func):
        key = func.__name__.upper()
        LIBRARY[key] = Motion(key, func, label, category, seconds, beats, stride, turn, loop, info)
        return func
    return wrap


# -- Helpers -----------------------------------------------------------------
def wave(u, phase=0.0):
    return sin(2 * pi * (u + phase))


def ease(x):
    x = min(max(x, 0.0), 1.0)
    return x * x * (3 - 2 * x)


def lerp(a, b, w):
    return a + (b - a) * w


def hold(u, start, end, fade=.12):
    """0 -> 1 -> 0 envelope: fully on between start and end."""
    return ease((u - start + fade) / fade) * (1 - ease((u - end) / fade))


def pulse(u, sharp=2.0):
    """One bounce per unit of u, landing on the beat (1 at whole numbers)."""
    return ((1 + cos(2 * pi * u)) / 2) ** sharp


def keyed(u, *points):
    """Smooth interpolation through (time, value) pairs."""
    if u <= points[0][0]:
        return points[0][1]
    for (t0, v0), (t1, v1) in zip(points, points[1:]):
        if u <= t1:
            return lerp(v0, v1, ease((u - t0) / (t1 - t0)))
    return points[-1][1]


def breathe(p, u, A=1.0, rate=1):
    b = wave(u * rate)
    p.chest = (p.chest[0] - 1.2 * A * b, p.chest[1], p.chest[2])
    for s in 'LR':
        p.shrug[s] += 1.0 * A * b


def gait(p, u, length, height, stance, strike=16, push=38, width=.0):
    """Feet of a walking or running cycle. Planted feet move at exactly ground speed."""
    for s, shift in (('L', 0.0), ('R', .5)):
        q = (u + shift) % 1.0
        f = Foot(out=width, yaw=5)
        if q < stance:
            f.fwd = length * (.5 - q / stance)
            f.pitch = keyed(q / stance, (0, -strike), (.18, 0), (.62, 0), (1, push))
        else:
            w = (q - stance) / (1 - stance)
            # Match ground speed at both ends of the swing so the foot never jerks.
            m = -(1 - stance) / stance
            h = w * w * (3 - 2 * w) + m * (w - 3 * w * w + 2 * w ** 3)
            f.fwd = length * (-.5 + h)
            f.up = height * sin(pi * w) ** 1.5
            f.pitch = keyed(w, (0, push), (.3, push * 1.1), (.85, -strike), (1, -strike))
        p.foot[s] = f


def swing_arms(p, u, flex, elbow, bend, out=8, lead=4):
    for s, sign in (('L', -1), ('R', 1)):
        w = cos(2 * pi * u) * sign
        p.arm[s] = Arm(flex=lead + flex * w, out=out, turn=8, elbow=elbow + bend * (w + 1) / 2)


# -- Locomotion --------------------------------------------------------------
@motion('Walk', 'LOCOMOTION', 1.1, stride=lambda A: .78 * (.6 + .4 * A) / .62,
        info='Natural walk with heel strike and toe push-off')
def walk(u, A):
    p = Pose()
    gait(p, u, .78 * (.6 + .4 * A), .09, .62, width=-.035)
    p.shift = (.03 * wave(u, -.06), 0, -.035 - .016 * cos(4 * pi * u))
    p.hips = (2, -3 * A * wave(u, -.03), -7 * A * cos(2 * pi * u))
    p.chest = (1, 2.5 * A * wave(u, -.03), 13 * A * cos(2 * pi * u))
    p.head = (-2, 0, -6 * A * cos(2 * pi * u))
    swing_arms(p, u, 21 * A, 12, 16 * A)
    return p


@motion('Run', 'LOCOMOTION', .68, stride=lambda A: .85 * (.6 + .4 * A) / .36,
        info='Run with a flight phase')
def run(u, A):
    p = Pose()
    gait(p, u, .85 * (.6 + .4 * A), .34, .36, strike=4, push=48, width=-.05)
    p.shift = (.015 * wave(u, -.04), 0, -.055 + .06 * -cos(4 * pi * (u - .18)))
    p.hips = (9, -3 * wave(u), -9 * A * cos(2 * pi * u))
    p.chest = (6, 2 * wave(u), 18 * A * cos(2 * pi * u))
    p.head = (-11, 0, -9 * A * cos(2 * pi * u))
    swing_arms(p, u, 38 * A, 82, 18, out=12, lead=-6)
    p.curl = {'L': 38, 'R': 38}
    return p


@motion('March', 'LOCOMOTION', beats=2, stride=lambda A: .6 / .55,
        info='High-knee march on the beat')
def march(u, A):
    p = Pose()
    gait(p, u, .6, .36 * A, .55, strike=2, push=22, width=-.02)
    p.shift = (.02 * wave(u, -.06), 0, -.03 - .012 * cos(4 * pi * u))
    p.hips = (0, 0, -4 * cos(2 * pi * u))
    p.chest = (-3, 0, 7 * cos(2 * pi * u))
    swing_arms(p, u, 36 * A, 28, 30, lead=8)
    p.curl = {'L': 45, 'R': 45}
    return p


@motion('Sneak', 'LOCOMOTION', 2.2, stride=lambda A: .6 / .66,
        info='Slow crouched tiptoe walk')
def sneak(u, A):
    p = Pose()
    gait(p, u, .6, .2 * A, .66, strike=-8, push=30, width=-.02)
    p.shift = (.04 * wave(u, -.06), -.04, -.17 - .02 * cos(4 * pi * u))
    p.hips = (16, 0, -5 * cos(2 * pi * u))
    p.chest = (18, 0, 6 * cos(2 * pi * u))
    p.head = (-26, 0, 16 * A * wave(u, .1))
    for s, k in (('L', -1), ('R', 1)):
        w = cos(2 * pi * u) * k
        p.arm[s] = Arm(flex=48 + 12 * w, out=16, turn=22, elbow=88 - 10 * w, wrist=-20)
    return p


@motion('Turn Around', 'LOCOMOTION', 1.6, turn=180, loop=False,
        info='Step-turn to face the other way')
def turn(u, A):
    # The generator turns the whole body; planted feet orbit back by the same angle.
    p = Pose()
    head = 180 * ease(u)

    def foot(s, moves):
        """Each foot stays planted until its step, then swings to the next heading."""
        now, up = 0.0, 0.0
        for start, end, angle, prev in moves:
            w = ease((u - start) / (end - start))
            if start < u < end:
                up = .1 * sin(pi * (u - start) / (end - start))
            now = lerp(now, angle, w) if u > start else now
        return Foot(up=up, orbit=now - head)

    p.foot['L'] = foot('L', ((.05, .36, 90, 0), (.52, .82, 180, 90)))
    p.foot['R'] = foot('R', ((.28, .60, 110, 0), (.70, .96, 180, 110)))
    look = sin(pi * u)
    p.shift = (.02 * wave(u), 0, -.02 - .035 * look)
    p.chest = (2 * look, 0, 14 * look)
    p.head = (0, 0, 26 * look)
    for s in 'LR':
        p.arm[s] = Arm(flex=4 + 8 * look, out=9 + 10 * look, elbow=14 + 14 * look)
    return p


@motion('Jump', 'LOCOMOTION', 1.7, loop=False, info='Crouch, leap and soft landing')
def jump(u, A):
    p = Pose()
    air = 0.0 if not .36 < u < .66 else 4 * ((u - .36) / .30) * (1 - (u - .36) / .30)
    crouch = keyed(u, (0, 0), (.26, 1), (.36, 0), (.66, .1), (.76, .8), (1, 0))
    rise = .34 * A * air
    p.shift = (0, 0, -.015 - .24 * crouch + rise)
    lift = rise * .85
    point = keyed(u, (.26, 0), (.36, 40), (.58, 30), (.66, 0))
    for s in 'LR':
        p.foot[s] = Foot(up=lift, pitch=point)
    lean = 30 * crouch
    p.hips, p.chest, p.head = (lean * .7, 0, 0), (lean * .5, 0, 0), (-lean * .8, 0, 0)
    flex = keyed(u, (0, 4), (.24, -48), (.42, 150 * min(A, 1.1)), (.62, 70), (.78, 20), (1, 4))
    for s in 'LR':
        p.arm[s] = Arm(flex=flex, out=12, elbow=18 + 14 * crouch)
    return p


@motion('Idle', 'LOCOMOTION', 4.0, info='Breathing and slow weight shift')
def idle(u, A):
    p = Pose()
    w = wave(u)
    p.shift = (.022 * A * w, 0, -.018)
    p.hips = (0, -1.4 * A * w, 1.5 * A * w)
    p.chest = (1, 1.6 * A * w, -1.2 * A * w)
    p.head = (1.2 * wave(u, .2), 0, 4 * A * wave(u, .1))
    breathe(p, u, A, 2)
    for s, k in (('L', 0), ('R', .3)):
        p.arm[s] = Arm(flex=4 + 1.5 * A * wave(u, k), out=9 + A * wave(2 * u, k), elbow=15)
    return p


# -- Hip-hop (all follow the BPM) ---------------------------------------------
def bounce(p, u, beats, depth, A):
    b = pulse(u * beats)
    p.shift = (p.shift[0], p.shift[1], p.shift[2] - depth * A * b)
    return b


@motion('Head Nod', 'HIPHOP', beats=2, info='Head nod with a light knee bounce')
def head_nod(u, A):
    p = Pose()
    for s in 'LR':
        p.foot[s] = Foot(out=.05, yaw=12)
    b = bounce(p, u, 2, .028, A)
    p.head = (17 * A * b - 5, 3 * A * wave(u), 0)
    p.chest = (4 * A * b, 2 * A * wave(u), 2 * A * wave(u))
    for s in 'LR':
        p.arm[s] = Arm(flex=6 + 4 * b, out=13, elbow=24 + 6 * b)
        p.shrug[s] = 3 * b
    p.curl = {'L': 26, 'R': 26}
    return p


@motion('Rap Performance', 'HIPHOP', beats=8, info='Mic in one hand, the other hand rides the beat')
def rap_performance(u, A):
    p = Pose()
    p.foot['L'], p.foot['R'] = Foot(out=.1, fwd=.07, yaw=16), Foot(out=.1, fwd=-.05, yaw=18)
    b, sway = bounce(p, u, 8, .035, A), wave(u * 2)
    p.shift = (.045 * A * sway, 0, p.shift[2] - .03)
    p.hips = (3, -2 * A * sway, 5 * A * wave(u))
    p.chest = (8 + 5 * A * b, 5 * A * sway, 9 * A * wave(u, .1))
    p.head = (7 * A * b - 7, -3 * A * sway, -7 * A * wave(u, .1))
    p.arm['R'] = Arm(to=(.10, .42 + .01 * b, -.23), near='head', pole=(.8, .1, -1), palm=30)
    chop = pulse(u * 4 + .5, 1.3)
    low = Arm(flex=30 + 28 * A * chop, out=24, turn=22, elbow=78 - 26 * A * chop, palm=-30)
    wide = Arm(flex=48 + 22 * A * chop, out=42, turn=-8, elbow=62 - 30 * A * chop, palm=-60)
    p.arm['L'] = (low, wide, .5 - .5 * cos(2 * pi * u))
    p.curl = {'L': 12, 'R': 62}
    return p


@motion('Freestyle Gesture', 'HIPHOP', beats=8, info='Two-handed freestyle hand flow')
def freestyle_gesture(u, A):
    p = Pose()
    for s in 'LR':
        p.foot[s] = Foot(out=.11, yaw=18)
    b, sway = bounce(p, u, 8, .035, A), wave(u * 2)
    p.shift = (.05 * A * sway, 0, p.shift[2] - .035)
    p.hips = (2, 0, 7 * A * sway)
    p.chest = (6 + 5 * A * b, 4 * A * sway, 8 * A * sway)
    p.head = (8 * A * b - 6, -3 * A * sway, -8 * A * sway)
    for s, k in (('L', 0), ('R', .5)):
        w = u * 2 + k
        p.arm[s] = Arm(to=(.32 + .17 * A * wave(w), .60 + .10 * A * wave(2 * w, .25),
                           -.24 + .20 * A * wave(w, .25)), pole=(1, -.4, -.9),
                       palm=-20 + 40 * wave(w), wrist=16 * wave(2 * w))
        p.curl[s] = 20 + 12 * wave(w)
    return p


@motion('Stage Walk', 'HIPHOP', beats=4, stride=lambda A: .62 / .64,
        info='Swagger walk on the beat, mic in hand')
def stage_walk(u, A):
    p = Pose()
    gait(p, u, .62, .08, .64, strike=12, push=30, width=.02)
    c = cos(2 * pi * u)
    p.shift = (.05 * A * wave(u, -.06), 0, -.06 - .03 * A * cos(4 * pi * u))
    p.hips = (3, -5 * A * wave(u, -.03), -8 * A * c)
    p.chest = (6 + 4 * A * cos(4 * pi * u), 8 * A * wave(u, -.03), 13 * A * c)
    p.head = (5 * A * cos(4 * pi * u) - 5, -5 * A * wave(u, -.03), -8 * A * c)
    p.arm['R'] = Arm(to=(.10, .42, -.23), near='head', pole=(.8, .1, -1), palm=30)
    p.arm['L'] = Arm(flex=10 - 26 * A * c, out=20, turn=16, elbow=34 - 14 * A * c)
    p.curl = {'L': 26, 'R': 62}
    return p


# -- Dance (all follow the BPM) -----------------------------------------------
@motion('Two-Step', 'DANCE', beats=4, info='Side step and touch')
def two_step(u, A):
    p = Pose()
    reach = .30 * A
    # Hips travel side to side; each foot steps out, plants, then closes with a touch.
    x = keyed(u, (0, -1), (.25, 0), (.5, 1), (.75, 0), (1, -1)) * reach / 2
    left = keyed(u, (0, -.1), (.04, -.1), (.24, .5), (.76, .5), (.96, -.1), (1, -.1)) * reach
    right = keyed(u, (0, -.5), (.26, -.5), (.46, .1), (.54, .1), (.74, -.5), (1, -.5)) * reach
    up = lambda a, b: .07 * sin(pi * min(max((u - a) / (b - a), 0), 1))
    p.foot['L'] = Foot(out=left + .02, up=up(.04, .24) + up(.76, .96), yaw=12)
    p.foot['R'] = Foot(out=-right + .02, up=up(.26, .46) + up(.54, .74), yaw=12)
    b = bounce(p, u, 4, .04, A)
    s = -cos(2 * pi * u)
    p.shift = (x, 0, p.shift[2] - .03)
    p.hips = (2, -4 * A * wave(u), 5 * A * s)
    p.chest = (4 + 3 * b, 6 * A * wave(u), -10 * A * s)
    p.head = (6 * A * b - 4, 0, 6 * A * s)
    for side, k in (('L', 1), ('R', -1)):
        p.arm[side] = Arm(flex=26 + 24 * A * s * k, out=20, turn=20, elbow=76 + 12 * b)
    p.curl = {'L': 48, 'R': 48}
    return p


@motion('Groove', 'DANCE', beats=4, info='Planted feet, hips and shoulders lead')
def groove(u, A):
    p = Pose()
    for s in 'LR':
        p.foot[s] = Foot(out=.12, yaw=18)
    b, w = bounce(p, u, 4, .04, A), wave(u)
    p.shift = (.11 * A * w, .03 * A * wave(2 * u), p.shift[2] - .05)
    p.hips = (3 + 4 * wave(2 * u, .1), -6 * A * w, 8 * A * wave(u, .25))
    p.chest = (3 + 4 * b, 11 * A * w, -12 * A * wave(u, .25))
    p.head = (5 * b - 3, -7 * A * w, 4 * A * wave(u, .25))
    for s, k in (('L', 1), ('R', -1)):
        p.shrug[s] = 7 * A * w * k
        p.arm[s] = Arm(flex=30 + 14 * A * wave(u, .25) * k, out=30 + 10 * A * w * k, turn=14,
                       elbow=74 + 16 * A * wave(2 * u, .2), palm=-10)
    p.curl = {'L': 32, 'R': 32}
    return p


@motion('Shuffle', 'DANCE', beats=2, info='Running-man style shuffle')
def shuffle(u, A):
    p = Pose()
    for s, k in (('L', 0), ('R', .5)):
        q = (u + k) % 1
        f = Foot(yaw=5)
        f.fwd = keyed(q, (0, .20), (.5, -.24), (.78, -.02), (1, .20)) * A
        f.up = .24 * A * sin(pi * min(max((q - .5) / .5, 0), 1)) ** 1.5
        f.pitch = keyed(q, (0, 0), (.3, 0), (.5, 24), (.8, 14), (1, 0))
        p.foot[s] = f
    p.shift = (0, .02, -.07 - .035 * A * cos(4 * pi * u))
    p.hips = (8, 0, -5 * A * cos(2 * pi * u))
    p.chest = (6, 0, 10 * A * cos(2 * pi * u))
    p.head = (-9 + 4 * cos(4 * pi * u), 0, -5 * A * cos(2 * pi * u))
    swing_arms(p, u, 26 * A, 74, 20, out=16, lead=16)
    p.curl = {'L': 48, 'R': 48}
    return p


# -- Gestures ------------------------------------------------------------------
def standing(u, A=.6):
    p = idle(u, A)
    p.head = (0, 0, 0)
    return p


@motion('Wave', 'GESTURE', 3.0, info='Raise a hand and wave hello')
def wave_hello(u, A):
    p = standing(u)
    w = hold(u, .22, .78, .2)
    swing = wave(u * 5) * hold(u, .3, .72, .1)
    up = Arm(flex=26, out=52, turn=-74, elbow=122 + 20 * A * swing, palm=6 - 8 * swing, wrist=-6)
    p.arm['R'] = (Arm(), up, w)
    p.chest = (p.chest[0], 4 * w, 0)
    p.head = (-3 * w, -7 * w, -5 * w)
    p.curl['R'] = 14 - 11 * w
    return p


@motion('Point', 'GESTURE', 2.6, info='Point straight ahead')
def point(u, A):
    p = standing(u)
    w = keyed(u, (.08, 0), (.24, 1.06), (.32, 1), (.74, 1), (.95, 0))
    p.arm['R'] = (Arm(), Arm(flex=86, out=4, turn=0, elbow=3, palm=60), min(w, 1))
    p.shrug['R'] = 3 * w
    p.chest = (4 * w, 0, 14 * A * w)
    p.head = (-2 * w, 0, -12 * A * w)
    p.shift = (p.shift[0], .02 * w, -.02)
    p.curl['R'] = (14 - 12 * w, 14 + 56 * w)     # index finger, other fingers
    return p


@motion('Handshake', 'GESTURE', 3.2, info='Reach out, shake three times, release')
def handshake(u, A):
    p = standing(u)
    w = hold(u, .24, .76, .18)
    pump = wave((u - .3) * 7) * hold(u, .32, .68, .06)
    p.arm['R'] = (Arm(), Arm(to=(.14, .72, -.46 + .07 * A * pump), pole=(.6, -.6, -1)), w)
    p.chest = (6 * w, 0, 9 * w)
    p.head = (2 * w + 2 * pump, 0, -9 * w)
    p.curl['R'] = 14 + 22 * w
    return p


@motion('Bow', 'GESTURE', 3.2, info='Polite bow from the hips')
def bow(u, A):
    p = Pose()
    w = hold(u, .36, .58, .3)
    p.shift = (0, -.10 * A * w, -.02)
    p.hips, p.chest = (34 * A * w, 0, 0), (12 * A * w, 0, 0)
    p.head = (10 * A * w, 0, 0)
    for s in 'LR':
        p.arm[s] = Arm(flex=4 + 40 * A * w, out=6, elbow=14)
        p.foot[s] = Foot(out=-.02, yaw=5)
    return p


# -- Emotion -------------------------------------------------------------------
@motion('Celebrate', 'EMOTION', 1.4, info='Bouncing with both fists in the air')
def celebrate(u, A):
    p = Pose()
    b = pulse(u * 2, 1)
    rise = .10 * A * max(0, sin(2 * pi * (u * 2) - pi * .5)) ** 1.2
    p.shift = (0, 0, -.03 - .10 * A * b + rise)
    for s, k in (('L', 0), ('R', .25)):
        p.foot[s] = Foot(out=.05, up=rise * .9, pitch=min(rise * 380, 34), yaw=12)
        p.arm[s] = Arm(flex=16, out=136 + 12 * A * wave(u * 2, .5), turn=-60,
                       elbow=38 + 30 * A * b)
        p.shrug[s] = 12
    p.chest = (-6 + 5 * b, 4 * A * wave(u), 7 * A * wave(u))
    p.head = (-9 + 5 * b, -4 * A * wave(u), 0)
    p.curl = {'L': 66, 'R': 66}
    return p


@motion('Think', 'EMOTION', 4.0, info='Hand to chin, looking up and away')
def think(u, A):
    p = standing(u, .5)
    p.shift = (-.045, 0, -.022)
    p.hips = (0, 3, -3)
    p.chest = (4 + 1.2 * wave(u * 2), -2, 5)
    p.head = (4 - 5 * A * wave(u, .1), 7 + 2 * wave(u), 10 * A * wave(u))
    p.arm['R'] = Arm(to=(.09, .30, -.30), near='head', pole=(.1, .35, -1), palm=25, wrist=10)
    p.arm['L'] = Arm(to=(-.12, .40, -.56), pole=(1, -.35, -.8), palm=-40)
    p.foot['L'] = Foot(out=.04, fwd=.08, yaw=16)
    p.curl = {'L': 24, 'R': 42}
    return p


@motion('Sad', 'EMOTION', 5.0, info='Slumped shoulders, head down, slow sigh')
def sad(u, A):
    p = Pose()
    sigh = wave(u)
    p.shift = (.012 * sigh, -.02, -.04)
    p.hips = (-2, 0, 0)
    p.chest = (17 * A - 2.5 * sigh, 1.5 * sigh, 0)
    p.head = (24 * A + 2 * sigh, 0, 5 * A * wave(u, .2))
    for s in 'LR':
        p.shrug[s] = -7 * A + 2.5 * sigh
        p.arm[s] = Arm(flex=14 + 1.5 * sigh, out=4, turn=16, elbow=10)
        p.foot[s] = Foot(out=-.01, yaw=2)
    p.curl = {'L': 20, 'R': 20}
    return p


# -- Performance ---------------------------------------------------------------
@motion('Singing', 'PERFORMANCE', beats=8, info='Mic held close, free hand follows the phrase')
def singing(u, A):
    p = Pose()
    w = wave(u)
    p.foot['L'], p.foot['R'] = Foot(out=.05, fwd=.06, yaw=14), Foot(out=.05, yaw=14)
    p.shift = (.05 * A * w, 0, -.03 - .012 * pulse(u * 4))
    p.hips = (0, -3 * A * w, 3 * A * w)
    p.chest = (-3 + 4 * wave(u, .25), 5 * A * w, 5 * A * w)
    p.head = (-7 - 5 * A * wave(u, .25), 5 * A * w, -3 * A * w)
    p.arm['R'] = Arm(to=(.10, .40, -.23), near='head', pole=(.7, .1, -1), palm=30)
    out = .5 - .5 * cos(2 * pi * u)
    p.arm['L'] = (Arm(flex=22, out=18, turn=20, elbow=58, palm=-20),
                  Arm(flex=46, out=56 * min(A, 1.4), turn=-14, elbow=34, palm=-80), out)
    p.curl = {'L': 12, 'R': 62}
    return p


@motion('Microphone Hold', 'PERFORMANCE', 4.0, info='Relaxed stance with the mic at the mouth')
def microphone_hold(u, A):
    p = standing(u, A)
    p.head = (-2 + 1.5 * wave(u * 2), 0, 5 * A * wave(u))
    p.arm['R'] = Arm(to=(.10, .41, -.23), near='head', pole=(.7, .1, -1), palm=30)
    p.foot['L'] = Foot(out=.04, fwd=.05, yaw=14)
    p.curl['R'] = 62
    return p


@motion('Applause', 'PERFORMANCE', .5, info='Clapping in front of the chest')
def applause(u, A):
    p = Pose()
    gap = (.5 - .5 * cos(2 * pi * u)) ** .8
    p.chest = (3 + 1.5 * gap, 0, 0)
    p.head = (-2 - 1.5 * gap, 0, 0)
    for s in 'LR':
        p.arm[s] = Arm(to=(.115 + .16 * A * gap, .52, -.30 - .03 * gap),
                       pole=(1, -.35, -.75), palm=0, wrist=-42)
        p.curl[s] = 5
    return p


# -- Turning a motion into an Action --------------------------------------------
CATEGORIES_ENUM = [(k, label, '') for k, label in CATEGORIES]
_ITEMS = {}


def motion_items(self, context):
    cat = self.category
    if cat not in _ITEMS:   # Blender needs these strings kept alive
        _ITEMS[cat] = [(m.key, m.label, m.info, i)
                       for i, m in enumerate(m for m in LIBRARY.values() if m.category == cat)]
    return _ITEMS[cat]


SOFT = .04          # seconds: how far every sudden change is spread out
SPREAD = {'JUMP': .07, 'SALUTE': .06, 'KICK': .05, 'RUN': .028}
TAPS = [(k * .75, exp(-.5 * (k * .75) ** 2)) for k in range(-3, 4)]


def smooth_pose(sample, u, spread):
    """The pose at `u`, averaged with its neighbours. Returns (pose, arm poses, weights).

    Numbers are averaged before the legs are solved, so planted feet stay planted. Arms can
    mix angles and reaching, so the solver averages their resulting rotations instead.
    """
    near = [sample(u + d * spread) for d, _ in TAPS]
    total = sum(w for _, w in TAPS)
    weights = [w / total for _, w in TAPS]
    mid = near[len(near) // 2]
    out = Pose()

    def mean(get):
        return sum(w * get(p) for w, p in zip(weights, near))
    for n in ('shift', 'hips', 'chest', 'head'):
        setattr(out, n, tuple(mean(lambda p: getattr(p, n)[i]) for i in range(3)))
    out.knees = mean(lambda p: p.knees)
    out.arm, out.curl = mid.arm, mid.curl
    for s in 'LR':
        out.shrug[s] = mean(lambda p: p.shrug[s])
        for n in ('out', 'fwd', 'up', 'pitch', 'yaw', 'orbit'):
            setattr(out.foot[s], n, mean(lambda p: getattr(p.foot[s], n)))
    return out, [p.arm for p in near], weights


def generate(rig, key, fps, start=1, cycles=1, speed=1.0, bpm=90.0, intensity=1.0,
             mirror=False, travel=False, step=2, place=(0.0, 0.0, 0.0), contact=True):
    """Build an Action for `rig`. Returns (action, place) with the ending position.

    place = (left, back, heading in degrees), used to chain motions one after another.
    """
    m = LIBRARY[key]
    if not m.loop:
        cycles = 1
    skel = Skeleton(rig)
    if contact:
        skel.body = Body(skel, [o for o in child_meshes(rig) if not o.get('figden_proxy')])
    total = max(2, round(m.cycle_seconds(bpm, speed) * fps * cycles))
    marks = sorted({*range(0, total, max(1, step)), total})
    side = -1 if mirror else 1
    left, back, heading = place
    forward = rot('Z', heading) @ Vector((0, -1, 0))
    distance = m.stride(intensity) * skel.unit if (m.stride and travel) else 0

    def place_at(u):
        d = forward * (distance * u)
        return left + d.x, back + d.y, heading + side * m.turn * ease(u if m.turn else 0)

    def sample(u):
        pose = m.func(u % 1.0 if m.loop else min(max(u, 0), 1), intensity)
        return pose.mirrored() if mirror else pose

    samples = []
    for f in marks:
        u = f / total * cycles
        pose, arms, weights = smooth_pose(sample, u, SPREAD.get(key, SOFT) * fps / total * cycles)
        D, shift = skel.solve(pose, place_at(u), arms, weights)
        samples.append(skel.channels(D, shift))
    rest_passive_bones(rig, skel)
    action = write_action(rig, f'FIGDEN {m.label}', [start + f for f in marks], samples,
                          skel.map['hips'], smooth='LOOP' if m.loop else 'ONCE')
    end = place_at(cycles)
    action['figden_end'] = end
    return action, end


def apply_motion(rig, key, fps, **options):
    action, end = generate(rig, key, fps, **options)
    assign_action(rig, action)
    return action
