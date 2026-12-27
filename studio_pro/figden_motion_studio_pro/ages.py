# SPDX-License-Identifier: GPL-3.0-or-later
"""One person at any age, from 2 to 95 years: body, skeleton, face, skin and hair colour.

ages.npz holds every character as a toddler, a child, a young adult and an old person. The years between
are blended, so growing up and growing old can be followed year by year.
"""
import json
import os
import numpy as np
from . import cast

PATH = os.path.join(os.path.dirname(__file__), 'ages.npz')
YEARS = 'figden_years'          # on the rig: the chosen age. Missing or 0: as the character was made
SHAPED = 'figden_years_shaped'  # on the rig: the age its meshes and bones have now
LOWEST, HIGHEST = 2, 95
OWN = {'child': 8, 'young': 25, 'old': 74}
PRESETS = (('Toddler', 3), ('Child', 8), ('Teenager', 15), ('Young', 24), ('Adult', 38), ('Midlife', 52), ('Senior', 66), ('Old', 82))
_FILE, _CACHE = {}, {}


def data():
    if not _FILE and os.path.isfile(PATH):
        with np.load(PATH, allow_pickle=False) as z:
            _FILE.update({k: z[k] for k in z.files})
        _FILE['meta'] = json.loads(_FILE['meta'].tobytes().decode())
    return _FILE


def natural(key):
    return OWN[cast.meta()['cast'][key]['age']]


def chosen(rig):
    """The age picked by the user, or 0."""
    return int(rig.get(YEARS, 0))


def shares(years):
    """How much of each stage there is at an age."""
    if years <= 8:
        t = max((years - 3) / 5, -.15)
        return {'toddler': 1 - t, 'child': t}
    if years <= 20:
        t = (years - 8) / 12
        t = t * .6 + .4 * t * t * (3 - 2 * t)          # most growing happens in the teenage years
        return {'child': 1 - t, 'young': t}
    if years <= 30:
        return {'young': 1.0}
    t = ((years - 30) / 45) ** 1.25
    t = min(t, 1.22)
    return {'young': 1 - t, 'old': t}


def total(key, years, part):
    """The change from the character as made to this age, for the body, the bones or a piece of the head."""
    if not years:
        return 0
    if (key, years, part) not in _CACHE:
        if len(_CACHE) > 40:
            _CACHE.clear()
        d, own = data(), cast.meta()['cast'][key]['age']
        out = np.zeros(next(v for k, v in d.items() if k.startswith(f'{key}/') and k.endswith(f'/{part}')).shape, np.float32)
        for stage, share in shares(years).items():
            name = f'{key}/{stage}/{part}'
            if stage != own and name in d and abs(share) > 1e-9:
                out = out + d[name].astype(np.float32) * (share / (1 if part == 'bones' else d['meta']['scale']))
        _CACHE[key, years, part] = out
    return _CACHE[key, years, part]


def measure(key, years, what):
    """what 0: size of the head compared with the character as made. 1: height in metres."""
    info = data()['meta']['cast'][key]['stages']
    if not years:
        return info[cast.meta()['cast'][key]['age']][what]
    return sum(info[stage][what] * share for stage, share in shares(years).items())


def grey(years):
    """How grey the hair is."""
    return float(np.clip((years - 42) / 34, 0, 1)) ** 1.7 if years else 0.0


# -- Skin: photographs of three ages, blended ---------------------------------------------------------
LIKE = {('african', 'male'): ('JABARI', 'middleage_african_male', 'BABU'), ('african', 'female'): ('NIA', 'middleage_african_female', 'BIBI'),
        ('asian', 'male'): ('KENJI', 'middleage_asian_male', 'old_asian_male'), ('asian', 'female'): ('young_asian_female', 'middleage_asian_female', 'old_asian_female'),
        ('european', 'male'): ('MARCO', 'middleage_caucasian_male', 'old_caucasian_male'), ('european', 'female'): ('LENA', 'middleage_caucasian_female', 'old_caucasian_female'),
        ('mixed', 'female'): ('AMINA', 'middleage_asian_female', 'old_asian_female')}


def skins(key, years, photo, photos):
    """(first photograph, second photograph, share of the second)."""
    race, sex, group = photos[photo]
    if not years:
        return photo, photo, 0.0
    sex = cast.meta()['cast'][key]['sex'] if sex == 'child' else sex
    line = list(LIKE.get((race, sex)) or LIKE['european', sex])
    small = photo if photos[photo][1] == 'child' else line[0] if photos[line[0]][1] == sex else photo
    if photos[photo][1] != 'child':
        line[('young', 'middleage', 'old').index(group)] = photo
        small = line[0]
    stops = ((12, small), (19, line[0]), (32, line[0]), (54, line[1]), (76, line[2]))
    for (a, first), (b, second) in zip(stops, stops[1:]):
        if years <= b:
            t = min(max((years - a) / (b - a), 0), 1)
            return (first, first, 0.0) if first == second or t == 0 else (second, second, 0.0) if t == 1 else (first, second, round(t, 3))
    return line[2], line[2], 0.0


def tone(photo):
    """Colours of the body that belong to a photograph, 0..1 as in the picture."""
    if ('tone', photo) not in _CACHE:
        with np.load(cast.PATH, allow_pickle=False) as z:
            person = photo in cast.meta()['cast']
            _CACHE['tone', photo] = z[f'{photo}/tint' if person else f'skin/{photo}'].astype(np.float32) / 255
    return _CACHE['tone', photo]


def match(photo, base):
    """Factor that gives a photograph of somebody else the complexion of this person (linear colour)."""
    if photo == base:
        return np.ones(3, np.float32)
    a, b = (np.median(tone(p), axis=0) ** 2.2 for p in (base, photo))
    return np.clip(a / np.maximum(b, 1e-4), .3, 3).astype(np.float32)
