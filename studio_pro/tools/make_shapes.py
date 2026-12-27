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
def pair(plus, minus, a=.8, b=None):
    """The two ends of a slider, each one target."""
    return [(plus, a)], [(minus, a if b is None else b)]


def twin(stem, a=.8, plus='incr', minus='decr'):
    return pair(f'{stem}-{plus}', f'{stem}-{minus}', a)


# id: (label, tab, what +1 does, what -1 does)
SLIDERS = {
    'fullness': ('Fullness', 'FACE', *twin('head/head-fat', 1)),
    'width': ('Width', 'FACE', *twin('head/head-scale-horiz', .7)),
    'height_face': ('Length', 'FACE', *twin('head/head-scale-vert', .6)),
    'depth': ('Depth', 'FACE', *twin('head/head-scale-depth', .6)),
    'square': ('Round / Square', 'FACE', *pair('head/head-square', 'head/head-round', .6)),
    'heart': ('Pear / Heart', 'FACE', *pair('head/head-invertedtriangular', 'head/head-triangular', .6)),
    'oval': ('Diamond / Oval', 'FACE', *pair('head/head-oval', 'head/head-diamond', .6)),
    'age': ('Older', 'FACE', *twin('head/head-age')),
    'forehead': ('Forehead', 'FACE', *twin('forehead/forehead-scale-vert')),
    'temples': ('Temples', 'FACE', *twin('forehead/forehead-temple', .7)),
    'cheeks': ('Cheekbones', 'FACE', *twin('cheek/{}-cheek-bones', .9)),
    'cheek_full': ('Cheek Fullness', 'FACE', *twin('cheek/{}-cheek-volume', .8)),
    'cheek_inner': ('Inner Cheeks', 'FACE', *twin('cheek/{}-cheek-inner', .7)),
    'jaw': ('Jaw', 'FACE', [('chin/chin-bones-incr', .9), ('chin/chin-width-incr', .4)], [('chin/chin-bones-decr', .9), ('chin/chin-width-decr', .4)]),
    'jaw_drop': ('Jaw Angle', 'FACE', *twin('chin/chin-jaw-drop', .7)),
    'chin': ('Chin', 'FACE', *twin('chin/chin-prominent')),
    'chin_height': ('Chin Length', 'FACE', *twin('chin/chin-height', .7)),
    'chin_cleft': ('Chin Cleft', 'FACE', *twin('chin/chin-cleft', .8)),
    'eye_size': ('Size', 'EYES', *twin(E('scale'))),
    'eye_open': ('Opening', 'EYES', [(E('height2-incr'), .8)], [(E('height2-decr'), .7)]),
    'eye_gap': ('Spacing', 'EYES', *pair(E('trans-out'), E('trans-in'), .7)),
    'eye_up': ('Height', 'EYES', *pair(E('trans-up'), E('trans-down'), .6)),
    'eye_tilt': ('Outer Corners', 'EYES', *pair(E('corner2-up'), E('corner2-down'), .9)),
    'eye_inner': ('Inner Corners', 'EYES', *pair(E('corner1-up'), E('corner1-down'), .8)),
    'eye_fold': ('Eyelid Fold', 'EYES', *pair(E('eyefold-up'), E('eyefold-down'), .7)),
    'eye_hood': ('Eyelid Shape', 'EYES', *pair(E('eyefold-convex'), E('eyefold-concave'), .7)),
    'eye_bags': ('Eye Bags', 'EYES', *twin(E('bag'), .7)),
    'brow_height': ('Brow Height', 'EYES', *pair('eyebrows/eyebrows-trans-up', 'eyebrows/eyebrows-trans-down', .9)),
    'brow_tilt': ('Brow Tilt', 'EYES', *pair('eyebrows/eyebrows-angle-up', 'eyebrows/eyebrows-angle-down', .9)),
    'brow_ridge': ('Brow Ridge', 'EYES', *pair('eyebrows/eyebrows-trans-forward', 'eyebrows/eyebrows-trans-backward', .6)),
    'nose_width': ('Width', 'NOSE', *twin('nose/nose-scale-horiz', .9)),
    'nose_length': ('Length', 'NOSE', *twin('nose/nose-scale-vert')),
    'nose_depth': ('Size', 'NOSE', *twin('nose/nose-scale-depth')),
    'nose_bridge': ('Bridge', 'NOSE', *twin('nose/nose-hump')),
    'nose_top': ('Bridge Width', 'NOSE', *twin('nose/nose-width1', .8)),
    'nose_mid': ('Middle Width', 'NOSE', *twin('nose/nose-width2', .8)),
    'nose_curve': ('Curve', 'NOSE', *pair('nose/nose-curve-convex', 'nose/nose-curve-concave', .7)),
    'nose_tip': ('Tip Height', 'NOSE', *pair('nose/nose-point-up', 'nose/nose-point-down', .9)),
    'nose_point': ('Tip Width', 'NOSE', *twin('nose/nose-point-width', .8)),
    'nostrils': ('Nostrils', 'NOSE', *twin('nose/nose-nostrils-width', .8)),
    'nose_flare': ('Flare', 'NOSE', *twin('nose/nose-flaring', .7)),
    'nose_base': ('Base', 'NOSE', *pair('nose/nose-base-up', 'nose/nose-base-down', .7)),
    'mouth_width': ('Width', 'MOUTH', *twin('mouth/mouth-scale-horiz')),
    'mouth_up': ('Height', 'MOUTH', *pair('mouth/mouth-trans-up', 'mouth/mouth-trans-down', .6)),
    'mouth_out': ('Forward', 'MOUTH', *twin('mouth/mouth-scale-depth', .7)),
    'lips': ('Lip Fullness', 'MOUTH', [('mouth/mouth-upperlip-volume-incr', .8), ('mouth/mouth-lowerlip-volume-incr', .8)],
             [('mouth/mouth-upperlip-volume-decr', .8), ('mouth/mouth-lowerlip-volume-decr', .8)]),
    'lip_upper': ('Upper Lip', 'MOUTH', *twin('mouth/mouth-upperlip-height', .7)),
    'lip_lower': ('Lower Lip', 'MOUTH', *twin('mouth/mouth-lowerlip-height', .7)),
    'lip_bow': ("Cupid's Bow", 'MOUTH', *twin('mouth/mouth-cupidsbow', .8)),
    'mouth_corners': ('Corners', 'MOUTH', *pair('mouth/mouth-angles-up', 'mouth/mouth-angles-down', .8)),
    'philtrum': ('Groove above Lip', 'MOUTH', *twin('mouth/mouth-philtrum-volume', .8)),
    'laugh_lines': ('Laugh Lines', 'MOUTH', *pair('mouth/mouth-laugh-lines-in', 'mouth/mouth-laugh-lines-out', .7)),
    'ears': ('Ear Size', 'MORE', *twin('ears/{}-ear-scale', .7)),
    'ear_wing': ('Ears Stand Out', 'MORE', *twin('ears/{}-ear-wing', .7)),
    'ear_lobe': ('Ear Lobes', 'MORE', *twin('ears/{}-ear-lobe', .8)),
    # Nobody is the same on both sides.
    'asym_brow': ('Uneven Brows', 'MORE', *pair('asym/asym-brown-1-r', 'asym/asym-brown-1-l', .8)),
    'asym_eye': ('Uneven Eyes', 'MORE', *pair('asym/asym-eye-1-r', 'asym/asym-eye-1-l', .8)),
    'asym_cheek': ('Uneven Cheeks', 'MORE', *pair('asym/asym-cheek-1-r', 'asym/asym-cheek-1-l', .8)),
    'asym_nose': ('Uneven Nose', 'MORE', *pair('asym/asym-nose-1-r', 'asym/asym-nose-1-l', .8)),
    'asym_mouth': ('Uneven Mouth', 'MORE', *pair('asym/asym-mouth-1-r', 'asym/asym-mouth-1-l', .8)),
    'asym_jaw': ('Uneven Jaw', 'MORE', *pair('asym/asym-jaw-1-r', 'asym/asym-jaw-1-l', .8)),
    'weight': ('Weight', 'BODY', 'maxweight', 'minweight'),
    'muscle': ('Muscle', 'BODY', 'maxmuscle', 'minmuscle'),
    'belly': ('Belly', 'BODY', [('stomach/stomach-pregnant-incr', .75)], [('stomach/stomach-pregnant-decr', .8)]),
    'hips': ('Hips', 'BODY', [('hip/hip-scale-horiz-incr', .8), ('hip/hip-scale-depth-incr', .4)], [('hip/hip-scale-horiz-decr', .8), ('hip/hip-scale-depth-decr', .4)]),
}


def features(sex, age):
    """Whole-face differences, one way only: minus is the exact opposite. Heritage is measured from
    the European face, and 'feminine' from the male one."""
    out = {r: target(f'macrodetails/{r}-{sex}-{age}') - target(f'macrodetails/caucasian-{sex}-{age}') for r in ('african', 'asian')}
    face = lambda s: target(f'macrodetails/universal-{s}-{age}-averagemuscle-averageweight') + sum(
        target(f'macrodetails/{r}-{s}-{age}') for r in ('african', 'asian', 'caucasian')) / 3
    out['feminine'] = face('female') - face('male')
    return out


HEAD_ONLY = W[:, ORDER.index('head')][:, None]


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
    for kind, spec in kinds.items():
        base = base_shape(spec)
        for key, d in features(*kind.split('_')).items():
            d = around_bones(base, d) * HEAD_ONLY
            save(f'{key}+/{kind}/body', d[:N_BODY])
            for n, p in proxies.items():
                save(f'{key}+/{kind}/{n}', fit(p, base + d) - fit(p, base))
    store['meta'] = np.frombuffer(json.dumps(dict(sliders=sliders, scales=scales)).encode(), np.uint8)
    path = os.path.join(OUT, 'shapes.npz')
    np.savez_compressed(path, **store)
    print(os.path.getsize(path) // 1024, 'KB', len(sliders), 'sliders')


if __name__ == '__main__':
    main()
