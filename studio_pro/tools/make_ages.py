"""Builds ages.npz: every character as a toddler, a child, a young adult and an old person.

    python tools/make_ages.py            (same settings as make_characters.py)
"""
import json
import os
import sys
import numpy as np
from make_characters import CAST, CHILD, GLOW_C, GLOW_F, GLOW_M, MAN, N_BODY, ORDER, OUT, VS, W, WOMAN, add_target, fit, flatten_chest, proxy, stylise, target

GROWN = {'TOBI': 1.80, 'IMANI': 1.66, 'KITO': 1.77, 'BABU': 1.75, 'BIBI': 1.63}
STAGES = ('toddler', 'child', 'young', 'old')
SCALE = 10000


def person(key, spec, stage):
    """The same steps as base_shape and build, at another age."""
    own = spec['age']
    ages = {'toddler': (('child', .52), ('baby', .48)), 'child': (('child', .88), ('baby', .12)), 'young': (('young', 1.0),),
            'old': (('old', spec.get('old', .85)), ('young', 1 - spec.get('old', .85)))}[stage]
    races = spec['race'] if isinstance(spec['race'], tuple) else ((spec['race'], 1.0),)
    v = VS.copy()
    for age, a in ages:
        v = v + target(f"macrodetails/universal-{spec['sex']}-{age}-averagemuscle-averageweight") * a
        for race, r in races:
            v = v + target(f"macrodetails/{race}-{spec['sex']}-{age}") * a * r
    small = stage in ('toddler', 'child')
    glow = GLOW_C if small else GLOW_M if spec['sex'] == 'male' else GLOW_F
    for path, amount in [*glow, *spec['face']]:
        v = add_target(v, path, amount)
    v = flatten_chest(v, .034 if small else .012)
    race = spec['race'] if isinstance(spec['race'], str) else 'caucasian'
    unit = lambda n: target(f'expression/units/{race}/{n}')
    v = v + unit('mouth-corner-puller') * .12
    if spec['sex'] == 'female' or own == 'child':
        v = v + (unit('eyebrows-left-inner-up') + unit('eyebrows-right-inner-up')) * .55
    adult = GROWN.get(key, spec['height'])
    height = spec['height'] if stage == own else {'toddler': .95, 'child': 1.24 if spec['sex'] == 'male' else 1.22, 'young': adult, 'old': adult * .97}[stage]
    body_fn, places = stylise(v, CHILD if small else MAN if spec['sex'] == 'male' else WOMAN)
    final = body_fn(v)
    floor = final[:N_BODY, 2].min()
    size = height / (final[:N_BODY, 2].max() - floor)
    place = lambda p: (np.asarray(p) - [0, 0, floor]) * size
    return place(final), np.array([[*place(a), *place(c)] for a, c in (places[n] for n in ORDER)]), height


def main():
    store, meta = {}, {'stages': STAGES, 'scale': SCALE, 'cast': {}}
    head = W[:N_BODY, ORDER.index('head')] > .9
    for key, spec in CAST.items():
        lash = 'eyelashes02' if spec['sex'] == 'female' and spec['age'] == 'young' else 'eyelashes01'
        parts = {'Eyes': 'eyes_high-poly', 'Lashes': 'eyelashes_' + lash, 'Brows': 'eyebrows_' + spec['brow'][0], 'Teeth': 'teeth_teeth_base', 'Tongue': 'tongue_tongue01'}
        own, bones, tall = person(key, spec, spec['age'])
        measure = lambda v: float(np.sqrt(v[:N_BODY][head].var(0).sum()))
        info = {spec['age']: (1.0, tall)}
        for stage in STAGES:
            if stage == spec['age']:
                continue
            v, b, h = person(key, spec, stage)
            pack = lambda d: np.round(d * SCALE).astype(np.int16)
            store[f'{key}/{stage}/body'] = pack(v[:N_BODY] - own[:N_BODY])
            store[f'{key}/{stage}/bones'] = (b - bones).astype(np.float32)
            for name, source in parts.items():
                p = proxy(source)
                store[f'{key}/{stage}/{name}'] = pack(fit(p, v) - fit(p, own))
            info[stage] = (measure(v) / measure(own), h)
        store[f'{key}/check'] = own[:N_BODY:97].astype(np.float32)
        meta['cast'][key] = dict(own=spec['age'], stages=info)
        print(key, {k: (round(a, 2), round(c, 2)) for k, (a, c) in info.items()})
    store['meta'] = np.frombuffer(json.dumps(meta).encode(), np.uint8)
    path = os.path.join(OUT, 'ages.npz')
    np.savez_compressed(path, **store)
    print(os.path.getsize(path) // 1024, 'KB')


if __name__ == '__main__':
    main()
