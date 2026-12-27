# SPDX-License-Identifier: GPL-3.0-or-later
"""More motions for the library. Same rules as motions.py: one function per motion."""
from math import cos, pi, sin
from .motions import (bounce, ease, gait, hold, keyed, motion, pulse, standing, swing_arms,
                      wave)
from .solver import Arm, Foot, Pose

HIP = dict(to=(.40, .02, -.74), pole=(1, .5, 0), palm=40, wrist=-20)    # hand on the hip


def both(fn):
    return {'L': fn('L', 1), 'R': fn('R', -1)}


# -- Walking and moving ------------------------------------------------------------------
@motion('Jog', 'LOCOMOTION', .8, stride=lambda A: .62 * (.6 + .4 * A) / .42, info='Easy jog')
def jog(u, A):
    p = Pose()
    gait(p, u, .62 * (.6 + .4 * A), .22, .42, strike=6, push=40, width=-.04)
    p.shift = (.015 * wave(u), 0, -.05 - .04 * cos(4 * pi * (u - .18)))
    p.hips, p.chest = (5, 0, -7 * A * cos(2 * pi * u)), (4, 0, 13 * A * cos(2 * pi * u))
    p.head = (-7, 0, -6 * A * cos(2 * pi * u))
    swing_arms(p, u, 26 * A, 78, 14, out=12, lead=0)
    p.curl = {'L': 34, 'R': 34}
    return p


@motion('Catwalk', 'LOCOMOTION', 1.15, stride=lambda A: .80 / .62, info='Runway walk, feet in one line')
def catwalk(u, A):
    p = Pose()
    gait(p, u, .80, .08, .62, strike=8, push=36, width=-.085)
    c, s = cos(2 * pi * u), wave(u, -.03)
    p.shift = (.055 * A * wave(u, -.06), 0, -.032 - .014 * cos(4 * pi * u))
    p.hips, p.chest = (0, -8 * A * s, -12 * A * c), (-5, 7 * A * s, 14 * A * c)
    p.head = (2, 1 * s, -2 * A * c)
    swing_arms(p, u, 17 * A, 10, 8, out=12)
    return p


@motion('Happy Walk', 'LOCOMOTION', .95, stride=lambda A: .74 / .60, info='Bouncy and cheerful')
def happy_walk(u, A):
    p = Pose()
    gait(p, u, .74, .15 * A, .60, push=44, width=-.02)
    c = cos(2 * pi * u)
    p.shift = (.03 * wave(u), 0, -.035 - .035 * A * cos(4 * pi * u))
    p.hips, p.chest = (0, -4 * wave(u), -8 * c), (-5, 6 * A * wave(u), 14 * A * c)
    p.head = (-4, 7 * A * wave(u), -5 * c)
    swing_arms(p, u, 34 * A, 26, 26, out=14)
    return p


@motion('Tired Walk', 'LOCOMOTION', 1.7, stride=lambda A: .44 / .68, info='Slow, heavy and slumped')
def tired_walk(u, A):
    p = Pose()
    gait(p, u, .44, .04, .68, strike=4, push=20, width=-.01)
    p.shift = (.045 * wave(u, -.06), -.02, -.075 - .015 * cos(4 * pi * u))
    p.hips = (5, -4 * wave(u), -4 * cos(2 * pi * u))
    p.chest, p.head = (20 * A, 6 * wave(u), 4 * cos(2 * pi * u)), (18 * A, 5 * wave(u, .1), 0)
    swing_arms(p, u, 9, 8, 5, out=5, lead=16)
    p.shrug = {'L': -6, 'R': -6}
    return p


@motion('Limp', 'LOCOMOTION', 1.4, stride=lambda A: .46 / .62, info='Walking with a hurt leg')
def limp(u, A):
    p = Pose()
    gait(p, u, .46, .06, .62, strike=6, push=22, width=-.01)
    down = max(0, wave(u, -.02))
    p.shift = (.055 * wave(u, -.06), 0, -.04 - .06 * A * down)
    p.hips, p.chest = (6, -9 * A * down, 0), (9, 13 * A * down, 0)
    p.head = (4, -6 * down, 0)
    swing_arms(p, u, 10, 14, 8)
    p.arm['L'] = Arm(flex=20, out=10, turn=18, elbow=30)
    return p


@motion('Side Step', 'LOCOMOTION', beats=2, info='Step left and right on the spot')
def side_step(u, A):
    p = Pose()
    x = -cos(2 * pi * u)
    lift = lambda k: .08 * max(0, sin(2 * pi * u) * k) ** 1.2
    p.shift = (.13 * A * x, 0, -.05 - .02 * cos(4 * pi * u))
    p.foot = both(lambda s, k: Foot(out=.10 * A, up=lift(k), yaw=10))
    p.chest = (3, -4 * x, 0)
    p.arm = both(lambda s, k: Arm(flex=22, out=20 + 8 * x * k, turn=18, elbow=78))
    return p


# -- Dance --------------------------------------------------------------------------------------
@motion('Afro Dance', 'DANCE', beats=4, info='Low bounce, rolling shoulders and quick feet')
def afro_dance(u, A):
    p = Pose()
    b, w = bounce(p, u, 8, .03, A), wave(u * 2)
    lift = lambda k: .15 * A * max(0, w * k) ** 1.3
    p.foot = both(lambda s, k: Foot(out=.09 + .06 * max(0, w * k), up=lift(k), yaw=22,
                                    pitch=24 * max(0, w * k)))
    p.shift = (-.05 * A * w, -.03, p.shift[2] - .11)
    p.hips, p.chest = (14, 7 * A * w, 9 * A * wave(u)), (8 + 6 * b, -10 * A * w, -8 * A * wave(u))
    p.head = (-14 + 5 * b, 4 * w, 0)
    p.shrug = both(lambda s, k: 9 * A * wave(u * 4) * k)
    p.arm = both(lambda s, k: Arm(flex=36 + 22 * A * w * k, out=30 + 10 * b, turn=20,
                                  elbow=82 - 18 * A * w * k, palm=20))
    p.curl = {'L': 24, 'R': 24}
    return p


@motion('Amapiano', 'DANCE', beats=8, info='Smooth slides, knee dips and loose arms')
def amapiano(u, A):
    p = Pose()
    b, w, slow = bounce(p, u, 8, .025, A), wave(u * 2), wave(u)
    slide = keyed(u * 2 % 1, (0, 0), (.3, 1), (.55, 1), (.85, 0), (1, 0))
    left = u < .5
    p.foot['L'] = Foot(out=.05 + .20 * A * slide * left, yaw=16, pitch=16 * slide * left)
    p.foot['R'] = Foot(out=.05 + .20 * A * slide * (not left), yaw=16, pitch=16 * slide * (not left))
    p.shift = (-.04 * A * slide * (1 if left else -1), 0, p.shift[2] - .09 - .05 * A * slide)
    p.hips, p.chest = (7, 6 * A * w, 10 * A * slow), (6 + 4 * b, -9 * A * w, -12 * A * slow)
    p.head = (-6 + 5 * b, 5 * A * w, 6 * slow)
    p.arm = both(lambda s, k: Arm(flex=28 + 30 * A * wave(u * 2, .25 * k), out=26 + 14 * slow * k,
                                  turn=12, elbow=62 + 30 * A * wave(u * 2, .1), palm=10 * w))
    return p


@motion('Hip Sway', 'DANCE', beats=4, info='Slow side-to-side hips')
def hip_sway(u, A):
    p = Pose()
    w, r = wave(u), wave(u, .25)
    p.foot = both(lambda s, k: Foot(out=.05, yaw=12, pitch=14 * max(0, -w * k)))
    p.shift = (.10 * A * w, .03 * A * r, -.07 + .015 * cos(4 * pi * u))
    p.hips, p.chest = (2, -11 * A * w, 9 * A * r), (0, 15 * A * w, -10 * A * r)
    p.head = (-2, -8 * A * w, 4 * r)
    p.arm = both(lambda s, k: Arm(flex=30 + 12 * r * k, out=48 + 12 * w * k, turn=10,
                                  elbow=72 + 14 * r, palm=-20, wrist=-14 * w * k))
    return p


@motion('Body Wave', 'DANCE', beats=4, info='A wave rolling down from head to knees')
def body_wave(u, A):
    p = Pose()
    a = lambda d: wave(u, -d)
    p.foot = both(lambda s, k: Foot(out=.06, yaw=14))
    p.shift = (0, .05 * A * a(.45), -.07 - .04 * A * a(.6))
    p.head, p.chest = (15 * A * a(0), 0, 0), (17 * A * a(.17), 0, 0)
    p.hips = (13 * A * a(.38), 0, 0)
    p.arm = both(lambda s, k: Arm(flex=14 + 16 * A * a(.2), out=22 + 6 * a(.3), elbow=40 + 16 * a(.4)))
    p.shrug = both(lambda s, k: 5 * a(.08))
    return p


@motion('Disco', 'DANCE', beats=4, info='Point up, point down')
def disco(u, A):
    p = Pose()
    bounce(p, u, 4, .03, A)
    up = ease(.5 + .75 * wave(u, .25))
    p.foot['L'], p.foot['R'] = Foot(out=.12, yaw=20), Foot(out=.08, yaw=24, pitch=22 * up)
    p.shift = (.07 * A * (1 - 2 * up), 0, p.shift[2] - .04)
    p.hips, p.chest = (0, 9 * A * (up - .5), 6), (0, -14 * A * (up - .5), -14 * (up - .5))
    p.head = (-6 * up, -6 * (up - .5), -20 * (up - .5))
    p.arm['R'] = (Arm(flex=34, out=-16, turn=20, elbow=22), Arm(flex=30, out=146, elbow=8), up)
    p.arm['L'] = Arm(**HIP)
    p.curl = {'L': 30, 'R': (4, 66)}
    p.shrug['R'] = 14 * up
    return p


@motion('Twist', 'DANCE', beats=2, info='Hips one way, shoulders the other')
def twist(u, A):
    p = Pose()
    w = wave(u)
    p.foot = both(lambda s, k: Foot(out=.03, pitch=18, yaw=8 + 20 * A * w * k))
    p.shift = (.03 * wave(u, .25), 0, -.12 - .03 * cos(4 * pi * u))
    p.hips, p.chest, p.head = (8, 0, 24 * A * w), (4, 0, -40 * A * w), (-8, 0, 16 * A * w)
    p.arm = both(lambda s, k: Arm(flex=26 - 20 * A * w * k, out=24, turn=14, elbow=84))
    p.curl = {'L': 46, 'R': 46}
    return p


@motion('Robot', 'DANCE', beats=8, info='Sharp locked poses')
def robot(u, A):
    p = Pose()
    snap = lambda *v: _snap(u, v)
    p.foot = both(lambda s, k: Foot(out=.05, yaw=8))
    p.shift = (.02 * snap(0, 1, 1, -1, -1, 0, 1, -1), 0, -.03)
    p.hips = (snap(0, 0, 14, 14, 0, 0, 8, 0), 0, 0)
    p.chest = (0, 0, A * snap(0, 26, 26, -26, -26, 0, 20, -20))
    p.head = (0, 0, A * snap(30, 30, -30, -30, 30, 0, -30, 30))
    p.arm['L'] = Arm(flex=snap(80, 80, 0, 0, 80, 40, 0, 80), out=snap(6, 6, 60, 60, 6, 40, 80, 6),
                     turn=0, elbow=snap(4, 90, 90, 90, 90, 90, 90, 4))
    p.arm['R'] = Arm(flex=snap(0, 0, 80, 80, 0, 40, 80, 0), out=snap(60, 60, 6, 6, 80, 40, 6, 60),
                     turn=0, elbow=snap(90, 90, 90, 4, 90, 90, 4, 90))
    p.curl = {'L': 2, 'R': 2}
    return p


def _snap(u, values):
    """Hold each value for a beat, moving between them quickly."""
    x = (u % 1) * len(values)
    i = int(x) % len(values)
    a, b = values[i - 1], values[i]
    return a + (b - a) * ease((x - int(x)) / .22)


@motion('Salsa Step', 'DANCE', beats=8, info='Forward and back basic step with hip action')
def salsa(u, A):
    p = Pose()
    f = keyed(u, (0, 0), (.10, 1), (.25, 1), (.38, 0), (1, 0)) * .22 * A
    g = keyed(u, (0, 0), (.5, 0), (.60, 1), (.75, 1), (.88, 0), (1, 0)) * .22 * A
    up = lambda a, b: .05 * sin(pi * min(max((u - a) / (b - a), 0), 1))
    p.foot['L'] = Foot(fwd=f, up=up(0, .10) + up(.25, .38), yaw=10)
    p.foot['R'] = Foot(fwd=-g, up=up(.5, .60) + up(.75, .88), yaw=10)
    w = wave(u * 2)
    p.shift = (.06 * A * w, (f - g) * .5, -.06)
    p.hips, p.chest = (2, -9 * A * w, 11 * A * w), (0, 9 * A * w, -12 * A * w)
    p.head = (0, -3 * w, 2 * w)
    p.arm = both(lambda s, k: Arm(flex=34 + 18 * A * w * k, out=26, turn=16, elbow=84))
    p.curl = {'L': 34, 'R': 34}
    return p


@motion('Clap Dance', 'DANCE', beats=4, info='Side to side, clap on two and four')
def clap_dance(u, A):
    p = Pose()
    b, x = bounce(p, u, 4, .035, A), -cos(2 * pi * u)
    shut = pulse(u * 2 + .5, 4)
    p.foot = both(lambda s, k: Foot(out=.11, yaw=16, pitch=20 * max(0, -x * k)))
    p.shift = (.09 * A * x, 0, p.shift[2] - .05)
    p.hips, p.chest, p.head = (3, 3 * x, 0), (4, 8 * A * x, 8 * x), (4 * b - 3, 6 * A * x, 0)
    p.arm = both(lambda s, k: Arm(to=(.115 + .30 * A * (1 - shut), .50, -.18 - .10 * (1 - shut)),
                                  pole=(1, -.35, -.75), wrist=-42 * shut))
    return p


@motion('Hands Up', 'HIPHOP', beats=4, info='Wave your hands in the air')
def hands_up(u, A):
    p = Pose()
    b, w = bounce(p, u, 4, .05, A), wave(u)
    p.foot = both(lambda s, k: Foot(out=.10, yaw=16))
    p.shift = (.07 * A * w, 0, p.shift[2] - .03)
    p.hips, p.chest, p.head = (0, -4 * w, 0), (-3, 9 * A * w, 0), (-6 + 5 * b, 4 * w, 0)
    p.arm = both(lambda s, k: Arm(flex=10, out=148 - 14 * A * w * k, turn=-84, elbow=16 + 8 * b))
    p.shrug = {'L': 14, 'R': 14}
    p.curl = {'L': 5, 'R': 5}
    return p


@motion('Cross Arms', 'HIPHOP', beats=8, info='Arms folded, nodding to the beat')
def cross_arms(u, A):
    p = Pose()
    b = bounce(p, u, 8, .015, A)
    p.foot = both(lambda s, k: Foot(out=.09, yaw=20))
    p.shift = (.02 * wave(u), 0, p.shift[2])
    p.chest, p.head = (-4 + 2 * b, 0, 4 * wave(u)), (3 + 10 * A * b - 4, 4 * wave(u), -3 * wave(u))
    p.arm['L'] = Arm(to=(-.18, .38, -.36), pole=(1, .1, -.9), palm=-20)
    p.arm['R'] = Arm(to=(-.18, .45, -.30), pole=(1, .1, -.9), palm=-20)
    return p


# -- Gestures ---------------------------------------------------------------------------------------
@motion('Nod Yes', 'GESTURE', 2.0, info='Agree')
def nod_yes(u, A):
    p = standing(u)
    p.head = (4 + 13 * A * wave(u * 3) * hold(u, .15, .8), 0, 0)
    return p


@motion('Shake No', 'GESTURE', 2.0, info='Disagree')
def shake_no(u, A):
    p = standing(u)
    p.head = (3, 0, 24 * A * wave(u * 3) * hold(u, .15, .8))
    return p


@motion('Shrug', 'GESTURE', 2.2, info='I do not know')
def shrug(u, A):
    p = standing(u)
    w = hold(u, .30, .62, .2)
    p.shrug = {'L': 17 * A * w, 'R': 17 * A * w}
    up = Arm(flex=22, out=26, turn=-28, elbow=86, palm=-80)
    p.arm = {'L': (Arm(), up, w), 'R': (Arm(), up, w)}
    p.head = (4 * w, 10 * A * w, 0)
    return p


@motion('Talk', 'GESTURE', 5.0, info='Explaining with both hands')
def talk(u, A):
    p = standing(u, 1)
    a, b = wave(u * 2) * .5 + .5, wave(u * 3, .2) * .5 + .5
    p.chest = (3 + 2 * b, 2 * wave(u), 6 * A * wave(u))
    p.head = (3 * wave(u * 3), 4 * wave(u * 2, .1), 8 * A * wave(u, .1))
    p.arm['L'] = Arm(flex=22 + 24 * A * a, out=16 + 14 * b, turn=4, elbow=82 - 16 * a, palm=-60 * b)
    p.arm['R'] = Arm(flex=22 + 24 * A * b, out=16 + 14 * a, turn=4, elbow=82 - 16 * b, palm=-60 * a)
    return p


@motion('Salute', 'GESTURE', 2.8, info='Hand to the brow')
def salute(u, A):
    p = standing(u, .2)
    w = hold(u, .28, .70, .14)
    p.arm['R'] = (Arm(), Arm(to=(.30, .16, .20), near='head', pole=(1, .1, -.2), palm=40), w)
    p.chest = (-4 * w, 0, 0)
    p.curl['R'] = 14 - 12 * w
    return p


@motion('Blow a Kiss', 'GESTURE', 2.8, info='Hand to the lips, then away')
def blow_kiss(u, A):
    p = standing(u)
    near = Arm(to=(.08, .34, -.22), near='head', pole=(.8, .1, -1), palm=30)
    away = Arm(flex=70, out=20, turn=-10, elbow=30, palm=-70)
    p.arm['R'] = ((Arm(), near, ease(u / .30)) if u < .42 else
                  (near, away, ease((u - .42) / .22)) if u < .74 else
                  (away, Arm(), ease((u - .74) / .24)))
    p.head = (8 * hold(u, .25, .45) - 6 * hold(u, .6, .75), 6 * hold(u, .3, .8), 0)
    p.chest = (5 * hold(u, .55, .75), 0, 0)
    return p


@motion('Phone Call', 'GESTURE', 5.0, info='Talking on the phone')
def phone_call(u, A):
    p = standing(u, 1)
    p.head = (3 + 3 * wave(u * 3), -8, 7 * A * wave(u))
    p.arm['R'] = Arm(to=(.24, .06, -.10), near='head', pole=(.9, -.1, -1), palm=-25)
    p.arm['L'] = Arm(flex=18 + 14 * A * (wave(u * 2) * .5 + .5), out=14, elbow=70, palm=-40)
    p.curl = {'L': 14, 'R': 48}
    return p


@motion('Look Around', 'GESTURE', 5.0, info='Searching left and right')
def look_around(u, A):
    p = standing(u)
    y = keyed(u, (0, 0), (.18, 1), (.40, 1), (.62, -1), (.84, -1), (1, 0)) * A
    p.head, p.chest, p.hips = (-3, 0, 48 * y), (0, 0, 20 * y), (0, 0, 6 * y)
    return p


@motion('Hands on Hips', 'GESTURE', 4.0, info='Confident waiting pose')
def hands_on_hips(u, A):
    p = standing(u, 1)
    p.foot = both(lambda s, k: Foot(out=.06, yaw=16))
    p.hips, p.chest = (0, 3 * A * wave(u), 0), (-4, -3 * A * wave(u), 0)
    p.head = (0, 4, 8 * A * wave(u, .1))
    p.arm = {'L': Arm(**HIP), 'R': Arm(**HIP)}
    p.curl = {'L': 34, 'R': 34}
    return p


# -- Emotion -------------------------------------------------------------------------------------------
@motion('Laugh', 'EMOTION', 2.4, info='Shaking with laughter')
def laugh(u, A):
    p = Pose()
    shake, lean = wave(u * 6), .5 - .5 * cos(2 * pi * u)
    p.shift = (0, -.02 * lean, -.04 - .008 * shake)
    p.hips = (8 * lean, 0, 0)
    p.chest, p.head = (16 * A * lean - 6 + 2.5 * A * shake, 0, 0), (-16 + 14 * lean + 2 * shake, 0, 0)
    p.shrug = {'L': 5 + 4 * shake, 'R': 5 + 4 * shake}
    p.arm['L'] = Arm(to=(-.02, .30, -.62), pole=(1, .2, -.6))
    p.arm['R'] = Arm(flex=14 + 10 * lean, out=16, elbow=46 + 5 * shake)
    return p


@motion('Angry', 'EMOTION', 2.4, info='Fists shaking, leaning in')
def angry(u, A):
    p = Pose()
    t, w = wave(u * 4), wave(u)
    p.foot['L'], p.foot['R'] = Foot(out=.05, fwd=.10, yaw=12), Foot(out=.07, fwd=-.08, yaw=20)
    p.shift = (0, .05, -.07 - .01 * t)
    p.hips, p.chest = (9, 0, 5 * w), (13 * A, 0, 7 * A * w)
    p.head = (-10, 0, 8 * A * t * .5)
    p.shrug = {'L': 9, 'R': 9}
    p.arm = both(lambda s, k: Arm(flex=22 + 9 * A * t * k, out=22, turn=14, elbow=92 + 7 * t))
    p.curl = {'L': 72, 'R': 72}
    return p


@motion('Scared', 'EMOTION', 2.0, info='Shrinking back and trembling')
def scared(u, A):
    p = Pose()
    t = wave(u * 8) * A
    p.shift = (.004 * t, -.07, -.13)
    p.foot = both(lambda s, k: Foot(out=-.01, yaw=0))
    p.hips, p.chest = (10, 0, 8 + t), (12, 0, 10 + t)
    p.head = (-6, 0, 14 + 2 * t + 12 * wave(u))
    p.shrug = {'L': 15 + t, 'R': 15 - t}
    p.arm = both(lambda s, k: Arm(to=(.10 + .008 * t, .36, -.12), pole=(.8, .1, -1), palm=30,
                                  wrist=-24))
    return p


# -- Action -------------------------------------------------------------------------------------------------
@motion('Boxing', 'ACTION', 1.2, info='Jab and cross')
def boxing(u, A):
    p = Pose()
    jab, cross = hold(u, .16, .20, .10), hold(u, .62, .66, .12)
    p.foot['L'], p.foot['R'] = Foot(out=.05, fwd=.16, yaw=2), Foot(out=.08, fwd=-.16, yaw=34,
                                                                   pitch=14 + 16 * cross)
    p.shift = (0, .03 * cross, -.10 - .015 * cos(4 * pi * u))
    p.hips, p.chest = (5, 0, -16 + 20 * A * cross), (9, 0, -14 - 12 * jab + 40 * A * cross)
    p.head = (2, 0, 26 + 8 * jab - 54 * A * cross)
    guard = Arm(to=(.13, .36, -.16), near='head', pole=(.5, .1, -1), palm=-10)
    p.arm['L'] = (guard, Arm(flex=88, out=2, turn=0, elbow=6, palm=80), jab)
    p.arm['R'] = (guard, Arm(flex=88, out=-6, turn=0, elbow=6, palm=80), cross)
    p.curl = {'L': 76, 'R': 76}
    return p


@motion('Kick', 'ACTION', 1.6, info='High front kick')
def kick(u, A):
    p = Pose()
    lift = keyed(u, (.12, 0), (.32, .55), (.44, 1), (.56, .55), (.80, 0))
    out = keyed(u, (.28, 0), (.44, 1), (.60, 0))
    p.foot['R'] = Foot(fwd=.12 * lift + .62 * A * out, up=.78 * min(A, 1.15) * lift, pitch=-20 * out,
                       yaw=4)
    p.foot['L'] = Foot(yaw=26)
    p.shift = (.06 * ease(lift * 1.5), 0, -.04)
    p.hips, p.chest = (-16 * out, 0, 14 * out), (6 * lift, 0, -10 * out)
    p.arm['L'] = Arm(flex=34, out=26, turn=20, elbow=96)
    p.arm['R'] = Arm(flex=26 - 40 * out, out=32, turn=10, elbow=80 - 40 * out)
    p.curl = {'L': 70, 'R': 70}
    return p


@motion('Squats', 'ACTION', 2.0, info='Exercise squats')
def squats(u, A):
    p = Pose()
    d = .5 - .5 * cos(2 * pi * u)
    p.foot = both(lambda s, k: Foot(out=.07, yaw=16))
    p.shift = (0, -.16 * A * d, -.02 - .46 * min(A, 1.1) * d)
    p.hips, p.chest, p.head = (34 * d, 0, 0), (6 * d, 0, 0), (-28 * d, 0, 0)
    p.knees = 10 * d
    p.arm = both(lambda s, k: Arm(flex=6 + 80 * d, out=6, turn=4, elbow=12))
    return p


@motion('Jumping Jacks', 'ACTION', 1.0, info='Star jumps')
def jumping_jacks(u, A):
    p = Pose()
    w = .5 - .5 * cos(2 * pi * u)
    air = abs(sin(2 * pi * u)) ** 1.5
    p.foot = both(lambda s, k: Foot(out=-.02 + .26 * A * w, up=.05 * air, pitch=16 * air, yaw=8))
    p.shift = (0, 0, -.06 - .03 * w + .06 * air)
    p.arm = both(lambda s, k: Arm(flex=4, out=10 + 150 * w, elbow=10))
    p.shrug = {'L': 14 * w, 'R': 14 * w}
    return p


@motion('Stretch', 'ACTION', 5.0, info='Reach up and lean to each side')
def stretch(u, A):
    p = Pose()
    w, x = hold(u, .22, .80, .2), keyed(u, (.20, 0), (.36, 1), (.48, 1), (.64, -1), (.76, -1), (.9, 0))
    p.foot = both(lambda s, k: Foot(out=.06, yaw=12))
    p.shift = (-.04 * A * x, 0, -.015)
    p.hips, p.chest, p.head = (0, 5 * A * x, 0), (-6 * w, 20 * A * x, 0), (-8 * w, 6 * x, 0)
    up = Arm(flex=14, out=162, elbow=14)
    p.arm = {'L': (Arm(), up, w), 'R': (Arm(), up, w)}
    p.shrug = {'L': 14 * w, 'R': 14 * w}
    return p


@motion('Guitar', 'PERFORMANCE', beats=4, info='Strumming a guitar')
def guitar(u, A):
    p = Pose()
    b, w = bounce(p, u, 4, .02, A), wave(u)
    p.foot['L'], p.foot['R'] = Foot(out=.10, fwd=.06, yaw=14), Foot(out=.08, yaw=22)
    p.shift = (.03 * w, 0, p.shift[2] - .03)
    p.chest, p.head = (6 + 3 * b, 4 * A * w, 8), (10 * A * b, -4 * w, 10)
    p.arm['L'] = Arm(to=(.50, .52, -.34 + .03 * w), pole=(.6, -.2, -1), palm=-70)
    p.arm['R'] = Arm(to=(.06, .38, -.54 + .06 * A * wave(u * 4)), pole=(1, -.4, .2), palm=10)
    p.curl = {'L': 44, 'R': 34}
    return p


@motion('DJ', 'PERFORMANCE', beats=8, info='One hand on the deck, one on the headphones')
def dj(u, A):
    p = Pose()
    b = bounce(p, u, 8, .025, A)
    p.foot = both(lambda s, k: Foot(out=.10, yaw=16))
    p.hips, p.chest = (5, 0, 0), (10 + 5 * A * b, -4, 6 * wave(u))
    p.head = (6 + 9 * A * b, -9, 0)
    p.arm['L'] = Arm(to=(.22, .05, -.03), near='head', pole=(1, 0, -.8), palm=20)
    p.arm['R'] = Arm(to=(.24 + .05 * A * wave(u * 4), .62, -.60), pole=(1, -.2, -.6), palm=70)
    return p
