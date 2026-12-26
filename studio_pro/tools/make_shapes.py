"""Builds shapes.npz: what every slider of Create a Person does to a face or a body.

Uses MakeHuman's CC0 shape targets. Same settings as make_characters.py:
    python tools/make_shapes.py
"""
import json
import os
import numpy as np
from make_characters import CAST, FACES, N_BODY, ORDER, OUT, VS, W, base_shape, both, ends, fit, proxy, target  # noqa: F401

# The targets are small steps; these factors make a full slider clearly visible.
STRENGTH = {'maxweight': 2.5, 'minweight': 1.0, 'maxmuscle': 1.5, 'minmuscle': 1.0}
E = lambda name: f'eyes/{{}}-eye-{name}'
# id: (label, tab, what +1 does, what -1 does)
SLIDERS = {
    'fullness': ('Fullness', 'FACE', [('head/head-fat-incr', 1)], [('head/head-fat-decr', 1)]),
    'width': ('Width', 'FACE', [('head/head-scale-horiz-incr', .7)], [('head/head-scale-horiz-decr', .7)]),
    'age': ('Older', 'FACE', [('head/head-age-incr', .8)], [('head/head-age-decr', .8)]),
    'forehead': ('Forehead', 'FACE', [('forehead/forehead-scale-vert-incr', .8)], [('forehead/forehead-scale-vert-decr', .8)]),
    'cheeks': ('Cheekbones', 'FACE', [('cheek/{}-cheek-bones-incr', .9)], [('cheek/{}-cheek-bones-decr', .9)]),
    'jaw': ('Jaw', 'FACE', [('chin/chin-bones-incr', .9), ('chin/chin-width-incr', .4)], [('chin/chin-bones-decr', .9), ('chin/chin-width-decr', .4)]),
    'chin': ('Chin', 'FACE', [('chin/chin-prominent-incr', .8), ('chin/chin-height-incr', .4)], [('chin/chin-prominent-decr', .8), ('chin/chin-height-decr', .4)]),
    'eye_size': ('Eye Size', 'EYES', [(E('scale-incr'), .8)], [(E('scale-decr'), .8)]),
    'eye_open': ('Eye Opening', 'EYES', [(E('height2-incr'), .8)], [(E('height2-decr'), .7)]),
    'eye_gap': ('Eye Spacing', 'EYES', [(E('trans-out'), .7)], [(E('trans-in'), .7)]),
    'eye_tilt': ('Eye Tilt', 'EYES', [(E('corner2-up'), .9)], [(E('corner2-down'), .9)]),
    'brow_height': ('Brow Height', 'EYES', [('eyebrows/eyebrows-trans-up', .9)], [('eyebrows/eyebrows-trans-down', .9)]),
    'brow_tilt': ('Brow Tilt', 'EYES', [('eyebrows/eyebrows-angle-up', .9)], [('eyebrows/eyebrows-angle-down', .9)]),
    'nose_width': ('Nose Width', 'NOSE', [('nose/nose-scale-horiz-incr', .9)], [('nose/nose-scale-horiz-decr', .9)]),
    'nose_length': ('Nose Length', 'NOSE', [('nose/nose-scale-vert-incr', .8)], [('nose/nose-scale-vert-decr', .8)]),
    'nose_depth': ('Nose Size', 'NOSE', [('nose/nose-scale-depth-incr', .8)], [('nose/nose-scale-depth-decr', .8)]),
    'nose_bridge': ('Nose Bridge', 'NOSE', [('nose/nose-hump-incr', .8)], [('nose/nose-hump-decr', .8)]),
    'nose_tip': ('Nose Tip', 'NOSE', [('nose/nose-point-up', .9)], [('nose/nose-point-down', .9)]),
    'mouth_width': ('Mouth Width', 'NOSE', [('mouth/mouth-scale-horiz-incr', .8)], [('mouth/mouth-scale-horiz-decr', .8)]),
    'lips': ('Lip Fullness', 'NOSE', [('mouth/mouth-upperlip-volume-incr', .8), ('mouth/mouth-lowerlip-volume-incr', .8), ('mouth/mouth-upperlip-height-incr', .4), ('mouth/mouth-lowerlip-height-incr', .4)],
             [('mouth/mouth-upperlip-volume-decr', .8), ('mouth/mouth-lowerlip-volume-decr', .8), ('mouth/mouth-upperlip-height-decr', .5), ('mouth/mouth-lowerlip-height-decr', .5)]),
    'ears': ('Ear Size', 'NOSE', [('ears/{}-ear-scale-incr', .7)], [('ears/{}-ear-scale-decr', .7)]),
    'weight': ('Weight', 'BODY', 'maxweight', 'minweight'),
    'muscle': ('Muscle', 'BODY', 'maxmuscle', 'minmuscle'),
    'belly': ('Belly', 'BODY', [('stomach/stomach-pregnant-incr', .75)], [('stomach/stomach-pregnant-decr', .8)]),
    'hips': ('Hips', 'BODY', [('hip/hip-scale-horiz-incr', .8), ('hip/hip-scale-depth-incr', .4)], [('hip/hip-scale-horiz-decr', .8), ('hip/hip-scale-depth-decr', .4)]),
}


def around_bones(base, d):
    """Take out the part of a change that would move the skeleton: only the flesh around it changes,
    so that motions, hands and clothes keep working."""
    out = d.copy()
    for i, b in enumerate(ORDER):
        w = W[:, i]
        if not w.any():
            continue
        (h0, t0), (h1, t1) = ends(base, b), ends(base + d, b)
        axis = t0 - h0
        u = np.clip((base - h0) @ axis / max(axis @ axis, 1e-12), 0, 1)[:, None]
        out -= w[:, None] * ((h1 - h0) * (1 - u) + (t1 - t0) * u)
    feet = W[:, [i for i, b in enumerate(ORDER) if b.startswith(('foot', 'ball'))]].sum(1)
    out[:, 2] *= 1 - feet           # soles stay on the floor
    return out


def main():
    store, names = {}, sorted({'eyes_high-poly', 'teeth_teeth_base', 'tongue_tongue01', 'eyelashes_eyelashes01', 'eyelashes_eyelashes02',
                               *('eyebrows_' + s['brow'][0] for s in CAST.values())})
    proxies = {n: proxy(n) for n in names}
    scales = {}

    def save(name, d):
        idx = np.nonzero(np.abs(d).max(1) > 4e-5)[0]
        top = max(np.abs(d).max(), 1e-6)
        scales[name] = float(top / 32000)
        store[name + '/i'], store[name + '/d'] = idx.astype(np.uint16), np.round(d[idx] / scales[name]).astype(np.int16)

    kinds = {}
    for spec in CAST.values():
        kinds.setdefault(f"{spec['sex']}_{spec['age']}", spec)
    sliders = []
    for key, (label, tab, plus, minus) in SLIDERS.items():
        whole = tab == 'BODY'
        sliders.append(dict(id=key, label=label, tab=tab, whole=whole))
        for sign, what in (('+', plus), ('-', minus)):
            for kind in kinds if whole else ('any',):
                base = base_shape(kinds[kind]) if whole else VS
                if isinstance(what, str):
                    sex, age = kind.split('_')
                    mid = f'macrodetails/universal-{sex}-{age}-averagemuscle-averageweight'
                    new = mid.replace('averageweight', what) if 'weight' in what else mid.replace('averagemuscle', what)
                    d = (target(new) - target(mid)) * STRENGTH[what]
                else:
                    d = sum((both(p) if '{}' in p else target(p)) * a for p, a in what)
                if whole:
                    d = around_bones(base, d)
                t = f'{key}{sign}/{kind}'
                save(t + '/body', d[:N_BODY])
                for n, p in proxies.items():
                    e = fit(p, base + d) - fit(p, base)
                    if np.abs(e).max() > 4e-5:
                        save(f'{t}/{n}', e)
    store['meta'] = np.frombuffer(json.dumps(dict(sliders=sliders, scales=scales)).encode(), np.uint8)
    path = os.path.join(OUT, 'shapes.npz')
    np.savez_compressed(path, **store)
    print(os.path.getsize(path) // 1024, 'KB', len(sliders), 'sliders')


if __name__ == '__main__':
    main()
