# SPDX-License-Identifier: GPL-3.0-or-later
"""The big motion library. Every motion is a few lines of maths, not a recording, so hundreds of
them take no room and none of them is calculated before it is clicked.

Walks, dances and one-off gestures are assembled from the small building blocks below.
Names of real dances mean 'in the style of'.
"""
from math import cos, pi, sin
from .motions import (LIBRARY, Motion, bounce, ease, gait, hold, keyed, pulse, standing,
                      swing_arms, wave)
from .moves import HIP, both
from .solver import Arm, Foot, Pose

FIST = {'L': 72, 'R': 72}
FLAT = {'L': 4, 'R': 4}


def add(label, category, func, seconds=2.0, beats=0, stride=None, info='', loop=True, key=None):
    key = key or ''.join(c if c.isalnum() else '_' for c in label.upper())
    assert key not in LIBRARY, key
    LIBRARY[key] = Motion(key, func, label, category, seconds, beats, stride, 0, loop, info)


def arms(left, right=None):
    return {'L': left, 'R': right or left}


def reach(x, y, z, near=None, pole=(1, -.35, -.8), **kw):
    """Hand at a place: x to its own side, y forward, z up from the shoulders."""
    return Arm(to=(x, y, z), pole=pole, **(dict(near=near) if near else {}), **kw)


REST = Arm(flex=4, out=9, elbow=15)


# -- Walks ------------------------------------------------------------------------------------
def walk(label, info, seconds=1.1, length=.7, height=.09, stance=.62, strike=14, push=34, width=-.02,
         low=.035, bob=.016, sway=.03, back=0.0, lean=(2, 1, -2), roll=(3, 3), twist=(7, 12, 6),
         swing=(20, 14, 14), out=8, lead=4, curl=None, extra=None, beats=0, backwards=False):
    """lean: hips, chest, head forward. twist: hips, chest, head. swing: arm, elbow, bend."""
    def func(u, A):
        p, v = Pose(), 1 - u if backwards else u
        gait(p, v, length, height, stance, strike, push, width)
        c = cos(2 * pi * v)
        p.shift = (sway * A * wave(v, -.06), back, -low - bob * cos(4 * pi * v))
        p.hips = (lean[0], -roll[0] * A * wave(v, -.03), -twist[0] * A * c)
        p.chest = (lean[1], roll[1] * A * wave(v, -.03), twist[1] * A * c)
        p.head = (lean[2], 0, -twist[2] * A * c)
        swing_arms(p, v, swing[0] * A, swing[1], swing[2], out, lead)
        if curl is not None:
            p.curl = {'L': curl, 'R': curl}
        if extra:
            extra(p, v, A)
        return p
    add(label, 'LOCOMOTION', func, seconds, beats, (lambda A: (-1 if backwards else 1) * length / stance), info)


def fixed(left=None, right=None, curl=None):
    """Arms doing something else while the legs walk."""
    def extra(p, u, A):
        if left:
            p.arm['L'] = left(u, A) if callable(left) else left
        if right:
            p.arm['R'] = right(u, A) if callable(right) else right
        if curl:
            p.curl = dict(curl)
    return extra


walk('Stroll', 'Slow and relaxed', 1.45, .58, .06, .66, twist=(5, 8, 3), swing=(13, 12, 8))
walk('Power Walk', 'Fast walk with bent arms', .82, .84, .10, .58, twist=(12, 18, 6), swing=(34, 78, 14), lean=(5, 4, -6), curl=50)
walk('Proud Walk', 'Chest out, chin up', 1.2, .74, .08, twist=(5, 9, 2), lean=(-2, -9, -5), swing=(18, 10, 8), out=15)
walk('Shy Walk', 'Small steps, looking down', 1.25, .42, .05, .66, sway=.02, lean=(3, 10, 20), swing=(6, 20, 4), out=3,
     extra=lambda p, u, A: p.shrug.update(L=9, R=9))
walk('Cowboy Walk', 'Wide legs, thumbs near the belt', 1.25, .62, .06, width=.06, low=.06, sway=.055, roll=(6, 8), swing=(9, 30, 8), out=24, lead=0)
walk('Old Person Walk', 'Bent back and careful steps', 1.7, .32, .04, .70, strike=2, push=14, width=.02, low=.10, lean=(14, 22, -16), twist=(3, 5, 2),
     swing=(6, 34, 4), lead=18)
walk('Walking Stick', 'Leaning on a stick', 1.7, .38, .05, .70, strike=4, push=16, low=.07, lean=(9, 14, -10), twist=(3, 4, 2), swing=(8, 18, 5),
     extra=fixed(right=lambda u, A: Arm(flex=26 + 9 * cos(2 * pi * u), out=12, turn=6, elbow=26, palm=30), curl={'L': 14, 'R': 62}))
walk('Toddler Walk', 'Wobbly first steps', .95, .30, .09, .60, strike=0, push=10, width=.07, low=.07, sway=.06, roll=(8, 11), lean=(-2, 6, -6), swing=(5, 60, 8), out=62)
walk('Zombie Walk', 'Stiff, arms stretched out', 1.9, .36, .03, .72, strike=0, push=12, width=.03, low=.06, sway=.06, roll=(7, 12), lean=(4, 8, 12),
     extra=lambda p, u, A: (p.arm.update(L=Arm(flex=76 + 5 * wave(u), out=4, elbow=10, wrist=26), R=Arm(flex=68 + 6 * wave(u, .3), out=8, elbow=18, wrist=34)),
                            setattr(p, 'head', (14, 16 + 4 * wave(u), 6 * wave(u, .2)))))
walk('Drunk Walk', 'Staggering from side to side', 1.6, .40, .08, .64, strike=4, push=20, width=.03, low=.08, sway=.12, roll=(9, 15), lean=(5, 9, 8), twist=(10, 16, 12),
     swing=(16, 24, 14), out=24)
walk('Robot Walk', 'Stiff and mechanical', 1.3, .50, .10, .58, strike=0, push=4, bob=.004, sway=.012, roll=(0, 0), twist=(0, 0, 0), swing=(26, 88, 0), out=6, curl=2)
walk('Goose Step', 'Parade march with straight legs', 1.1, .72, .34, .56, strike=-24, push=16, bob=.008, lean=(-2, -5, 0), twist=(3, 6, 0), swing=(46, 6, 26), curl=60)
walk('Tiptoe', 'Quietly on the toes', 1.2, .40, .10, .60, strike=-28, push=38, low=-.015, bob=.010, lean=(4, 6, -8), swing=(8, 70, 8), out=26, lead=14)
walk('Walk Backwards', 'Stepping back carefully', 1.3, .50, .08, .64, strike=-10, push=20, lean=(3, 3, -4), swing=(12, 18, 8), backwards=True)
walk('Crouch Walk', 'Low, knees bent', 1.4, .52, .12, .64, strike=-4, push=26, low=.30, back=-.06, lean=(26, 16, -34), twist=(6, 8, 3), swing=(12, 78, 10), out=16, lead=24)
walk('Carry a Box', 'Both hands hold a box', 1.25, .52, .07, .64, lean=(-2, -7, 2), twist=(4, 4, 2),
     extra=fixed(*[lambda u, A: reach(.24, .55, -.44 + .012 * cos(4 * pi * u), palm=-60)] * 2, curl={'L': 40, 'R': 40}))
walk('Load on Head', 'One hand steadies a load on the head', 1.3, .56, .06, .66, bob=.008, sway=.035, roll=(6, 5), twist=(8, 5, 0), lean=(0, -3, 0),
     extra=fixed(right=Arm(flex=10, out=146, turn=0, elbow=58, palm=20)))
walk('Bucket Walk', 'A full bucket in one hand', 1.25, .50, .06, .65, sway=.03, roll=(4, 0), lean=(2, 3, 0),
     extra=lambda p, u, A: (p.arm.update(R=Arm(flex=3, out=4, elbow=4), L=Arm(flex=8, out=38, elbow=14)),
                            setattr(p, 'chest', (3, 9, 5 * cos(2 * pi * u))), p.curl.update(R=74), p.shrug.update(R=-6, L=6)))
walk('Phone Walk', 'Talking on the phone', 1.25, .60, .07,
     extra=lambda p, u, A: (p.arm.update(R=reach(.24, .06, -.10, 'head', (.9, -.1, -1), palm=20)), p.curl.update(R=48), setattr(p, 'head', (3, -7, 6 * wave(u)))))
walk('Texting Walk', 'Eyes on the phone', 1.45, .48, .06, .66, lean=(2, 9, 26), twist=(4, 5, 0),
     extra=fixed(reach(.05, .46, -.30, palm=-50), reach(.05, .44, -.31, palm=-50), {'L': 46, 'R': 46}))
walk('Hands in Pockets', 'Casual, hands in the pockets', 1.3, .60, .07, twist=(6, 7, 3), lean=(1, 4, 0),
     extra=fixed(*[lambda u, A: reach(.33, .10, -.84, pole=(1, -.8, 0), palm=10)] * 2, curl={'L': 24, 'R': 24}))
walk('Push a Cart', 'Leaning into a cart', 1.3, .60, .08, .64, strike=8, push=42, lean=(16, 14, -18), twist=(5, 4, 2),
     extra=fixed(*[reach(.24, .68, -.40, palm=70, wrist=-20)] * 2, curl={'L': 60, 'R': 60}))
walk('Umbrella Walk', 'Under an umbrella', 1.2, .60, .07,
     extra=lambda p, u, A: (p.arm.update(R=reach(.16, .34, -.18 + .01 * cos(4 * pi * u), pole=(.7, .1, -1))), p.curl.update(R=74)))
walk('Strut', 'Sharp hips and one hand on the hip', 1.05, .74, .08, .60, width=-.07, sway=.05, roll=(8, 7), twist=(12, 13, 4), lean=(0, -6, 0),
     swing=(22, 8, 8), out=14, extra=fixed(left=Arm(**HIP)))
walk('Sprint', 'As fast as possible', .52, 1.0, .42, .30, strike=-6, push=54, width=-.06, low=.06, bob=-.035, lean=(15, 9, -18), twist=(11, 22, 10), swing=(54, 88, 16), curl=20, lead=-4)
walk('Ninja Run', 'Leaning forward, arms behind', .60, .84, .24, .38, strike=-4, push=46, width=-.05, low=.12, bob=-.015, lean=(26, 22, -38), twist=(5, 5, 2),
     extra=lambda p, u, A: p.arm.update(L=Arm(flex=-52 + 4 * wave(u), out=16, elbow=6), R=Arm(flex=-52 - 4 * wave(u), out=16, elbow=6)))
walk('Panic Run', 'Running with waving arms', .62, .72, .30, .38, strike=0, push=44, low=.06, bob=-.03, lean=(4, -4, -6), twist=(8, 12, 10),
     extra=lambda p, u, A: p.arm.update(both(lambda s, k: Arm(flex=20, out=128 + 18 * wave(u * 2, .1 * k), elbow=46 + 22 * wave(u * 2, .25 * k)))))
walk('Run Backwards', 'Quick steps back', .72, .50, .18, .42, strike=-14, push=26, low=.08, bob=-.02, lean=(8, 6, -10), swing=(20, 82, 12), out=14, backwards=True)
walk('High Knees', 'Running with knees up high', .62, .34, .52, .40, strike=-16, push=34, low=.03, bob=-.03, lean=(0, 2, -2), twist=(5, 12, 5), swing=(42, 86, 12), curl=30)
walk('Heavy Walk', 'Like a giant', 1.8, .62, .13, .68, strike=2, push=18, width=.07, low=.09, bob=.035, sway=.08, roll=(6, 10), twist=(9, 14, 5), lean=(5, 10, -4), swing=(18, 28, 8), out=30, curl=50)
walk('Cool Walk', 'Dipping on every second step', 1.15, .62, .08, .63, sway=.045, roll=(5, 9), twist=(8, 14, 5), swing=(24, 18, 12), out=16,
     extra=lambda p, u, A: setattr(p, 'shift', (p.shift[0], 0, p.shift[2] - .045 * A * max(0, wave(u, .05)))))
walk('Dog Walk', 'Holding a lead that pulls', 1.1, .60, .08, lean=(0, -5, 2),
     extra=lambda p, u, A: (p.arm.update(R=Arm(flex=48 + 7 * wave(u * 2) + 5 * wave(u), out=6, elbow=16)), p.curl.update(R=74)))


def hopping(label, info, seconds, feet, low=.06, rise=.16, arm=None, lean=6, category='LOCOMOTION', beats=0):
    """Jumps on the spot. feet(u, up, A) gives both feet, `up` being how high the body is."""
    def func(u, A):
        p = Pose()
        up = rise * A * max(0, sin(pi * keyed(u, (.18, 0), (.82, 1)))) if .18 < u < .82 else 0.0
        press = keyed(u, (0, .8), (.10, 1), (.20, 0), (.80, 0), (.90, .9), (1, .8))
        p.shift = (0, 0, -low * (.35 + press) + up)
        p.hips, p.chest, p.head = (lean * press, 0, 0), (lean * press, 0, 0), (-lean * press, 0, 0)
        p.foot = feet(u, up, A)
        p.arm = arm(u, press, A) if arm else both(lambda s, k: Arm(flex=30 * (1 - press) - 12 * press, out=16, elbow=36))
        return p
    add(label, category, func, seconds, beats, info=info)


tip = lambda up: min(up * 260, 34)
hopping('Hop on One Leg', 'Balancing on the left foot', .7,
        lambda u, up, A: {'L': Foot(out=-.05, up=up, pitch=tip(up)), 'R': Foot(fwd=-.22, up=.30 + up, pitch=52)},
        arm=lambda u, w, A: both(lambda s, k: Arm(flex=8, out=58 - 14 * w, elbow=20)))
hopping('Bunny Hop', 'Little hops with paws up', .7, lambda u, up, A: both(lambda s, k: Foot(out=-.03, up=up, pitch=tip(up))), .10, .14,
        lambda u, w, A: both(lambda s, k: Arm(flex=42, out=8, turn=14, elbow=118, wrist=52)))
hopping('Maasai Jump', 'High, straight jumps with still arms', .85, lambda u, up, A: both(lambda s, k: Foot(out=-.05, up=up * .96, pitch=tip(up))), .05, .34,
        lambda u, w, A: both(lambda s, k: Arm(flex=2, out=5, elbow=4)), 1, 'AFRICAN')
hopping('Rope Skipping', 'Skipping with a rope', .5, lambda u, up, A: both(lambda s, k: Foot(out=-.04, up=up, pitch=tip(up) + 6)), .04, .09,
        lambda u, w, A: both(lambda s, k: Arm(flex=8 + 6 * wave(u), out=26 + 5 * wave(u, .25), elbow=66, palm=-30)), 2, 'SPORT')
hopping('Excited Hops', 'Cannot wait', .55, lambda u, up, A: both(lambda s, k: Foot(out=.0, up=up, pitch=tip(up))), .06, .09,
        lambda u, w, A: both(lambda s, k: reach(.12, .34, -.24 + .05 * w, pole=(.9, 0, -1))), 2, 'EMOTION')
hopping('Punk Jump', 'Pogo with a fist in the air', .6, lambda u, up, A: both(lambda s, k: Foot(out=.05, up=up, pitch=tip(up), yaw=10)), .08, .20,
        lambda u, w, A: {'R': Arm(flex=20, out=140, elbow=20 + 40 * w), 'L': Arm(flex=10, out=26, elbow=60)}, 6, 'DANCE', 1)


# -- Dances -------------------------------------------------------------------------------------
# Feet. Each returns (feet, sideways, down) for a moment of the loop.
def planted(width=.10, yaw=16):
    return lambda u, A: (both(lambda s, k: Foot(out=width, yaw=yaw)), 0, 0)


def tapping(rate=2, height=.12, width=.08, yaw=16, side=.05, fwd=0.0):
    """Lift one foot after the other."""
    def f(u, A):
        w = wave(u * rate)
        up = lambda k: max(0, w * k) ** 1.2
        return both(lambda s, k: Foot(out=width, fwd=fwd * A * up(k), up=height * A * up(k), yaw=yaw, pitch=20 * up(k))), -side * A * w, .02
    return f


def touching(rate=1, out=.0, fwd=.24, heel=True, width=.05):
    """Reach out with one foot after the other and touch the floor."""
    def f(u, A):
        w = wave(u * rate)
        go = lambda k: ease(max(0, w * k) * 1.5)
        hop = lambda k: .05 * sin(pi * min(go(k) * 1.0, 1)) if 0 < go(k) < 1 else 0
        return both(lambda s, k: Foot(out=width + out * A * go(k), fwd=fwd * A * go(k), up=hop(k), yaw=10,
                                      pitch=(-24 if heel else 26) * go(k))), -.06 * A * w, .03
    return f


def kicking(rate=1, high=.26, fwd=.34, width=.04):
    def f(u, A):
        w = wave(u * rate)
        go = lambda k: max(0, w * k) ** 1.4
        return both(lambda s, k: Foot(out=width, fwd=fwd * A * go(k), up=high * A * go(k), yaw=8, pitch=-14 * go(k))), -.05 * A * w, .03
    return f


def stepping(rate=1, wide=.26, close=.03, yaw=12):
    """Side, together, side, together."""
    def f(u, A):
        v = (u * rate) % 1
        x = keyed(v, (0, -1), (.25, 0), (.5, 1), (.75, 0), (1, -1)) * wide * A / 2
        left = keyed(v, (0, -.1), (.04, -.1), (.24, .5), (.76, .5), (.96, -.1), (1, -.1)) * wide * A
        right = keyed(v, (0, -.5), (.26, -.5), (.46, .1), (.54, .1), (.74, -.5), (1, -.5)) * wide * A
        up = lambda a, b: .06 * sin(pi * min(max((v - a) / (b - a), 0), 1))
        return {'L': Foot(out=left + close, up=up(.04, .24) + up(.76, .96), yaw=yaw),
                'R': Foot(out=-right + close, up=up(.26, .46) + up(.54, .74), yaw=yaw)}, x, .03
    return f


def rocking(rate=1, length=.20):
    """One foot in front: weight forward and back."""
    def f(u, A):
        w = wave(u * rate)
        return {'L': Foot(out=.05, fwd=length, yaw=10, pitch=-16 * max(0, -w)), 'R': Foot(out=.05, fwd=-length * .7, yaw=20, pitch=22 * max(0, w))}, 0, .05
    return f


def swivel(rate=1, width=.06, turn=22):
    def f(u, A):
        w = wave(u * rate)
        return both(lambda s, k: Foot(out=width, yaw=10 + turn * A * w * k, pitch=14)), .03 * A * w, .06
    return f


def pivot(rate=1):
    """One foot turns on its toes while the other holds."""
    def f(u, A):
        w = wave(u * rate)
        return {'L': Foot(out=.07, yaw=12), 'R': Foot(out=.12, fwd=.05, yaw=14 + 30 * A * w, pitch=26)}, .05, .06
    return f


# Arms. Each returns both arms.
def loose(flex=30, out=26, elbow=78, swing=18, rate=2):
    return lambda u, b, A: both(lambda s, k: Arm(flex=flex + swing * A * wave(u * rate) * k, out=out, turn=16, elbow=elbow + 8 * b))


def rolling(rate=2, x=.05, y=.50, z=-.32, size=.10):
    """Hands circling round each other."""
    return lambda u, b, A: both(lambda s, k: reach(x + .02, y + size * wave(u * rate, .25 * k), z + size * wave(u * rate, .25 * k + .25)))


def clapping(rate=2, z=-.20):
    def f(u, b, A):
        gap = 1 - pulse(u * rate + .5, 3)
        return both(lambda s, k: reach(.115 + .26 * A * gap, .50, z - .06 * gap, wrist=-42 * (1 - gap)))
    return f


def raised(out=142, elbow=24, sway=18, rate=1):
    return lambda u, b, A: both(lambda s, k: Arm(flex=12, out=out - sway * A * wave(u * rate) * k, elbow=elbow + 14 * b))


def pumping(rate=2, out=138):
    """Fists up and down, one after the other."""
    def f(u, b, A):
        w = wave(u * rate)
        return both(lambda s, k: Arm(flex=24, out=out - 26 * max(0, -w * k), elbow=26 + 56 * A * max(0, -w * k)))
    return f


def pointing(rate=1):
    def f(u, b, A):
        w = ease(.5 + .8 * wave(u * rate))
        far = Arm(flex=74, out=24, turn=0, elbow=8)
        near = Arm(flex=34, out=22, turn=22, elbow=108)
        return {'L': (near, far, w), 'R': (far, near, w)}
    return f


def flying(low=62, high=106, elbow=18, rate=1):
    return lambda u, b, A: both(lambda s, k: Arm(flex=8, out=low + (high - low) * (.5 + .5 * A * wave(u * rate)), elbow=elbow - 12 * wave(u * rate, .2), wrist=-22 * wave(u * rate, -.12)))


def waving_line(rate=1):
    """A wave running from one hand to the other."""
    return lambda u, b, A: both(lambda s, k: Arm(flex=8, out=84 + 18 * A * wave(u * rate, -.18 * k), elbow=16 + 18 * wave(u * rate, -.30 * k), wrist=26 * wave(u * rate, -.42 * k)))


def pushing(rate=2, z=-.10):
    def f(u, b, A):
        w = .5 - .5 * cos(2 * pi * u * rate)
        return both(lambda s, k: reach(.20, .36 + .40 * A * w, z, wrist=-50 * w))
    return f


def swimming(rate=1):
    def f(u, b, A):
        def one(s, k):
            a = u * rate + (.5 if k < 0 else 0)
            return Arm(flex=78 + 58 * A * wave(a), out=14 + 14 * wave(a, .25), elbow=30 + 24 * wave(a, -.2))
        return both(one)
    return f


def hips_hands():
    return lambda u, b, A: arms(Arm(**HIP))


def lasso(rate=2):
    return lambda u, b, A: {'R': Arm(flex=16 + 16 * wave(u * rate), out=146 + 16 * wave(u * rate, .25), elbow=40), 'L': Arm(**HIP)}


def crossing(rate=1, z=-.36):
    """Wrists crossing in front, then apart."""
    def f(u, b, A):
        w = .5 + .5 * wave(u * rate)
        return both(lambda s, k: reach(.26 * A * w - .06, .48 + .03 * k, z + .06 * w))
    return f


def elbows(rate=2, out=70):
    """Upper arms level, forearms swinging."""
    return lambda u, b, A: both(lambda s, k: Arm(flex=20, out=out, turn=-40 + 46 * A * wave(u * rate) * k, elbow=90))


def snapping(rate=1):
    def f(u, b, A):
        w = wave(u * rate)
        return both(lambda s, k: Arm(flex=34 + 22 * A * max(0, w * k), out=30 + 14 * max(0, w * k), turn=2, elbow=88 - 14 * b, palm=-20))
    return f


def one_up(rate=1, side='R'):
    other = 'L' if side == 'R' else 'R'
    return lambda u, b, A: {side: Arm(flex=14, out=148 + 12 * A * wave(u * rate), elbow=18 + 12 * b), other: Arm(flex=22, out=24, turn=14, elbow=74)}


def dance(label, info, feet, arm, category='DANCE', beats=4, pulse_rate=None, depth=.035, low=.03, sway=.05, hip=(4, 6, 6), chest=(4, 8, 8),
          head=(5, 4, 5), lean=(3, 3, -4), rate=1, shoulder=0, curl=26, circle=0.0):
    """hip, chest, head: how much they nod, tilt and turn. circle: hips drawing a circle."""
    def func(u, A):
        p = Pose()
        b = bounce(p, u, pulse_rate or beats, depth, A)
        p.foot, side, down = feet(u, A)
        w, q = wave(u * rate), wave(u * rate, .25)
        p.shift = (side + sway * A * w + circle * A * q, circle * A * w, p.shift[2] - low - down)
        p.hips = (lean[0] + hip[0] * b + 90 * circle * q, -hip[1] * A * w, hip[2] * A * q)
        p.chest = (lean[1] + chest[0] * b, chest[1] * A * w, -chest[2] * A * q)
        p.head = (lean[2] + head[0] * A * b, -head[1] * A * w, head[2] * A * q)
        p.arm = arm(u, b, A)
        if shoulder:
            p.shrug = both(lambda s, k: shoulder * A * wave(u * beats / 2) * k)
        p.curl = {'L': curl, 'R': curl}
        return p
    add(label, category, func, beats=beats, info=info)


dance('Bachata', 'Side steps with a hip lift', stepping(1, .30), loose(34, 22, 88, 8), hip=(2, 11, 8), chest=(1, 6, 6), depth=.015)
dance('Cha Cha', 'Rock step and quick hips', rocking(1), loose(40, 24, 86, 16), hip=(2, 9, 12), beats=4, pulse_rate=8, depth=.015)
dance('Mambo', 'Forward and back with swinging hips', rocking(2, .16), loose(30, 34, 80, 24), hip=(3, 12, 10), beats=8, rate=2, depth=.02)
dance('Waltz Sway', 'Slow rise and fall', stepping(1, .36), lambda u, b, A: {'L': Arm(flex=30, out=74, elbow=34, palm=10), 'R': reach(.16, .44, -.24)}, beats=6, pulse_rate=2, depth=.05,
      hip=(0, 3, 3), chest=(0, 8, 5), lean=(0, -5, -3), head=(0, 6, 6))
dance('Tango Pose', 'Low, proud and sharp', rocking(1, .28), lambda u, b, A: {'L': Arm(flex=22, out=84, elbow=40), 'R': reach(.10, .46, -.22)}, beats=4, depth=.01, low=.10, hip=(0, 2, 10),
      chest=(0, 3, 14), lean=(0, -6, -4), head=(0, 2, 20))
dance('Charleston', 'Kicks and swinging arms', kicking(1, .16, .36), loose(20, 24, 40, 44, 1), hip=(3, 3, 8), chest=(3, 3, 14), depth=.04, beats=4)
dance('Swing Kicks', 'Happy kicks to the front', kicking(2, .22, .30), clapping(2), beats=4, depth=.045)
dance('Can Can', 'High kicks, hands on the hips', kicking(1, .62, .40), hips_hands(), beats=4, depth=.03, chest=(2, 3, 5), lean=(-3, -4, 0))
dance('Line Dance', 'Heel, toe and thumbs at the belt', touching(1, 0, .28), lambda u, b, A: arms(reach(.20, .22, -.74, pole=(1, -.6, 0))), beats=4, depth=.02, curl=40)
dance('Cowboy Lasso', 'Swinging a lasso', stepping(1), lasso(), beats=4, depth=.03)
dance('Square Clap', 'Tap a heel, clap your hands', touching(2, .06, .20), clapping(4), beats=8, depth=.03)
dance('Belly Dance', 'Hips drawing circles', planted(.03, 10), waving_line(1), beats=4, depth=.008, low=.07, sway=.02, hip=(2, 12, 10), chest=(1, 4, 5), circle=.05)
dance('Hula', 'Soft hips and flowing hands', tapping(1, .03, .04, 8, .02), lambda u, b, A: both(lambda s, k: Arm(flex=30, out=58 + 16 * wave(u), turn=0, elbow=30 + 20 * wave(u, .2 * k), wrist=20 * wave(u, .1))),
      beats=4, depth=.01, low=.08, sway=.07, hip=(1, 13, 5), chest=(0, 3, 3))
dance('Arm Wave', 'A wave from hand to hand', planted(.08), waving_line(1), beats=4, depth=.012, sway=.02, shoulder=5, chest=(1, 5, 3), curl=6)
dance('Ballet Arms', 'Gentle, open arms', planted(-.02, 42), flying(44, 128, 26, 1), beats=8, pulse_rate=2, depth=.05, low=.0, sway=.02, hip=(0, 2, 0), chest=(0, 4, 3), lean=(0, -4, -3), curl=8)
dance('Techno', 'Pounding beat, pumping fists', tapping(2, .12), pumping(2, 122), beats=4, depth=.05, curl=66)
dance('House Step', 'Loose jacking and quick feet', touching(2, .14, -.10, False), loose(26, 34, 70, 26, 2), beats=8, pulse_rate=8, depth=.045, chest=(12, 5, 8), rate=2)
dance('Rave', 'Both hands high', tapping(2, .10), raised(148, 16, 22, 2), beats=4, depth=.055, head=(12, 4, 3))
dance('Swim Dance', 'Swimming on the dance floor', planted(.12), swimming(1), beats=4, depth=.04, chest=(3, 5, 16))
dance('Rolling Hands', 'Hands rolling round each other', stepping(1, .24), rolling(2), beats=4, depth=.03, curl=60)
dance('Finger Points', 'Pointing left and right', stepping(1, .24), pointing(1), beats=4, depth=.03, chest=(2, 5, 14))
dance('Finger Snaps', 'Cool and easy', tapping(1, .05), snapping(1), beats=4, depth=.025, head=(7, 6, 4))
dance('Chicken Wings', 'Flapping elbows, party style', swivel(1, .08, 14), lambda u, b, A: both(lambda s, k: Arm(flex=6, out=46 + 24 * A * wave(u * 4), turn=36, elbow=132)), beats=4, depth=.05, low=.08)
dance('Reach and Pull', 'Catch the sky, pull it down', stepping(1), pumping(1, 150), beats=4, depth=.04, curl=60)
dance('Slow Dance', 'Close and quiet', tapping(1, .02, .02, 6, .05), lambda u, b, A: both(lambda s, k: reach(.17, .50, -.10, pole=(1, 0, -.6))), beats=8, pulse_rate=2, depth=.012, sway=.04, chest=(1, 4, 3), head=(2, 8, 2))
dance('Air Drums', 'Drumming along in the air', planted(.12), lambda u, b, A: both(lambda s, k: reach(.20, .50, -.46 + .16 * A * max(0, wave(u * 4, .25 * k)), palm=70)), beats=4, depth=.03, head=(16, 3, 3), curl=66)
dance('Moonwalk', 'Gliding back on the spot', lambda u, A: (both(lambda s, k: Foot(out=-.02, fwd=.20 * A * cos(2 * pi * u) * k, yaw=4, pitch=30 * ease(max(0, wave(u) * k) * 1.4))), 0, .03),
      loose(8, 10, 24, 16, 1), beats=2, depth=.012, sway=.01, hip=(2, 2, 4), chest=(2, 2, 6), lean=(4, 2, -4))
dance('Knee Pops', 'Knees in and out', swivel(2, .10, 30), elbows(1, 40), beats=4, depth=.05, low=.10, hip=(4, 3, 8))
dance('Shoulder Shake', 'Fast shoulders', planted(.10), lambda u, b, A: both(lambda s, k: Arm(flex=14, out=30, turn=10, elbow=40)), beats=4, shoulder=15, chest=(5, 4, 11), depth=.03)
dance('Bhangra', 'Bouncing with hands up', kicking(2, .24, .16), raised(132, 52, 14, 2), beats=4, depth=.06, shoulder=8, head=(4, 8, 4))
dance('Bollywood', 'Screwing in the light bulb', stepping(1, .24), lambda u, b, A: {'R': Arm(flex=14, out=140, elbow=34, palm=60 * wave(u * 4)), 'L': Arm(flex=30, out=50, elbow=60, palm=60 * wave(u * 4, .5))}, beats=4, depth=.035, hip=(3, 9, 7))

AF = 'AFRICAN'
dance('Azonto', 'Turning on one foot, busy hands', pivot(2), lambda u, b, A: {'R': reach(.16 + .10 * wave(u * 2), .50, -.24 + .12 * A * wave(u * 2, .25)), 'L': Arm(flex=22, out=22, turn=20, elbow=92)}, AF, 8, 8, .03, .08, hip=(4, 8, 14), rate=2)
dance('Shaku Shaku', 'Crossed hands and loose legs', stepping(2, .20, .06), crossing(2), AF, 8, 8, .04, .10, hip=(6, 5, 8), chest=(8, 6, 8), rate=2)
dance('Zanku Legwork', 'Stamping and kicking legs', kicking(2, .30, .26, .08), loose(34, 34, 84, 22, 2), AF, 8, 8, .05, .10, hip=(8, 5, 8), chest=(9, 6, 8), rate=2)
dance('Gwara Gwara', 'One knee and one arm draw circles', lambda u, A: ({'L': Foot(out=.08, yaw=12), 'R': Foot(out=.10 + .10 * A * wave(u * 2), fwd=.08 * A * wave(u * 2, .25), up=.04 + .04 * wave(u * 2, .25), yaw=16, pitch=20)}, .06, .08),
      lambda u, b, A: {'R': Arm(flex=34 + 22 * A * wave(u * 2), out=44 + 22 * A * wave(u * 2, .25), elbow=56), 'L': Arm(flex=16, out=24, turn=16, elbow=60)}, AF, 8, 8, .03, .06, sway=.02, hip=(5, 6, 10), rate=2)
dance('Singeli', 'Very quick feet and waist', tapping(4, .10, .08, 18, .03), loose(30, 30, 84, 22, 4), AF, 8, 8, .03, .12, sway=.03, hip=(10, 10, 14), chest=(8, 5, 7), rate=4)
dance('Bongo Flava', 'Easy rocking groove', stepping(1, .24), loose(28, 28, 70, 20, 1), AF, 4, 4, .04, .06, hip=(6, 9, 8), chest=(6, 9, 8))
dance('Ndombolo', 'Rolling waist, low knees', planted(.12, 22), loose(34, 36, 84, 10, 2), AF, 4, 4, .02, .16, sway=.04, hip=(6, 13, 16), chest=(3, 4, 4), circle=.05, rate=2)
dance('Pantsula', 'Low, sharp footwork', touching(4, .10, .18, True, .06), elbows(4, 34), AF, 8, 8, .03, .16, hip=(8, 3, 7), chest=(12, 3, 9), lean=(8, 8, -14), rate=4)
dance('Coupe Decale', 'Side cuts with swinging arms', stepping(2, .26), flying(28, 66, 40, 2), AF, 8, 8, .04, .08, hip=(5, 9, 9), rate=2)
dance('Ngoma Shoulders', 'Shoulders answer the drum', tapping(2, .08, .09, 20), lambda u, b, A: both(lambda s, k: Arm(flex=12, out=40, turn=20, elbow=86)), AF, 4, 8, .035, .12, shoulder=16, hip=(10, 4, 5), chest=(12, 4, 8), lean=(10, 10, -16))
dance('Harvest Dance', 'Bending down and lifting up', tapping(2, .10, .10), lambda u, b, A: both(lambda s, k: Arm(flex=70 + 50 * A * wave(u, .25), out=18, elbow=30)), AF, 4, 4, .04, .10, hip=(6, 4, 5), chest=(6, 3, 3), lean=(18, 12, -18))
dance('Kizomba', 'Slow, smooth and close', rocking(1, .12), lambda u, b, A: {'L': Arm(flex=34, out=56, elbow=60), 'R': reach(.14, .46, -.28)}, AF, 4, 2, .02, .08, sway=.05, hip=(2, 9, 10), chest=(1, 4, 4))
dance('Wedding Line', 'Celebration step, waving a cloth', stepping(1, .22), one_up(4), AF, 4, 4, .04, .05, hip=(6, 9, 8), chest=(4, 7, 6))
dance('Gumboot', 'Slap the boots, stamp the feet', kicking(2, .34, .10, .06), lambda u, b, A: both(lambda s, k: reach(.10, .34, -.80 + .30 * max(0, -wave(u * 2) * k), pole=(1, -.6, 0))), AF, 4, 4, .04, .12, lean=(16, 14, -22), hip=(4, 3, 3), chest=(3, 4, 4))

HH = 'HIPHOP'
dance('Bounce Step', 'Deep bounce from the knees', planted(.13, 20), loose(26, 26, 70, 12, 2), HH, 4, 4, .10, .05, head=(12, 3, 3))
dance('Shoulder Lean', 'Leaning from side to side', planted(.12, 18), loose(22, 24, 60, 10, 1), HH, 4, 4, .04, .05, sway=.03, chest=(2, 18, 3), shoulder=6)
dance('Harlem Step', 'Shaking shoulders, quick feet', touching(2, .10, .12), elbows(2, 52), HH, 8, 8, .04, .07, shoulder=10, rate=2)
dance('Arms Swing', 'Big loose arms across the body', stepping(1, .26), lambda u, b, A: both(lambda s, k: Arm(flex=46 + 34 * A * wave(u) * k, out=10 + 16 * wave(u) * k, elbow=36)), HH, 4, 4, .05, .06, chest=(5, 6, 20))
dance('Hype', 'Get the crowd going', tapping(2, .14), pumping(2, 146), HH, 4, 4, .06, .04, head=(8, 3, 3), curl=10)
dance('Drill Hands', 'Sharp hands in front of the chest', planted(.12, 18), lambda u, b, A: both(lambda s, k: reach(.10 + .16 * max(0, wave(u * 2, .1) * k), .50 + .08 * wave(u * 4) * k, -.24 + .14 * A * wave(u * 2, .25 * k))), HH, 8, 8, .035, .05, rate=2, curl=(10, 60))
dance('Toprock', 'Breaking entry steps', touching(1, .10, .30, True), crossing(1, -.24), HH, 4, 4, .04, .07, chest=(3, 5, 16))
dance('Lean Back', 'Leaning back on the beat', planted(.12, 18), loose(16, 30, 50, 8, 1), HH, 4, 2, .03, .05, lean=(-4, -16, 8), chest=(9, 5, 4), shoulder=5)
dance('Pop and Lock', 'Hits on every beat', planted(.10, 16), lambda u, b, A: both(lambda s, k: Arm(flex=30, out=50 + 10 * b, turn=(0 if wave(u) * k > 0 else 40), elbow=90 - 14 * b)), HH, 8, 8, .03, .05, chest=(10, 3, 8), curl=40)
dance('Money Spread', 'Flicking notes from the palm', planted(.11, 18), lambda u, b, A: {'L': reach(.06, .48, -.28, palm=-70), 'R': reach(.10 + .10 * ease(b), .50 + .16 * b, -.22 + .02 * b, palm=40)}, HH, 4, 4, .03, .04, head=(8, 4, 3))


# -- One-off gestures. They start and end standing, so they can follow each other --------------------------
def once(label, category, seconds, info, act, start=.26, end=.72, fade=.2, base=.6):
    """act(p, w, u, A): change the standing pose; w is 0 at rest and 1 while it happens."""
    def func(u, A):
        p = standing(u, base)
        act(p, hold(u, start, end, fade), u, A)
        return p
    add(label, category, func, seconds, info=info)


def to(p, side, target, w):
    p.arm[side] = (Arm(flex=4, out=9, elbow=15), target, w)


def tilt(p, w, chest=(0, 0, 0), head=(0, 0, 0), hips=(0, 0, 0), shift=(0, 0, 0)):
    for name, change in (('chest', chest), ('head', head), ('hips', hips), ('shift', shift)):
        setattr(p, name, tuple(a + b * w for a, b in zip(getattr(p, name), change)))


G = 'GESTURE'


def act(p, w, u, A):
    to(p, 'R', Arm(flex=62, out=10, turn=-20, elbow=52 + 34 * A * (.5 + .5 * wave(u * 4)), palm=-70, wrist=20), w)
    tilt(p, w, head=(3, 0, 0))
once('Come Here', G, 2.6, 'Beckoning with one hand', act)


def act(p, w, u, A):
    to(p, 'R', reach(.16, .66, -.02, wrist=-62, palm=70), w)
    tilt(p, w, (-2, 0, 6), (0, 0, -4))
    p.curl['R'] = 14 - 12 * w
once('Stop', G, 2.4, 'Palm out: stop there', act)


def act(p, w, u, A):
    to(p, 'R', reach(.18, .56, -.20, palm=20), w)
    tilt(p, w, head=(5 * wave(u * 3), 3, 0))
    p.curl['R'] = 14 + 58 * w
once('Thumbs Up', G, 2.4, 'Well done', act)


def act(p, w, u, A):
    to(p, 'R', reach(.18, .54, -.26, palm=150), w)
    tilt(p, w, (2, 0, 0), (2, 0, 10 * wave(u * 3)))
    p.curl['R'] = 14 + 58 * w
once('Thumbs Down', G, 2.4, 'Not good', act)


def act(p, w, u, A):
    for s in 'LR':
        to(p, s, reach(.045, .40, -.26, pole=(1, -.2, -.5), wrist=-30), w)
    tilt(p, w, (8, 0, 0), (12, 0, 0))
    p.curl = {s: 14 - 11 * w for s in 'LR'}
once('Pray', G, 4.0, 'Hands together, head bowed', act)


def act(p, w, u, A):
    for s in 'LR':
        to(p, s, reach(.045, .40, -.24, pole=(1, -.2, -.5), wrist=-30), w)
    tilt(p, w, (12, 0, 0), (10, 0, 0), (8, 0, 0), (0, -.03, 0))
once('Namaste', G, 2.8, 'Greeting with a small bow', act)


def act(p, w, u, A):
    to(p, 'R', reach(-.02, .30, -.30, pole=(1, -.1, -.7)), w)
    tilt(p, w, (10, 0, 0), (12, 0, 0), (6, 0, 0))
once('Hand on Heart', G, 3.0, 'Thank you, with respect', act)


def act(p, w, u, A):
    for s, k in (('L', 1), ('R', -1)):
        to(p, s, Arm(flex=40, out=48, turn=-10, elbow=30, palm=-70), w)
    tilt(p, w, (-5, 0, 0), (-4, 0, 0))
once('Welcome', G, 3.0, 'Open arms', act)


def act(p, w, u, A):
    for s, k in (('L', 1), ('R', -1)):
        to(p, s, reach(.12, .60, -.12, pole=(1, 0, -.4)), w)
    tilt(p, w, (9, 3, 0), (4, 12, 6), (4, 0, 0), (0, .03, 0))
once('Hug', G, 3.4, 'Arms around a friend', act)


def act(p, w, u, A):
    to(p, 'R', Arm(flex=30, out=122, elbow=20 + 40 * (1 - pulse((u - .45) * 3, 3)), wrist=-40), w)
    tilt(p, w, (-2, 0, 8), (-8, 0, 0))
    p.curl['R'] = 14 - 11 * w
once('High Five', G, 1.8, 'Up high', act, .34, .60)


def act(p, w, u, A):
    to(p, 'R', reach(.10, .72 * min(A, 1.1), -.22), w)
    tilt(p, w, (3, 0, 14), (0, 0, -12))
    p.curl['R'] = 14 + 62 * w
once('Fist Bump', G, 1.8, 'Knuckles forward', act, .36, .58)


def act(p, w, u, A):
    to(p, 'R', reach(.07, .30, -.10, 'head', (.8, .1, -1)), w)
    tilt(p, w, (5, 0, 0), (6, 0, 14 * A * wave(u)))
    p.curl['R'] = (14 - 12 * w, 14 + 56 * w)
once('Be Quiet', G, 2.6, 'Finger to the lips', act)


def act(p, w, u, A):
    to(p, 'R', reach(.22, .08, -.06, 'head', (1, 0, -.6), palm=20), w)
    tilt(p, w, (6, -4, 8), (2, -10, -16))
    p.curl['R'] = 14 - 8 * w
once('Listen', G, 3.0, 'Hand behind the ear', act)


once('Facepalm', G, 3.0, 'Oh no', lambda p, w, u, A: (to(p, 'R', reach(.03, .24, .02, 'head', (.8, .1, -1), palm=30), w), tilt(p, w, (9, 0, 0), (20, 3, 5 * A * wave(u * 2)))))


def act(p, w, u, A):
    to(p, 'R', reach(.15, .20, .05, 'head', (1, .2, -.5), palm=20), w)
    tilt(p, w, (2, 0, 0), (-4, 6, 26 * A * keyed(u, (.2, 0), (.4, 1), (.6, -1), (.8, 0))))
once('Look Far Away', G, 4.0, 'Shading the eyes', act)


def act(p, w, u, A):
    for s, k in (('L', 1), ('R', -1)):
        to(p, s, reach(.14, .34, -.12, 'head', (1, .1, -.6), wrist=-10), w)
    tilt(p, w, (-7 + 14 * hold(u, .42, .66, .1), 0, 0), (-10, 0, 0))
    p.curl = {s: 14 + 10 * w for s in 'LR'}
once('Call Out', G, 2.8, 'Shouting through the hands', act)


def act(p, w, u, A):
    k = int(u * 5) if .2 < u < .8 else 2
    to(p, 'R', Arm(flex=34, out=34, turn=-52, elbow=116 + 6 * wave(u * 5), palm=6), w)
    p.curl['R'] = (4, 70 - 14 * k)
    tilt(p, w, head=(3 * wave(u * 5), 0, 0))
once('Count', G, 3.2, 'Counting on the fingers', act)


def act(p, w, u, A):
    to(p, 'R', Arm(flex=36, out=30, turn=-58, elbow=118 + 13 * A * wave(u * 6), palm=6), w)
    tilt(p, w, (4, 0, 10), (6, 0, -8 + 12 * A * wave(u * 3) * .5))
    p.curl['R'] = (4, 70)
once('Finger Wag', G, 2.6, 'No, no, no', act)


def act(p, w, u, A):
    s1 = keyed(u, (.15, 0), (.35, 1), (.5, 1), (.65, -1), (.8, -1), (.92, 0))
    to(p, 'L', Arm(flex=30, out=70, elbow=16, palm=-60), max(0, s1))
    to(p, 'R', Arm(flex=30, out=70, elbow=16, palm=-60), max(0, -s1))
    tilt(p, 1, (0, 0, 10 * s1), (0, 0, 22 * s1))
once('This or That', G, 4.2, 'Showing one side, then the other', act)


def act(p, w, u, A):
    to(p, 'R', Arm(flex=26, out=62, turn=-10, elbow=20 + 10 * wave(u * 2), palm=-80), w)
    tilt(p, w, (0, -3, -14), (0, 0, -20))
once('Present', G, 3.6, 'Showing something at the side', act)


def act(p, w, u, A):
    for s, k in (('L', 1), ('R', -1)):
        to(p, s, reach(.12 + .20 * hold(u, .42, .70, .16), .58, -.24, palm=-10), w)
    tilt(p, w, (3, 0, 0), (2, 0, 0))
once('This Big', G, 3.0, 'Showing the size', act)


def act(p, w, u, A):
    for s, k in (('L', 1), ('R', -1)):
        to(p, s, reach(.22, .56, -.40 + .08 * A * wave(u * 4), palm=70), w)
    tilt(p, w, (5, 0, 0), (3, 0, 0))
once('Calm Down', G, 3.4, 'Both palms down, slowly', act)


def act(p, w, u, A):
    to(p, 'R', reach(.20, .10, .06 + .02 * wave(u * 5), 'head', (1, .1, -.4)), w)
    tilt(p, w, (2, 0, 0), (5, 9, 8))
    p.curl['R'] = 14 + 26 * w
once('Scratch Head', G, 3.0, 'Confused', act)


def act(p, w, u, A):
    to(p, 'L', reach(-.02, .46, -.32, pole=(1, -.3, -.6), palm=-10), w)
    tilt(p, w, (4, 0, 0), (20, 4, 10))
once('Check the Time', G, 2.8, 'Looking at a watch', act)


def act(p, w, u, A):
    for s in 'LR':
        to(p, s, reach(.02, .42, -.36 + .02 * wave(u * 7) * (1 if s == 'L' else -1), pole=(1, -.4, -.7)), w)
    tilt(p, w, (6, 0, 0), (5, 3, 4 * wave(u * 2)))
once('Rub Hands', G, 3.0, 'Looking forward to it', act)


def act(p, w, u, A):
    to(p, 'R', Arm(flex=14, out=146, turn=-86, elbow=16 + 7 * wave(u * 4)), w)
    tilt(p, w, (-2, -4, 0), (-6, 0, 0))
    p.shrug['R'] = 10 * w
once('Raise Hand', G, 3.0, 'I have a question', act)


def act(p, w, u, A):
    to(p, 'R', Arm(flex=70, out=-4, turn=10, elbow=86, palm=-20), w)
    to(p, 'L', Arm(flex=-10, out=24, elbow=60, palm=20), w)
    tilt(p, w, (24, 0, 0), (6, 0, 0), (22, 0, 0), (0, -.10, -.03))
    p.foot['R'] = Foot(fwd=-.18 * w, out=.02, yaw=16, pitch=24 * w)
once('Grand Bow', G, 3.6, 'Theatre bow with a sweeping arm', act, .36, .60, .28)


def act(p, w, u, A):
    for s, k in (('L', 1), ('R', -1)):
        to(p, s, Arm(flex=2, out=36, turn=0, elbow=20, palm=60, wrist=-20), w)
        p.foot[s] = Foot(out=-.03, fwd=-.16 * w if s == 'R' else 0, yaw=20, pitch=26 * w if s == 'R' else 0)
    tilt(p, w, (6, 0, 0), (12, 0, 0), (3, 0, 0), (0, 0, -.13))
once('Curtsy', G, 3.0, 'Polite knee bend', act, .36, .60, .24)

E_ = 'EMOTION'


def act(p, w, u, A):
    sob = wave(u * 5) * w
    for s in 'LR':
        to(p, s, reach(.07, .25, .0, 'head', (.9, .1, -1), palm=30), w)
        p.shrug[s] = 8 * w + 4 * sob
    tilt(p, w, (18, 0, 0), (22 + 3 * sob, 0, 0), shift=(0, 0, -.03))
once('Cry', E_, 4.5, 'Face in the hands', act, .18, .84, .16)


def act(p, w, u, A):
    snap = keyed(u, (.10, 0), (.20, 1), (.62, .9), (.9, 0))
    for s in 'LR':
        to(p, s, Arm(flex=34, out=44, elbow=62, wrist=-30), snap)
        p.shrug[s] = 12 * snap
    tilt(p, snap, (-10, 0, 0), (-8, 0, 0), shift=(0, -.05, -.02))
    p.curl = {s: 14 - 12 * snap for s in 'LR'}
once('Surprised', E_, 2.4, 'Jumping back', act)


def act(p, w, u, A):
    for s in 'LR':
        to(p, s, reach(.15, .06, .04, 'head', (1, .2, -.5), palm=10), w)
    tilt(p, w, (12, 0, 5 * wave(u * 3)), (12, 6 * wave(u * 3), 0), shift=(0, 0, -.04))
once('Despair', E_, 3.6, 'Holding the head', act)


def act(p, w, u, A):
    yawn = hold(u, .36, .62, .2)
    to(p, 'R', reach(.05, .28, -.12, 'head', (.8, .1, -1), palm=40), w)
    to(p, 'L', Arm(flex=0, out=70, elbow=60), yawn)
    tilt(p, w, (-9 * yawn, 0, 0), (-14 * yawn, 0, 0))
once('Yawn', E_, 3.8, 'Very sleepy', act)


def proud(u, A):
    p = standing(u, 1)
    p.foot = both(lambda s, k: Foot(out=.08, yaw=18))
    p.chest, p.head = (-11 - 2 * wave(u * 2), 0, 3 * wave(u)), (-6, 0, 10 * A * wave(u, .1))
    p.arm = arms(Arm(**HIP))
    p.curl = {'L': 34, 'R': 34}
    return p


add('Proud', E_, proud, 4.0, info='Standing tall like a hero')


def nervous(u, A):
    p = standing(u, .6)
    p.shift = (.03 * wave(u * 2), 0, -.03)
    p.foot['R'] = Foot(out=.03, yaw=10, pitch=18 * max(0, wave(u * 6)))
    p.chest, p.head = (9, 0, 0), (6, 0, 22 * A * keyed(u, (0, 0), (.2, 1), (.45, -1), (.7, .7), (1, 0)))
    p.arm = both(lambda s, k: reach(.03, .36, -.42 + .015 * wave(u * 8) * k, pole=(1, -.4, -.6)))
    p.shrug = {'L': 8, 'R': 8}
    return p


add('Nervous', E_, nervous, 4.0, info='Tapping foot, wringing hands')


def bored(u, A):
    p = standing(u, .8)
    p.shift = (.05, 0, -.03)
    p.hips, p.chest = (0, -5, 0), (12 + 3 * wave(u), 6, 0)
    p.head = (14 + 6 * wave(u, .1), 12, 14 * A * wave(u))
    p.arm = {'L': Arm(flex=8, out=6, elbow=10), 'R': Arm(flex=8, out=6, elbow=10)}
    p.foot['L'] = Foot(out=.08, fwd=.10, yaw=24, pitch=-14 * max(0, wave(u * 4)))
    return p


add('Bored', E_, bored, 5.0, info='Waiting far too long')


def love(u, A):
    p = standing(u, 1)
    p.shift = (.05 * A * wave(u), 0, -.02)
    p.chest, p.head = (2, 6 * A * wave(u), 0), (2, 12 + 3 * wave(u), 0)
    p.arm = both(lambda s, k: reach(-.02, .32 + .02 * k, -.28 + .015 * wave(u * 4), pole=(1, -.1, -.6)))
    return p


add('In Love', E_, love, 3.6, info='Hands on the heart, swaying')


def cold(u, A):
    p = Pose()
    t = wave(u * 10) * A
    p.shift = (.004 * t, -.02, -.06)
    p.foot = both(lambda s, k: Foot(out=-.03, yaw=2))
    p.hips, p.chest, p.head = (6, 0, 0), (18, 1.2 * t, 0), (10, 1.5 * t, 6 * wave(u))
    p.shrug = {'L': 15 + t, 'R': 15 - t}
    p.arm = {'L': reach(-.20, .30, -.30 + .02 * wave(u * 3), pole=(1, .1, -.8)), 'R': reach(-.20, .37, -.34 - .02 * wave(u * 3), pole=(1, .1, -.8))}
    return p


add('Freezing', E_, cold, 2.4, info='Shivering and rubbing the arms')


def hot(u, A):
    p = standing(u, .8)
    p.shift = (.02 * wave(u), 0, -.04)
    p.chest, p.head = (9, 3 * wave(u), 0), (-10, 6 * wave(u, .1), 0)
    p.arm['R'] = reach(.20, .36, -.12 + .05 * A * wave(u * 5), 'head', (.9, .1, -1), wrist=24 * wave(u * 5))
    p.arm['L'] = Arm(flex=6, out=16, elbow=14)
    return p


add('Too Hot', E_, hot, 2.8, info='Fanning the face')


def tantrum(u, A):
    p = Pose()
    w = wave(u * 2)
    p.foot = both(lambda s, k: Foot(out=.04, up=.16 * A * max(0, w * k), yaw=10))
    p.shift = (-.04 * w, 0, -.07)
    p.chest, p.head = (12, 0, 12 * A * w), (8, 0, -16 * A * w)
    p.arm = both(lambda s, k: Arm(flex=14 + 34 * A * max(0, w * k), out=20, elbow=70))
    p.shrug, p.curl = {'L': 10, 'R': 10}, dict(FIST)
    return p


add('Tantrum', E_, tantrum, 1.1, info='Stamping feet, shaking fists')


def dizzy(u, A):
    p = standing(u, 1)
    a, b = wave(u), wave(u, .25)
    p.foot = both(lambda s, k: Foot(out=.08, yaw=14))
    p.shift = (.07 * A * a, .05 * A * b, -.05)
    p.hips, p.chest, p.head = (5 * b, -5 * a, 0), (9 * A * b, 12 * A * a, 0), (12 * b, 14 * a, 0)
    p.arm['R'] = reach(.14, .16, .02, 'head', (1, .1, -.6))
    p.arm['L'] = Arm(flex=12, out=52 + 10 * a, elbow=20)
    return p


add('Dizzy', E_, dizzy, 2.6, info='The room is turning')


def victory(u, A):
    p = Pose()
    b = pulse(u * 2)
    p.foot = both(lambda s, k: Foot(out=.12, yaw=18))
    p.shift = (0, 0, -.04 - .03 * A * b)
    p.chest, p.head = (-10, 0, 5 * wave(u)), (-10, 0, 0)
    p.arm = both(lambda s, k: Arm(flex=10, out=138, elbow=8 + 12 * b))
    p.shrug, p.curl = {'L': 14, 'R': 14}, {'L': (4, 60), 'R': (4, 60)}
    return p


add('Victory Pose', E_, victory, 1.6, info='Both arms high, V for victory')


# -- Performance --------------------------------------------------------------------------------------------
P_ = 'PERFORMANCE'


def playing(label, info, arm, beats=4, lean=(0, 3, 4), curl=30, bob=.02, turn=0, feet=None, legs=0, nod=7, tilt_=0, category=P_, seconds=2.0, sway=.02):
    """Standing with both hands busy: instruments, tools and everyday work."""
    def func(u, A):
        p = Pose()
        n = max(1, round(beats or 1))
        b = bounce(p, u, n, bob, A)
        p.foot = feet(u) if feet else both(lambda s, k: Foot(out=.07, yaw=14))
        p.shift = (sway * wave(u), 0, p.shift[2] - .025 - legs)
        p.hips, p.chest = (lean[0], 0, turn * .4), (lean[1] + 2 * b, tilt_, turn + 2 * wave(u))
        p.head = (lean[2] + nod * A * b - nod / 2, 0, -turn * .5)
        p.arm = arm(u, A)
        p.curl = dict(curl) if isinstance(curl, dict) else {'L': curl, 'R': curl}
        return p
    add(label, category, func, seconds, beats if category == P_ else 0, info=info)


hit = lambda u, rate, phase=0.0: pulse(u * rate + phase, 2)
playing('Drum Kit', 'Sticks on the drums', lambda u, A: both(lambda s, k: reach(.18, .54, -.60 + .20 * A * (1 - hit(u, 2, .25 * k)), palm=70)), curl=66, nod=12, legs=.06)
playing('Hand Drum', 'Playing a ngoma with flat hands', lambda u, A: both(lambda s, k: reach(.10, .42, -.62 + .17 * A * (1 - hit(u, 4, .25 * k)), palm=80)), lean=(6, 12, 2), curl=6, nod=9, legs=.05)
playing('Keyboard', 'Playing the piano standing', lambda u, A: both(lambda s, k: reach(.18 + .08 * A * wave(u, .1 * k), .56, -.46 + .02 * wave(u * 4, .25 * k), palm=80)), lean=(3, 10, 14), curl=22)
playing('Violin', 'Bow across the strings', lambda u, A: {'L': reach(.26, .56, -.10, pole=(.5, -.3, -1), palm=-60), 'R': reach(.12 + .14 * A * wave(u), .46 + .06 * wave(u), -.12 - .05 * wave(u), pole=(1, -.2, -.2))}, lean=(0, 2, 6), curl={'L': 40, 'R': 46}, turn=-8, tilt_=4)
playing('Trumpet', 'Blowing a trumpet', lambda u, A: both(lambda s, k: reach(.05, .44 + (.06 if k < 0 else 0), -.10, 'head', (1, 0, -.7))), lean=(-2, -5, -6), curl=46, nod=4)
playing('Flute', 'Flute held to the side', lambda u, A: {'R': reach(.34, .30, -.14, 'head', (1, 0, -.8), palm=10), 'L': reach(-.10, .38, -.14, 'head', (.8, 0, -1))}, lean=(0, 0, 4), curl=26, turn=10, nod=3)
playing('Saxophone', 'Swinging with a saxophone', lambda u, A: {'L': reach(.04, .42, -.34, pole=(1, -.2, -.9)), 'R': reach(.10, .36, -.62, pole=(1, -.5, -.3))}, lean=(2, 4, 8), curl=40, sway=.05, turn=6)
playing('Shakers', 'Shaking rattles', lambda u, A: both(lambda s, k: Arm(flex=46 + 16 * A * wave(u * 4, .25 * k), out=22, elbow=84, wrist=20 * wave(u * 4, .2 * k))), curl=66, sway=.05)
playing('Tambourine', 'Hitting a tambourine', lambda u, A: {'L': reach(.10, .46, -.06), 'R': reach(.06 + .22 * A * (1 - hit(u, 4)), .50, -.10 - .10 * (1 - hit(u, 4)))}, curl={'L': 60, 'R': 6}, sway=.05)
playing('Conductor', 'Leading an orchestra', lambda u, A: both(lambda s, k: reach(.24 + .16 * A * wave(u * 2), .52, -.12 + .16 * A * wave(u * 4, .25))), lean=(0, 0, 0), curl={'L': 10, 'R': (4, 60)}, bob=.01)
playing('Bass Guitar', 'Deep groove on the bass', lambda u, A: {'L': reach(.52, .48, -.28 + .02 * wave(u), pole=(.6, -.2, -1), palm=-70), 'R': reach(.04, .36, -.58 + .02 * wave(u * 8), pole=(1, -.4, .2))}, lean=(-2, -2, 6), curl=44, sway=.05, nod=12)
playing('Rock Guitar', 'Windmill strum', lambda u, A: {'L': reach(.50, .50, -.34, pole=(.6, -.2, -1), palm=-70), 'R': Arm(flex=60 + 84 * A * cos(2 * pi * u), out=20 + 20 * max(0, cos(2 * pi * u)), elbow=16)}, lean=(-4, -4, 6), curl=44, feet=lambda u: both(lambda s, k: Foot(out=.18, yaw=20)), legs=.05)
playing('Host', 'Presenter with a microphone and cards', lambda u, A: {'R': reach(.10, .40, -.23, 'head', (.7, .1, -1), palm=30), 'L': Arm(flex=30 + 14 * A * wave(u * 2), out=20 + 10 * wave(u), turn=0, elbow=74, palm=-50)}, beats=8, curl={'L': 36, 'R': 62}, nod=4, bob=.008)
playing('Magician', 'Waving over a hat', lambda u, A: {'L': reach(.06, .46, -.44, palm=-60), 'R': reach(.06 + .10 * A * wave(u * 2), .50, -.18 + .05 * wave(u * 2, .25), palm=70, wrist=14 * wave(u * 4))}, beats=8, curl=12, nod=2)
playing('Marching Drum', 'Snare drum on parade', lambda u, A: both(lambda s, k: reach(.10, .44, -.56 + .12 * A * (1 - hit(u, 4, .25 * k)), palm=70)), beats=2, curl=66,
        feet=lambda u: both(lambda s, k: Foot(up=.20 * max(0, wave(u) * k) ** 1.3, yaw=6)), nod=2, bob=.0)
playing('Beatbox', 'Hand and microphone at the mouth', lambda u, A: {'R': reach(.05, .28, -.12, 'head', (.9, .1, -1), palm=30), 'L': reach(.18, .52, -.26 + .06 * wave(u * 4))}, curl={'L': 20, 'R': 60}, nod=14)

# -- Everyday work ---------------------------------------------------------------------------------------------------
W_ = 'WORK'
job = lambda label, info, arm, seconds=2.0, **kw: playing(label, info, arm, kw.pop('beats', 1), category=W_, seconds=seconds, bob=kw.pop('bob', .008), nod=kw.pop('nod', 2), **kw)
step = lambda f=.14: lambda u: {'L': Foot(out=.05, fwd=f, yaw=10), 'R': Foot(out=.07, fwd=-f, yaw=24)}
job('Type on a Keyboard', 'Working at a computer', lambda u, A: both(lambda s, k: reach(.12, .52, -.44 + .012 * wave(u * 6, .25 * k), palm=80)), 2.0, lean=(2, 6, 10), curl=24)
job('Use a Tablet', 'Swiping on a screen', lambda u, A: {'L': reach(.04, .44, -.36, palm=-60), 'R': reach(.04 + .09 * A * wave(u), .47, -.27, palm=60)}, 2.6, lean=(0, 6, 22), curl={'L': 40, 'R': (6, 60)})
job('Take a Selfie', 'Phone held high', lambda u, A: {'R': Arm(flex=82, out=24, elbow=12 + 3 * wave(u)), 'L': Arm(flex=20, out=34, elbow=100, palm=-20)}, 3.0, lean=(-2, -5, -8), curl={'L': (4, 60), 'R': 50}, tilt_=5)
job('Take a Photo', 'Camera at the eyes', lambda u, A: both(lambda s, k: reach(.08, .32, .0, 'head', (1, .1, -.8))), 3.0, lean=(4, 6, 2), curl=46, feet=step(.10))
job('Read a Book', 'Turning a page now and then', lambda u, A: {'L': reach(.08, .44, -.30, palm=-50), 'R': reach(.08 - .12 * hold(u, .66, .72, .1), .44, -.30 + .05 * hold(u, .66, .72, .1), palm=-50)}, 5.0, lean=(0, 7, 24), curl=30)
job('Write on a Board', 'Chalk on a blackboard', lambda u, A: {'R': reach(.10 + .16 * wave(u), .62, .02 + .03 * wave(u * 6), palm=60), 'L': Arm(flex=8, out=10, elbow=20)}, 3.0, lean=(0, 0, -4), curl={'L': 14, 'R': 56}, turn=6)
job('Sweep the Floor', 'Long strokes with a broom', lambda u, A: {'R': reach(.04 + .16 * A * wave(u), .46, -.24, palm=20), 'L': reach(-.02 - .18 * A * wave(u), .54, -.56, palm=20)}, 1.6, lean=(9, 13, 6), curl=70, feet=step(), sway=.05)
job('Mop', 'Pushing a mop to and fro', lambda u, A: {'R': reach(.08, .42 + .12 * A * wave(u), -.22, palm=20), 'L': reach(.0, .56 + .14 * A * wave(u), -.54, palm=20)}, 1.7, lean=(12, 14, 4), curl=70, feet=step(.18))
job('Wipe a Table', 'Circles with a cloth', lambda u, A: {'R': reach(.14 + .14 * A * wave(u), .60 + .08 * A * wave(u, .25), -.56, palm=80), 'L': reach(.22, .50, -.60, palm=80)}, 1.4, lean=(16, 16, 2), curl=6)
job('Clean a Window', 'Big circles on the glass', lambda u, A: {'R': reach(.16 + .18 * A * wave(u), .56, .04 + .16 * A * wave(u, .25), palm=70, wrist=-40), 'L': Arm(**HIP)}, 1.6, lean=(0, 1, -6), curl={'L': 34, 'R': 6})
job('Stir a Pot', 'Cooking ugali or soup', lambda u, A: {'R': reach(.08 + .09 * A * wave(u), .54 + .08 * A * wave(u, .25), -.46, palm=30), 'L': reach(.20, .50, -.54)}, 1.2, lean=(5, 9, 16), curl=68)
job('Chop Food', 'Knife on a board', lambda u, A: {'R': reach(.08, .54, -.50 + .08 * A * (1 - hit(u, 2)), palm=20), 'L': reach(.02 + .03 * wave(u * .5), .54, -.54, palm=70)}, .9, lean=(4, 8, 20), curl={'L': 50, 'R': 70})
job('Pound Grain', 'Heavy pestle in a mortar', lambda u, A: both(lambda s, k: reach(.03, .44 + .03 * k, -.10 - .10 * (k > 0) - .30 * A * hit(u, 1))), 1.2, lean=(6, 8, 6), curl=74, bob=.06, beats=1, feet=lambda u: both(lambda s, k: Foot(out=.12, yaw=18)))
job('Dig with a Hoe', 'Farming with a jembe', lambda u, A: both(lambda s, k: Arm(flex=keyed(u, (0, 40), (.35, 138), (.55, 40), (1, 40)) - 8 * k, out=2, turn=22, elbow=keyed(u, (0, 14), (.35, 62), (.55, 12), (1, 14)))), 1.8, lean=(20, 16, -10), curl=74, feet=step(.16), legs=.05)
job('Dig with a Spade', 'Push, lift and throw', lambda u, A: {'L': reach(.06 + .10 * hold(u, .55, .75, .15), .56, -.62 + .30 * A * hold(u, .5, .72, .18), palm=-20), 'R': reach(.12, .30, -.44 + .20 * hold(u, .5, .72, .18))}, 2.4, lean=(16, 14, 6), curl=70, feet=step(.18), legs=.05)
job('Hammer', 'Hitting a nail', lambda u, A: {'R': Arm(flex=52 + 30 * (1 - hit(u, 1)), out=12, elbow=34 + 70 * A * (1 - hit(u, 1))), 'L': reach(.04, .56, -.34)}, .8, lean=(3, 6, 14), curl={'L': 56, 'R': 74})
job('Saw Wood', 'Forward and back', lambda u, A: {'R': reach(.10, .38 + .18 * A * wave(u), -.46 - .05 * wave(u)), 'L': reach(.16, .52, -.58, palm=70)}, .9, lean=(16, 14, 6), curl={'L': 10, 'R': 72}, feet=step(.18), turn=-8)
job('Paint a Wall', 'Roller up and down', lambda u, A: {'R': reach(.12, .60, -.10 + .30 * A * wave(u), palm=50), 'L': Arm(flex=6, out=14, elbow=16)}, 1.8, lean=(1, 0, -5), curl={'L': 14, 'R': 70}, feet=step(.10))
job('Climb a Ladder', 'Hand over hand', lambda u, A: both(lambda s, k: reach(.16, .50, .10 + .22 * A * wave(u) * k)), 1.4, lean=(4, 2, -10), curl=70, feet=lambda u: both(lambda s, k: Foot(out=.0, fwd=.10, up=.16 - .16 * wave(u) * k)), legs=.02)
job('Pull a Rope', 'Hand over hand', lambda u, A: both(lambda s, k: reach(.05, .52 + .20 * A * wave(u) * k, -.30)), 1.2, lean=(-8, -10, 4), curl=74, feet=step(.24), legs=.10)
job('Knock on a Door', 'Three knocks', lambda u, A: {'R': reach(.10, .52 + .08 * A * hit(u, 4) * hold(u, .1, .72, .08), -.02, wrist=10), 'L': REST}, 1.8, lean=(1, 2, -2), curl={'L': 14, 'R': 74})
job('Drive', 'Hands on a steering wheel', lambda u, A: both(lambda s, k: reach(.18, .56, -.30 + .08 * A * wave(u) * k)), 3.0, lean=(-2, -3, 0), curl=66)
job('Eat', 'Hand to the mouth', lambda u, A: {'R': (reach(.10, .50, -.52, palm=-30), reach(.04, .27, -.14, 'head', (.9, .1, -1), palm=-20), .5 - .5 * cos(2 * pi * u)), 'L': reach(.10, .46, -.50, palm=-60)}, 2.2, lean=(1, 6, 8), curl=40)
job('Drink', 'Lifting a cup', lambda u, A: {'R': (reach(.14, .48, -.38), reach(.04, .27, -.12, 'head', (.9, .1, -1)), hold(u, .34, .66, .2)), 'L': REST}, 3.4, lean=(0, -1, 0), curl={'L': 14, 'R': 54})
job('Pour a Drink', 'From a jug into a cup', lambda u, A: {'R': reach(.06, .52, -.20, palm=30 + 60 * hold(u, .3, .7, .18)), 'L': reach(.02, .52, -.44)}, 3.2, lean=(1, 6, 16), curl=60)
job('Wash Hands', 'Rubbing with soap', lambda u, A: both(lambda s, k: reach(.02, .48 + .03 * wave(u * 2) * k, -.48, palm=30 * wave(u) * k)), 1.4, lean=(6, 10, 16), curl=18)
job('Iron Clothes', 'Slow strokes with an iron', lambda u, A: {'R': reach(.10 + .18 * A * wave(u), .54, -.50, palm=50), 'L': reach(.26, .52, -.54, palm=80)}, 2.2, lean=(6, 9, 18), curl={'L': 6, 'R': 70})
job('Rock a Baby', 'Baby in the arms', lambda u, A: {'L': reach(-.14, .40, -.38, pole=(1, -.2, -.8), palm=-60), 'R': reach(-.12, .44, -.44, pole=(1, -.2, -.8), palm=-60)}, 2.6, lean=(-2, 0, 22), curl=22, sway=.07, tilt_=0)
job('Carry on Shoulder', 'Holding a load on one shoulder', lambda u, A: {'R': Arm(flex=30, out=96, elbow=122), 'L': Arm(**HIP)}, 3.2, lean=(1, 3, 0), curl=50, tilt_=6)

# -- Sport ----------------------------------------------------------------------------------------------------------------
S_ = 'SPORT'


def dribble(u, A):
    p = Pose()
    b = hit(u, 2)
    p.foot = {'L': Foot(out=.08, fwd=.12, yaw=10), 'R': Foot(out=.10, fwd=-.10, yaw=22)}
    p.shift = (0, 0, -.14 - .02 * b)
    p.hips, p.chest, p.head = (18, 0, -4), (12, 0, 6), (-26, 0, 10 * A * wave(u))
    p.arm = {'R': reach(.26, .50, -.62 + .20 * A * (1 - b), palm=80, wrist=20 * b), 'L': Arm(flex=30, out=44, elbow=70)}
    p.curl = {'L': 12, 'R': 14}
    return p


add('Dribble', S_, dribble, 1.0, info='Bouncing a basketball')


def shoot(u, A):
    p = Pose()
    down, up = keyed(u, (0, 0), (.22, 1), (.40, 0), (1, 0)), keyed(u, (.26, 0), (.44, 1), (.70, 1), (1, 0))
    air = .16 * A * sin(pi * min(max((u - .36) / .24, 0), 1))
    p.shift = (0, 0, -.02 - .18 * down + air)
    p.foot = both(lambda s, k: Foot(out=.03, up=air * .95, pitch=min(air * 260, 34), yaw=8))
    p.hips, p.chest, p.head = (16 * down, 0, 0), (6 * down, 0, 0), (-16 * down - 8 * up, 0, 0)
    low = reach(.08, .42, -.30)
    p.arm = {'R': (low, Arm(flex=30, out=140, turn=20, elbow=16, wrist=46 * up), up), 'L': (low, Arm(flex=40, out=124, turn=20, elbow=36), up)}
    return p


add('Basketball Shot', S_, shoot, 1.9, info='Jump shot')


def football_kick(u, A):
    p = Pose()
    back, front = hold(u, .24, .30, .18), hold(u, .46, .54, .14)
    p.foot['L'] = Foot(out=.04, yaw=14)
    p.foot['R'] = Foot(out=-.02, fwd=-.36 * back + .44 * A * front, up=.12 * back + .22 * A * front, pitch=44 * back + 10 * front, yaw=12)
    p.shift = (.05 * max(back, front), 0, -.05)
    p.hips, p.chest = (8 * back - 12 * front, 0, -16 * back + 18 * front), (6, 0, 18 * back - 14 * front)
    p.arm = {'L': Arm(flex=30 * back + 20 - 30 * front, out=54, elbow=24), 'R': Arm(flex=8 + 40 * front, out=30, elbow=34)}
    return p


add('Football Kick', S_, football_kick, 1.7, info='Shooting at goal')


def juggle(u, A):
    p = Pose()
    w = wave(u)
    p.foot = both(lambda s, k: Foot(out=.02, fwd=.16 * max(0, w * k), up=.22 * A * max(0, w * k) ** 1.4, pitch=-8 * max(0, w * k), yaw=8))
    p.shift = (-.045 * w, 0, -.04)
    p.chest, p.head = (8, 4 * w, 0), (20, 0, 0)
    p.arm = both(lambda s, k: Arm(flex=8, out=40 + 10 * w * k, elbow=30))
    return p


add('Keep the Ball Up', S_, juggle, 1.0, info='Juggling a football')


def header(u, A):
    p = Pose()
    down, hit_ = keyed(u, (0, 0), (.24, 1), (.38, 0), (.74, .5), (1, 0)), hold(u, .50, .54, .10)
    air = .22 * A * sin(pi * min(max((u - .34) / .34, 0), 1))
    p.shift = (0, 0, -.02 - .18 * down + air)
    p.foot = both(lambda s, k: Foot(up=air * .94, pitch=min(air * 240, 36), yaw=8))
    p.hips, p.chest, p.head = (14 * down - 8 * (air > 0) * air * 4 + 10 * hit_, 0, 0), (20 * hit_ - 40 * air + 20 * air, 0, 0), (26 * hit_ - 30 * air, 0, 0)
    p.arm = both(lambda s, k: Arm(flex=20 - 40 * down, out=40, elbow=50))
    return p


add('Header', S_, header, 1.7, info='Heading a football')


def bat(u, A):
    p = Pose()
    s = keyed(u, (0, 0), (.30, .12), (.52, 1), (.72, 1), (1, 0))
    p.foot = {'L': Foot(out=.14, fwd=.06, yaw=30), 'R': Foot(out=.14, yaw=20, pitch=30 * s)}
    p.shift = (.06 * (2 * s - 1), 0, -.10)
    p.hips, p.chest, p.head = (8, 0, -22 + 50 * A * s), (6, 0, -34 + 78 * A * s), (0, 0, 46 - 60 * s)
    p.arm = {k: (reach(-.02 if k == 'L' else .22, .30, .02), reach(.18 if k == 'L' else -.04, .62, -.24), s) for k in 'LR'}
    p.curl = dict(FIST)
    return p


add('Swing a Bat', S_, bat, 1.7, info='Baseball or cricket swing')


def tennis(u, A):
    p = Pose()
    s = keyed(u, (0, 0), (.28, -.4), (.52, 1), (.68, 1), (1, 0))
    p.foot = {'L': Foot(out=.08, fwd=.14, yaw=8), 'R': Foot(out=.12, fwd=-.12, yaw=30, pitch=20 * max(0, s))}
    p.shift = (0, .03 * s, -.09)
    p.hips, p.chest, p.head = (6, 0, 16 * s), (5, 0, 34 * A * s), (0, 0, -26 * s)
    p.arm = {'R': (Arm(flex=6, out=62, turn=-30, elbow=40), Arm(flex=88, out=-10, turn=20, elbow=46), ease(.5 + s * .5)), 'L': Arm(flex=34, out=34, elbow=50)}
    p.curl['R'] = 72
    return p


add('Tennis Forehand', S_, tennis, 1.6, info='Forehand stroke')


def throw(u, A):
    p = Pose()
    b, f = hold(u, .26, .36, .2), hold(u, .52, .62, .13)
    p.foot = {'L': Foot(out=.05, fwd=.20, up=.10 * sin(pi * min(max((u - .2) / .25, 0), 1)), yaw=6), 'R': Foot(out=.08, fwd=-.14, yaw=30, pitch=30 * f)}
    p.shift = (0, -.05 * b + .06 * f, -.07)
    p.hips, p.chest, p.head = (-4 * b + 8 * f, 0, -20 * b + 20 * f), (-9 * b + 18 * A * f, 0, -30 * b + 34 * A * f), (0, 0, 40 * b - 40 * f)
    p.arm = {'R': (Arm(flex=8, out=100, turn=-60, elbow=96), Arm(flex=70, out=20, elbow=16), ease(max(0, u - .40) / .16) if u < .75 else 1), 'L': Arm(flex=60 * b + 14, out=30, elbow=30)}
    if u > .75:
        p.arm['R'] = (Arm(flex=70, out=20, elbow=16), Arm(flex=8, out=100, turn=-60, elbow=96), ease((u - .75) / .25))
    p.curl['R'] = 46 - 40 * f
    return p


add('Throw a Ball', S_, throw, 1.9, info='Overarm throw')


def volley(u, A):
    p = Pose()
    b = hit(u, 1)
    p.shift = (0, 0, -.16 + .11 * A * b)
    p.foot = both(lambda s, k: Foot(out=.12, fwd=.06 * k, yaw=10, pitch=12 * b))
    p.hips, p.chest, p.head = (12 - 8 * b, 0, 0), (4, 0, 0), (-24, 0, 0)
    p.arm = both(lambda s, k: reach(.10, .34 + .12 * b, .12 + .18 * A * b, 'head', (1, 0, -.6), wrist=-30))
    p.curl = {'L': 16, 'R': 16}
    return p


add('Volleyball Set', S_, volley, 1.3, info='Both hands over the head')


def weights(u, A):
    p = Pose()
    w = .5 - .5 * cos(2 * pi * u)
    p.foot = both(lambda s, k: Foot(out=.12, yaw=18))
    p.shift = (0, 0, -.05 - .03 * (1 - w))
    p.chest, p.head = (-5, 0, 0), (-4, 0, 0)
    p.arm = both(lambda s, k: Arm(flex=16, out=62 + 100 * w, turn=-20 * (1 - w), elbow=112 - 100 * w))
    p.shrug, p.curl = {'L': 10 * w, 'R': 10 * w}, dict(FIST)
    return p


add('Lift Weights', S_, weights, 2.4, info='Overhead press')


def curls(u, A):
    p = standing(u, .4)
    p.foot = both(lambda s, k: Foot(out=.08, yaw=14))
    p.arm = both(lambda s, k: Arm(flex=6, out=10, elbow=14 + 112 * (.5 - .5 * A * cos(2 * pi * u) * k), palm=-60))
    p.curl = dict(FIST)
    return p


add('Biceps Curls', S_, curls, 2.2, info='One dumbbell after the other')


def deadlift(u, A):
    p = Pose()
    d = .5 + .5 * cos(2 * pi * u)
    p.foot = both(lambda s, k: Foot(out=.06, yaw=12))
    p.shift = (0, -.15 * d, -.02 - .22 * d)
    p.hips, p.chest, p.head = (48 * A * d, 0, 0), (10 * d - 3, 0, 0), (-32 * d, 0, 0)
    p.arm = both(lambda s, k: Arm(flex=6 + 50 * d, out=6, elbow=4))
    p.curl = dict(FIST)
    return p


add('Deadlift', S_, deadlift, 2.8, info='Bar from the floor')


def lunge(u, A):
    p = Pose()
    v = (u * 2) % 1
    d = .5 - .5 * cos(2 * pi * v)
    f, b = ('L', 'R') if u < .5 else ('R', 'L')
    lift = .06 * sin(pi * min(v * 4, 1)) + .06 * sin(pi * min(max(v - .75, 0) * 4, 1))
    p.foot[f] = Foot(fwd=.46 * A * ease(d * 1.4), up=lift, yaw=4)
    p.foot[b] = Foot(fwd=-.10 * d, yaw=6, pitch=44 * d)
    p.shift = (0, .16 * d, -.02 - .34 * d)
    p.arm = arms(Arm(**HIP))
    p.curl = {'L': 34, 'R': 34}
    return p


add('Lunges', S_, lunge, 3.6, info='Left leg, right leg')


def toe_touch(u, A):
    p = Pose()
    d = .5 - .5 * cos(2 * pi * u)
    p.foot = both(lambda s, k: Foot(out=.05, yaw=8))
    p.shift = (0, -.14 * d, -.015)
    p.hips, p.chest, p.head = (62 * A * d, 0, 0), (30 * d - 8 * (1 - d), 0, 0), (10 * d, 0, 0)
    p.arm = both(lambda s, k: Arm(flex=60 + 90 * (1 - d) - 6 * d, out=8, elbow=8))
    return p


add('Touch Your Toes', S_, toe_touch, 3.0, info='Up high, down low')


def side_bend(u, A):
    p = Pose()
    w = wave(u)
    p.foot = both(lambda s, k: Foot(out=.12, yaw=16))
    p.shift = (-.05 * w, 0, -.02)
    p.hips, p.chest, p.head = (0, 7 * A * w, 0), (0, 24 * A * w, 0), (0, 8 * w, 0)
    p.arm = {'L': (Arm(**HIP), Arm(flex=10, out=160, elbow=24), ease(.5 - .7 * w)), 'R': (Arm(**HIP), Arm(flex=10, out=160, elbow=24), ease(.5 + .7 * w))}
    return p


add('Side Bends', S_, side_bend, 3.2, info='One arm over the head')


def arm_circles(u, A):
    p = standing(u, .4)
    p.foot = both(lambda s, k: Foot(out=.07, yaw=14))
    p.arm = both(lambda s, k: Arm(flex=22 * A * wave(u, .25), out=88 + 20 * A * wave(u), elbow=6))
    return p


add('Arm Circles', S_, arm_circles, 1.2, info='Warming up the shoulders')


def torso_twist(u, A):
    p = Pose()
    w = wave(u)
    p.foot = both(lambda s, k: Foot(out=.12, yaw=16))
    p.shift = (0, 0, -.05)
    p.hips, p.chest, p.head = (0, 0, 10 * w), (0, 0, 40 * A * w), (0, 0, 6 * w)
    p.arm = both(lambda s, k: Arm(flex=36, out=62, turn=10, elbow=100))
    return p


add('Torso Twist', S_, torso_twist, 1.6, info='Turning left and right')


def tree(u, A):
    p = Pose()
    w = wave(u)
    p.foot = {'L': Foot(out=-.085, yaw=10), 'R': Foot(out=-.02, up=.42, yaw=58, pitch=30)}
    p.knees = 16
    p.shift = (.075 + .006 * w, 0, -.01)
    p.chest, p.head = (-3, 1.5 * w, 0), (-2, 0, 0)
    p.arm = both(lambda s, k: Arm(flex=8, out=168, elbow=26))
    p.curl = dict(FLAT)
    return p


add('Yoga Tree', S_, tree, 5.0, info='Balancing on one leg')


def warrior(u, A):
    p = Pose()
    w = wave(u)
    p.foot = {'L': Foot(out=.34, yaw=70), 'R': Foot(out=.34, yaw=14)}
    p.shift = (.10, 0, -.27 + .01 * w)
    p.chest, p.head = (-2, 0, 0), (0, 0, 66)
    p.arm = arms(Arm(flex=2, out=88 + w, elbow=4))
    p.curl = dict(FLAT)
    return p


add('Yoga Warrior', S_, warrior, 5.0, info='Wide stance, arms level')


def archery(u, A):
    p = Pose()
    d = keyed(u, (0, 0), (.36, 1), (.66, 1), (.69, .1), (1, 0))
    p.foot = {'L': Foot(out=.14, yaw=60), 'R': Foot(out=.14, yaw=20)}
    p.shift = (0, 0, -.03)
    p.chest, p.head = (-2, 0, -34), (0, 0, 62)
    p.arm = {'L': Arm(flex=52, out=74, elbow=4), 'R': (Arm(flex=72, out=30, elbow=60), Arm(flex=40, out=84, elbow=138), d)}
    p.curl = {'L': 72, 'R': 60 * (u < .67) + 6}
    return p


add('Archery', S_, archery, 3.4, info='Draw, aim and release')


def swim_crawl(u, A):
    p = Pose()
    p.foot = both(lambda s, k: Foot(out=.05, yaw=8, pitch=8))
    p.shift = (0, -.08, -.10)
    p.hips, p.chest, p.head = (30, 0, 8 * wave(u)), (26, 0, 22 * A * wave(u)), (-24, 0, 26 * wave(u, .1))
    p.arm = swimming(1)(u, 0, A)
    p.curl = {'L': 6, 'R': 6}
    return p


add('Swim Crawl', S_, swim_crawl, 1.6, info='Front crawl, standing')


def bowling(u, A):
    p = Pose()
    s = keyed(u, (0, 0), (.32, -1), (.56, 1), (.74, 1), (1, 0))
    d = hold(u, .44, .72, .26)
    p.foot = {'L': Foot(fwd=.26 * d, yaw=6), 'R': Foot(fwd=-.28 * d, out=-.05 * d, yaw=8, pitch=48 * d)}
    p.shift = (0, .04 * d, -.02 - .22 * d)
    p.hips, p.chest, p.head = (24 * d, 0, 0), (12 * d, 0, 8 * s), (-28 * d, 0, 0)
    p.arm = {'R': Arm(flex=10 + 62 * A * s, out=6, elbow=8), 'L': Arm(flex=16, out=20 + 34 * d, elbow=20)}
    p.curl['R'] = 40
    return p


add('Bowling', S_, bowling, 2.6, info='Swing, slide and let go')

# -- Fighting ---------------------------------------------------------------------------------------------------------------------
F_ = 'FIGHT'
GUARD = reach(.12, .36, -.14, 'head', (.5, .1, -1))
stance = lambda: {'L': Foot(out=.05, fwd=.17, yaw=4), 'R': Foot(out=.08, fwd=-.16, yaw=34, pitch=14)}


def fight(label, info, seconds, act):
    def func(u, A):
        p = Pose()
        p.foot, p.arm, p.curl = stance(), arms(GUARD), {'L': 76, 'R': 76}
        p.shift = (0, 0, -.10 - .012 * cos(4 * pi * u))
        p.hips, p.chest, p.head = (5, 0, -14), (8, 0, -12), (2, 0, 24)
        act(p, u, A)
        return p
    add(label, F_, func, seconds, info=info)


def act(p, u, A):
    p.shift = (.03 * wave(u), 0, -.11 - .02 * cos(4 * pi * u))
    p.head = (2, 4 * wave(u), 24)
fight('Fight Stance', 'Ready and moving', 1.4, act)


def act(p, u, A):
    w = hold(u, .40, .48, .14)
    p.hips, p.chest, p.head = (5, 0, -14 + 34 * w), (8, 0, -12 + 48 * A * w), (2, 0, 24 - 60 * w)
    p.arm['R'] = (GUARD, reach(-.10, .56, -.08, 'head', (1, 0, .2)), w)
    p.foot['R'].pitch += 18 * w
fight('Hook', 'Round punch', 1.2, act)


def act(p, u, A):
    d, w = hold(u, .20, .26, .16), hold(u, .44, .52, .13)
    p.shift = (0, .03 * w, -.10 - .12 * d)
    p.hips, p.chest, p.head = (5 + 8 * d - 8 * w, 0, -14 + 30 * w), (8 + 8 * d - 12 * w, 0, -12 - 14 * d + 40 * A * w), (2, 0, 24 - 46 * w)
    p.arm['R'] = (GUARD, reach(.06, .48, .02, 'head', (.5, -.2, -1), palm=-60), w)
fight('Uppercut', 'From below', 1.3, act)


def act(p, u, A):
    w = hold(u, .34, .56, .16)
    for s in 'LR':
        p.arm[s] = (GUARD, reach(.04, .28, -.02, 'head', (.6, .1, -1)), w)
    p.chest, p.head = (8 + 14 * w, 0, -12), (2 + 12 * w, 0, 24 - 14 * w)
    p.shift = (0, -.04 * w, -.10 - .05 * w)
fight('Block', 'Arms close, take the hit', 1.4, act)


def act(p, u, A):
    s = wave(u)
    p.shift = (.13 * A * s, 0, -.13 - .06 * abs(s))
    p.hips, p.chest, p.head = (8, -6 * s, -12), (12, 16 * A * s, -10), (2, 6 * s, 22)
    p.foot['L'].out, p.foot['R'].out = .10, .13
fight('Dodge', 'Leaning left and right', 1.3, act)


def act(p, u, A):
    lift, out = keyed(u, (.10, 0), (.30, .7), (.44, 1), (.56, .8), (.80, 0)), hold(u, .40, .50, .12)
    p.foot['R'] = Foot(out=.08 + .52 * A * out, fwd=-.16 * (1 - lift) + .10 * lift, up=.60 * min(A, 1.1) * lift, yaw=34 * (1 - lift), pitch=14)
    p.foot['L'].yaw = 4 + 40 * lift
    p.shift = (.10 * lift, 0, -.08)
    p.hips, p.chest, p.head = (5, 20 * out, -14 + 6 * lift), (4, 12 * out, -8), (2, -14 * out, 10 - 30 * lift)
fight('Side Kick', 'Straight out to the side', 1.7, act)


def act(p, u, A):
    lift, turn_ = keyed(u, (.10, 0), (.34, .8), (.46, 1), (.58, .8), (.84, 0)), keyed(u, (.16, 0), (.48, 1), (.62, 1), (.9, 0))
    p.foot['R'] = Foot(out=.08 + .34 * sin(pi * turn_) * lift, fwd=-.16 + .66 * A * turn_ * lift + .1 * lift, up=.62 * min(A, 1.1) * lift, yaw=34 - 30 * turn_, pitch=20)
    p.foot['L'].yaw = 4 + 46 * turn_
    p.shift = (.09 * lift, 0, -.07)
    p.hips, p.chest, p.head = (-6 * lift, 8 * lift, -14 + 46 * turn_), (4, 0, -12 - 8 * turn_), (0, 0, 24 - 40 * turn_)
    p.arm['R'] = (GUARD, Arm(flex=-20, out=40, elbow=30), lift)
fight('Roundhouse Kick', 'Swinging kick', 1.7, act)


def act(p, u, A):
    w = hold(u, .36, .48, .16)
    p.foot['R'] = Foot(out=.02, fwd=-.16 + .34 * w, up=.44 * min(A, 1.1) * w, yaw=30 * (1 - w), pitch=30)
    p.shift = (.06 * w, .03 * w, -.08)
    p.hips, p.chest = (-6 * w + 5, 0, -14 + 24 * w), (8 + 8 * w, 0, -8)
    for s in 'LR':
        p.arm[s] = (GUARD, reach(.10, .40, -.46), w)
fight('Knee Strike', 'Pulling down onto the knee', 1.3, act)


def act(p, u, A):
    w = hold(u, .38, .46, .13)
    p.hips, p.chest, p.head = (5, 0, -14 + 26 * w), (8, 0, -12 + 44 * A * w), (2, 0, 24 - 48 * w)
    p.arm['R'] = (GUARD, Arm(flex=86, out=20, turn=20, elbow=136), w)
fight('Elbow Strike', 'Short and close', 1.2, act)


def karate(u, A):
    p = Pose()
    w = wave(u)
    f = ease(.5 + .9 * w)
    p.foot = both(lambda s, k: Foot(out=.20, yaw=28))
    p.shift = (0, 0, -.22)
    p.chest, p.head = (-2, 0, 14 * A * w), (0, 0, -10 * w)
    out, back = Arm(flex=86, out=-4, elbow=4, palm=80), Arm(flex=-22, out=12, elbow=104, palm=-70)
    p.arm = {'L': (out, back, f), 'R': (back, out, f)}
    p.curl = {'L': 76, 'R': 76}
    return p


add('Karate Punches', F_, karate, 1.2, info='Horse stance, left and right')


def tai_chi(u, A):
    p = Pose()
    w, q = wave(u), wave(u, .25)
    p.foot = both(lambda s, k: Foot(out=.18, yaw=20))
    p.shift = (.11 * A * w, 0, -.17 - .03 * q)
    p.hips, p.chest, p.head = (0, 0, 8 * w), (0, 0, 18 * A * w), (0, 0, 8 * w)
    p.arm = both(lambda s, k: reach(.18 + .10 * w * k, .52 + .08 * q * k, -.24 + .16 * A * q * k, palm=40 * w, wrist=-20))
    p.curl = {'L': 10, 'R': 10}
    return p


add('Tai Chi', F_, tai_chi, 7.0, info='Slow, flowing hands')


def sword(u, A):
    p = Pose()
    s = keyed(u, (0, 0), (.26, 1), (.42, 0), (.60, 0), (1, 0))
    p.foot = stance()
    p.shift = (0, .04 * (1 - s), -.12)
    p.hips, p.chest, p.head = (8 - 8 * s, 0, 0), (14 - 22 * A * s, 0, -8), (-6, 0, 6)
    p.arm = both(lambda n, k: (reach(.0, .54, -.40), Arm(flex=140, out=6, turn=20, elbow=70), s))
    p.curl = dict(FIST)
    return p


add('Sword Slash', F_, sword, 1.5, info='Both hands, from above')


def knocked(u, A):
    p = standing(u, .3)
    w = keyed(u, (.08, 0), (.18, 1), (.40, .7), (.9, 0))
    p.shift = (.02 * w, -.13 * A * w, -.03 - .05 * w)
    p.hips, p.chest, p.head = (-6 * w, 0, 8 * w), (-20 * A * w, 6 * w, 10 * w), (16 * w - 14 * A * w, 8 * w, 18 * w)
    p.foot['R'] = Foot(out=.05, fwd=-.24 * ease(w * 1.3), yaw=20)
    p.arm = both(lambda s, k: Arm(flex=4 + 40 * w, out=9 + 34 * w, elbow=15 + 30 * w))
    return p


add('Get Hit', F_, knocked, 1.6, info='Knocked back a step')


def throw_down(u, A):
    p = Pose()
    c = keyed(u, (0, 0), (.45, 1), (.55, 1), (.68, 0), (1, 0))
    p.foot = {'L': Foot(out=.08, fwd=.14, yaw=6), 'R': Foot(out=.12, fwd=-.12, yaw=26)}
    p.shift = (0, -.05 * c + .03 * (1 - c), -.12 - .08 * c)
    p.hips, p.chest, p.head = (4, 0, -30 * c), (6, 0, -24 * c), (0, 0, 40 * c)
    far, near = reach(.10, .66, -.20, wrist=-50), reach(.08, .28, -.46)
    p.arm = arms((far, near, c))
    p.curl = {'L': 10, 'R': 10}
    return p


add('Energy Blast', F_, throw_down, 2.4, info='Gather power, push it out')

# -- Resting poses ---------------------------------------------------------------------------------------------------------------------
R_ = 'IDLE'


def rest(label, info, seconds, act):
    def func(u, A):
        p = standing(u, .8)
        act(p, u, A)
        return p
    add(label, R_, func, seconds, info=info)


def chair(p, u, A, low=.47, fwd=.42):
    """Sitting on something about knee high."""
    p.foot = both(lambda s, k: Foot(out=.03, fwd=fwd, yaw=10))
    p.shift = (0, 0, -low)
    p.hips = (-4, 0, 0)


def act(p, u, A):
    chair(p, u, A)
    p.chest, p.head = (5 - 1.5 * wave(u * 2), 0, 0), (0, 0, 10 * A * wave(u))
    p.arm = arms(reach(.17, .40, -.66, pole=(1, -.6, -.2), palm=80))
rest('Sit', 'On a chair, hands on the knees', 5.0, act)


def act(p, u, A):
    chair(p, u, A)
    a, b = wave(u * 2) * .5 + .5, wave(u * 3, .2) * .5 + .5
    p.chest, p.head = (7, 0, 5 * A * wave(u)), (3 * wave(u * 3), 4 * wave(u, .1), 10 * A * wave(u, .1))
    p.arm = {'L': Arm(flex=30 + 18 * A * a, out=16 + 10 * b, elbow=84, palm=-50 * b), 'R': Arm(flex=30 + 18 * A * b, out=16 + 10 * a, elbow=84, palm=-50 * a)}
rest('Sit and Talk', 'Chatting on a chair', 5.0, act)


def act(p, u, A):
    chair(p, u, A)
    p.chest, p.head = (13, 0, 0), (12 + 2 * wave(u * 3), 0, 6 * wave(u))
    p.arm = both(lambda s, k: reach(.12, .50, -.46 + .012 * wave(u * 6, .25 * k), palm=80))
    p.curl = {'L': 24, 'R': 24}
rest('Sit and Type', 'Working at a desk', 3.0, act)


def act(p, u, A):
    chair(p, u, A)
    p.chest, p.head = (26 + 2 * wave(u), 0, 0), (24, 0, 4 * wave(u))
    p.arm = arms(reach(.05, .46, -.54, pole=(1, -.4, -.5)))
rest('Sit Sadly', 'Elbows on the knees, head down', 5.0, act)


def act(p, u, A):
    chair(p, u, A)
    b = pulse(u * 4)
    p.chest, p.head = (6 + 4 * b, 5 * wave(u), 0), (8 * b, -4 * wave(u), 0)
    p.arm = clapping(4, -.26)(u, b, A)
rest('Sit and Clap', 'In the audience', 2.4, act)


def act(p, u, A):
    chair(p, u, A, .47, .44)
    p.chest = (-3, 0, 0)
    p.arm = both(lambda s, k: reach(.18, .54, -.30 + .08 * A * wave(u) * k))
    p.curl = {'L': 66, 'R': 66}
    p.head = (0, 0, 14 * A * wave(u, .1))
rest('Sit and Drive', 'In a car seat', 4.0, act)


def act(p, u, A):
    p.foot = {'L': Foot(out=.04, fwd=.34, yaw=6), 'R': Foot(out=.04, fwd=-.32, yaw=6, pitch=62)}
    p.shift = (0, 0, -.43)
    p.chest, p.head = (2 - 1.5 * wave(u * 2), 0, 0), (0, 0, 6 * A * wave(u))
    p.arm = {'L': reach(.14, .44, -.62, pole=(1, -.6, -.2), palm=70), 'R': Arm(flex=6, out=10, elbow=20)}
rest('Kneel', 'Down on one knee', 5.0, act)


def act(p, u, A):
    w = hold(u, .2, .85, .15)
    p.foot = {'L': Foot(out=.04, fwd=.34, yaw=6), 'R': Foot(out=.04, fwd=-.32, yaw=6, pitch=62)}
    p.shift = (0, 0, -.43)
    p.chest, p.head = (-4 * w, 0, 0), (-12 * w, 4 * wave(u), 0)
    p.arm = {'R': reach(.10, .40 + .16 * w, -.26, palm=-50), 'L': reach(.04, .32 + .12 * w, -.30, palm=-50)}
    p.curl = {'L': 30, 'R': 44}
rest('Propose', 'On one knee with a ring', 4.5, act)


def act(p, u, A):
    p.foot = both(lambda s, k: Foot(out=.08, yaw=26, pitch=26))
    p.knees = 14
    p.shift = (0, -.03, -.62)
    p.hips, p.chest, p.head = (24, 0, 0), (14 - 1.5 * wave(u * 2), 0, 0), (-22, 0, 14 * A * wave(u))
    p.arm = both(lambda s, k: reach(.10, .52, -.42, pole=(1, -.4, -.4)))
rest('Crouch', 'Sitting on the heels', 5.0, act)


def act(p, u, A):
    p.foot = {'L': Foot(out=.05, yaw=20), 'R': Foot(out=-.05, fwd=.14, yaw=4, pitch=20)}
    p.shift = (.10, -.02, -.02)
    p.hips, p.chest, p.head = (0, -6, 0), (-4, 12, -6), (2, -8, 10 * A * wave(u))
    p.arm = {'L': Arm(flex=6, out=66, elbow=62, palm=30), 'R': reach(.20, .22, -.74, pole=(1, -.6, 0))}
rest('Lean on a Wall', 'One shoulder against a wall', 5.0, act)


def act(p, u, A):
    p.foot = both(lambda s, k: Foot(out=.08, yaw=16))
    p.chest, p.head = (-7, 0, 0), (0, 0, 16 * A * wave(u))
    p.arm = arms(reach(.03, -.24, -.70, pole=(1, -.6, -.2)))
rest('Guard', 'Hands behind the back', 5.0, act)


def act(p, u, A):
    p.foot = both(lambda s, k: Foot(out=-.055, yaw=12))
    p.shift = (0, 0, 0)
    p.hips, p.chest, p.head = (0, 0, 0), (-5, 0, 0), (0, 0, 0)
    p.arm = arms(Arm(flex=0, out=3, elbow=3))
    p.curl = {'L': 40, 'R': 40}
rest('Attention', 'Standing like a soldier', 4.0, act)


def act(p, u, A):
    x = keyed(u, (0, 0), (.25, 0), (.40, 1), (.75, 1), (.90, 0), (1, 0))
    p.shift = (.055 * (2 * x - 1), 0, -.025)
    p.foot = {'L': Foot(out=.05, fwd=.07 * (1 - x), yaw=14), 'R': Foot(out=.05, fwd=.07 * x, yaw=14)}
    p.hips, p.chest = (0, -5 * (2 * x - 1), 0), (2, 5 * (2 * x - 1), 0)
    p.head = (0, 0, 18 * A * wave(u, .1))
    p.arm = {'L': Arm(flex=6, out=9, elbow=16), 'R': Arm(**HIP)}
    p.curl['R'] = 34
rest('Wait', 'Shifting weight, one hand on the hip', 6.0, act)


def act(p, u, A):
    p.foot = {'L': Foot(out=.05, yaw=16), 'R': Foot(out=.0, fwd=.12, yaw=2, pitch=8)}
    p.shift = (.05, 0, -.02)
    p.hips, p.chest, p.head = (0, -8, 6), (-4, 9, -10), (0, 6, 12 + 6 * A * wave(u))
    p.arm = {'L': Arm(**HIP), 'R': Arm(flex=2, out=12, elbow=12)}
    p.curl['L'] = 34
rest('Model Pose', 'One hip out, hand on the hip', 4.0, act)


def act(p, u, A):
    p.foot = both(lambda s, k: Foot(out=.16, yaw=20))
    p.shift = (0, 0, -.05)
    p.chest, p.head = (-8, 0, 8), (-7, 0, -14 + 4 * wave(u))
    p.arm = {'R': Arm(flex=30, out=136, elbow=6), 'L': Arm(**HIP)}
    p.curl = {'L': 34, 'R': 74}
rest('Hero Pose', 'One fist to the sky', 4.0, act)


def act(p, u, A):
    p.foot = both(lambda s, k: Foot(out=.05, yaw=12))
    p.shift = (.02 * wave(u), 0, -.02)
    p.chest, p.head = (5, 0, 0), (8 * pulse(u * 4, 2) - 2, 0, 5 * wave(u))
    p.arm = arms(reach(.15, .03, -.02, 'head', (1, .1, -.6), palm=10))
rest('Listen to Music', 'Hands on the headphones', 3.0, act)
