"""Create a Person: sliders that reshape and recolour a FIGDEN character while you drag them.

Shape changes are added to the resting mesh and to every facial expression, so nothing else has to
know about them. The skeleton stays as it is; only the flesh around the bones changes.
"""
import json
import os
import bpy
import numpy as np
from bpy.props import EnumProperty, FloatProperty, FloatVectorProperty
from bpy.types import PropertyGroup
from mathutils.kdtree import KDTree
from . import cast
from .library import folder

PATH = os.path.join(os.path.dirname(__file__), 'shapes.npz')
DONE = 'figden_shaped'          # on every mesh: the slider values that are already in it
READY = 'figden_person'         # on the rig: made by a version that supports the sliders
_FILE, _CACHE = {}, {}
QUIET = [False]                 # set while several sliders change at once


def data():
    if not _FILE and os.path.isfile(PATH):
        with np.load(PATH, allow_pickle=False) as z:
            _FILE.update({k: z[k] for k in z.files})
        _FILE['meta'] = json.loads(_FILE['meta'].tobytes().decode())
    return _FILE


def sliders():
    d = data()
    return d['meta']['sliders'] if d else []


EYES = (('ORIGINAL', 'Original', ''), ('eyes_darkbrown', 'Dark Brown', ''), ('eyes_brown', 'Brown', ''),
        ('eyes_brownlight', 'Hazel', ''), ('eyes_green', 'Green', ''), ('eyes_blue', 'Blue', ''),
        ('eyes_grey', 'Grey', ''))
HAIR = {'BLACK': ('Black', (.012, .010, .009)), 'DARK': ('Dark Brown', (.045, .022, .013)),
        'BROWN': ('Brown', (.115, .055, .028)), 'AUBURN': ('Auburn', (.24, .055, .022)),
        'GINGER': ('Ginger', (.42, .13, .035)), 'BLONDE': ('Blonde', (.58, .37, .16)),
        'SILVER': ('Silver', (.55, .54, .53)), 'WHITE': ('White', (.86, .85, .83))}
HAIR_ITEMS = [('ORIGINAL', 'Original', ''), *((k, v[0], '') for k, v in HAIR.items()), ('CUSTOM', 'My Color', '')]


# -- Shape -----------------------------------------------------------------------------------
def spread(name, count, change):
    """Displacement of every point for one stored change, before the character's own proportions."""
    d = data()
    out = np.zeros((count, 3), np.float32)
    if name + '/i' in d:
        out[d[name + '/i'].astype(int)] = d[name + '/d'].astype(np.float32) * d['meta']['scales'][name] * change
    return out


def matrices(key):
    """How this person's proportions turn a change of the base body into one of theirs: 3x3 per point."""
    if ('m', key) not in _CACHE:
        with np.load(cast.PATH, allow_pickle=False) as z:
            m = z[key + '/mat'].astype(np.float32)
            w = np.zeros((len(z[key + '/v']), len(m)), np.float32)
            w[z['wi'].astype(int), z['wb'].astype(int)] = z['ww'] / 255
        w /= np.maximum(w.sum(1, keepdims=True), 1e-6)
        _CACHE['m', key] = np.einsum('vb,bij->vij', w, m), m[cast.meta()['bones'].index('head')]
    return _CACHE['m', key]


def kind_of(info):
    return f"{info['sex']}_{info['age']}"


def body_change(key, change):
    """change: {slider: difference}. Returns the displacement of every point of the body."""
    info, whole = cast.meta()['cast'][key], {s['id']: s['whole'] for s in sliders()}
    m = matrices(key)[0]
    total = np.zeros((len(m), 3), np.float32)
    for name, signed in change.items():
        for sign, amount in signed:
            total += spread(f"{name}{sign}/{kind_of(info) if whole[name] else 'any'}/body", len(m), amount)
    return np.einsum('vij,vj->vi', m, total)


def followers(key, obj, info):
    """For hair, beards and glasses: which points of the skin each of their points moves with."""
    cached = _CACHE.get(('f', key, info['name']))
    if cached is None:
        with np.load(cast.PATH, allow_pickle=False) as z:
            meta = cast.meta()['cast'][key]
            skin = z[key + '/v'].astype(np.float32) / meta['scale']
            points = z[f"{key}/{info['name']}/v"].astype(np.float32) / info['scale']
        low = skin[:, 2].max() - (skin[:, 2].max() - skin[:, 2].min()) * .24
        pick = np.nonzero(skin[:, 2] > low)[0]
        tree = KDTree(len(pick))
        for n, i in enumerate(pick):
            tree.insert(skin[i], n)
        tree.balance()
        ids, share = np.zeros((len(points), 4), int), np.zeros((len(points), 4), np.float32)
        rigid = info.get('rigid', len(points))
        for n, q in enumerate(points[:rigid]):
            found = tree.find_n(q, 4)
            ids[n] = pick[[f[1] for f in found]]
            share[n] = [1 / (f[2] + .002) for f in found]
        share /= np.maximum(share.sum(1, keepdims=True), 1e-9)
        frame = None
        if rigid < len(points):        # glasses move as one piece, with the bridge of the nose and ears
            middle = points[rigid:].mean(0)
            frame = np.unique(pick[[f[1] for q in points[rigid:][::7] for f in tree.find_n(q, 3)]])
            frame = frame, middle
        cached = _CACHE['f', key, info['name']] = ids, share, rigid, frame
    ids, share, rigid, frame = cached
    return ids, share, rigid, frame


def part_change(key, obj, info, change, skin):
    if info.get('proxy'):
        whole, person = {s['id']: s['whole'] for s in sliders()}, cast.meta()['cast'][key]
        count, total = len(obj.data.vertices), None
        for name, signed in change.items():
            for sign, amount in signed:
                t = f"{name}{sign}/{kind_of(person) if whole[name] else 'any'}/{info['proxy']}"
                if t + '/i' in data():
                    total = (0 if total is None else total) + spread(t, count, amount)
        if total is not None:
            return total @ matrices(key)[1].T
        if info['kind'] != 'hair':
            return None
    ids, share, rigid, frame = followers(key, obj, info)
    d = (skin[ids] * share[:, :, None]).sum(1)
    if frame is not None:
        d[rigid:] = skin[frame[0]].mean(0)
    return d.astype(np.float32)


def difference(old, new):
    """Steps from the old to the new value of a slider. Plus and minus are different shapes."""
    out = []
    for sign, a, b in (('+', max(old, 0), max(new, 0)), ('-', max(-old, 0), max(-new, 0))):
        if abs(b - a) > 1e-6:
            out.append((sign, b - a))
    return out


def push(mesh, d):
    """Move the resting points and every expression by the same amount."""
    co = np.empty(len(mesh.vertices) * 3, np.float32)
    flat = d.astype(np.float32).ravel()
    for points in [mesh.vertices, *([k.data for k in mesh.shape_keys.key_blocks] if mesh.shape_keys else [])]:
        points.foreach_get('co', co)
        points.foreach_set('co', co + flat)
    mesh.update()


def members(rig):
    """(object, part description) of the body and everything that belongs to the head."""
    key = rig['figden_character']
    parts = {p['name']: p for p in cast.meta()['cast'][key]['parts']}
    body = next((o for o in rig.children if o.get('figden_body')), None)
    return key, body, [(o, parts[o['figden_piece']]) for o in rig.children
                       if o.get('figden_piece') in parts]


def supported(rig):
    return bool(rig and rig.get(READY) and rig.get('figden_character') in cast.meta().get('cast', {}))


def reshape(rig):
    """Bring all meshes in line with the sliders. Only what changed is calculated."""
    key, body, parts = members(rig)
    if body is None or len(body.data.vertices) != 13380:
        return False
    want = {s['id']: round(getattr(rig.figden_pro_person, s['id']), 5) for s in sliders()}
    skins = {}
    for obj, info in [(body, None), *parts]:
        mesh = obj.data
        if info and len(mesh.vertices) != info['count']:
            continue                     # edited by hand: leave it alone
        have = json.loads(mesh.get(DONE, '{}'))
        change = {k: difference(have.get(k, 0), v) for k, v in want.items()}
        change = {k: v for k, v in change.items() if v}
        if not change:
            continue
        code = json.dumps(change, sort_keys=True)
        if code not in skins:
            skins[code] = body_change(key, change)
        d = skins[code] if info is None else part_change(key, obj, info, change, skins[code])
        if d is not None:
            push(mesh, d)
        mesh[DONE] = json.dumps({k: v for k, v in want.items() if v})
    return True


# -- Colour ----------------------------------------------------------------------------------
def mixer(mat, name, kind):
    node = mat.node_tree.nodes.get(name)
    if node is None:
        node = mat.node_tree.nodes.new(kind)
        node.name = node.label = name
    return node


def base_input(mat):
    bsdf = next((n for n in mat.node_tree.nodes if n.type == 'BSDF_PRINCIPLED'), None)
    return bsdf.inputs['Base Color'] if bsdf else None


def color_source(mat):
    return next((n for n in mat.node_tree.nodes if n.type in ('TEX_IMAGE', 'ATTRIBUTE')), None)


def set_tone(mat, tone):
    """tone: -1 much lighter, 0 as photographed, 1 much darker."""
    socket, source = base_input(mat), color_source(mat)
    if socket is None or source is None:
        return
    gamma, tint = mixer(mat, 'FIGDEN Tone', 'ShaderNodeGamma'), mixer(mat, 'FIGDEN Tint', 'ShaderNodeMixRGB')
    links = mat.node_tree.links
    links.new(source.outputs['Color'], gamma.inputs['Color'])
    links.new(gamma.outputs['Color'], tint.inputs[1])
    links.new(tint.outputs[0], socket)
    tint.blend_type = 'MULTIPLY'
    tint.inputs[0].default_value = abs(tone)
    gamma.inputs['Gamma'].default_value = 1 + (.30 if tone > 0 else .42) * tone
    tint.inputs[2].default_value = (.60, .50, .46, 1) if tone > 0 else (1.0, .97, .93, 1)


def brightness(image):
    """How bright the hair in a picture is, so that a new colour comes out as chosen."""
    if 'figden_light' not in image:
        a = np.empty(image.size[0] * image.size[1] * 4, np.float32)
        image.pixels.foreach_get(a)
        a = a.reshape(-1, 4)[::7]
        a = a[a[:, 3] > .5]
        image['figden_light'] = float(max(np.percentile(a[:, :3] @ (.2126, .7152, .0722), 70), .002)) if len(a) else .1
    return image['figden_light']


def set_hair(mat, color):
    """color: linear RGB, or None for the original."""
    socket, source = base_input(mat), color_source(mat)
    if socket is None:
        return
    if 'figden_original' not in mat:
        mat['figden_original'] = list(mat.diffuse_color)
    first = tuple(mat['figden_original'])
    mat.diffuse_color = first if color is None else (*color, 1)
    if source is None:
        socket.default_value = mat.diffuse_color
        return
    links = mat.node_tree.links
    if color is None:
        links.new(source.outputs['Color'], socket)
        return
    grey, tint = mixer(mat, 'FIGDEN Grey', 'ShaderNodeRGBToBW'), mixer(mat, 'FIGDEN Tint', 'ShaderNodeMixRGB')
    curve = mixer(mat, 'FIGDEN Contrast', 'ShaderNodeMath')
    curve.operation, curve.inputs[1].default_value = 'POWER', .62
    tint.blend_type, tint.inputs[0].default_value = 'MULTIPLY', 1
    links.new(source.outputs['Color'], grey.inputs[0])
    links.new(grey.outputs[0], curve.inputs[0])
    links.new(curve.outputs[0], tint.inputs[1])
    links.new(tint.outputs[0], socket)
    gain = brightness(source.image) ** -.62
    tint.inputs[2].default_value = (*(c * gain for c in color), 1)


def recolor(rig):
    p = rig.figden_pro_person
    key, body, parts = members(rig)
    if body:
        for slot in body.material_slots:
            if slot.material and not slot.material.name.split('.')[0].endswith('Underwear'):
                set_tone(slot.material, p.skin)
    color = None if p.hair == 'ORIGINAL' else tuple(p.hair_color) if p.hair == 'CUSTOM' else HAIR[p.hair][1]
    for obj, info in parts:
        mats = [s.material for s in obj.material_slots if s.material]
        if info['kind'] == 'hair' and key != 'AMINA':
            for m in mats:
                set_hair(m, color)
        elif info['kind'] == 'brows':       # eyebrows are a little darker than the hair
            for m in mats:
                set_hair(m, color and tuple(c * .55 for c in color))
        elif info['name'] == 'Face':
            for m in mats[:info.get('hairs', 0)]:
                set_hair(m, color)
        elif info['kind'] == 'eyes' and mats:
            node = color_source(mats[0])
            name = f"eyes_{cast.meta()['cast'][key]['eye']}" if p.eyes == 'ORIGINAL' else p.eyes
            if node and node.image.get('figden_face') != name + '.webp':
                node.image = cast.picture(name + '.webp')


def resize(rig):
    first = rig.get('figden_scale')
    if first is None:
        first = rig['figden_scale'] = list(rig.scale)
    rig.scale = [c * rig.figden_pro_person.height for c in first]


# -- The settings of one person ----------------------------------------------------------------
def on_shape(self, context):
    if not QUIET[0] and supported(self.id_data):
        reshape(self.id_data)


def on_color(self, context):
    if not QUIET[0] and supported(self.id_data):
        recolor(self.id_data)


def on_height(self, context):
    if not QUIET[0] and supported(self.id_data):
        resize(self.id_data)


class FIGDENPRO_Person(PropertyGroup):
    skin: FloatProperty(name='Skin Tone', description='Lighter to the left, darker to the right',
                        min=-1, max=1, subtype='FACTOR', update=on_color)
    hair: EnumProperty(name='Hair', items=HAIR_ITEMS, update=on_color)
    hair_color: FloatVectorProperty(name='Hair Color', subtype='COLOR', size=3, min=0, max=1,
                                    default=(.30, .02, .10), update=on_color)
    eyes: EnumProperty(name='Eyes', items=EYES, update=on_color)
    height: FloatProperty(name='Height', description="1 is this person's natural height", default=1,
                          min=.7, max=1.35, soft_min=.85, soft_max=1.15, update=on_height)


def declare():
    """One property per slider in shapes.npz."""
    for s in sliders():
        FIGDENPRO_Person.__annotations__[s['id']] = FloatProperty(
            name=s['label'], min=-1.5, max=1.5, soft_min=-1, soft_max=1, subtype='FACTOR', update=on_shape)


declare()


def values(rig):
    p = rig.figden_pro_person
    out = {s['id']: round(getattr(p, s['id']), 4) for s in sliders() if abs(getattr(p, s['id'])) > 1e-4}
    out.update(skin=round(p.skin, 4), hair=p.hair, eyes=p.eyes, height=round(p.height, 4),
               hair_color=[round(c, 4) for c in p.hair_color])
    return out


def set_values(rig, new):
    """Replace all settings at once. Anything not mentioned goes back to normal."""
    p = rig.figden_pro_person
    QUIET[0] = True
    try:
        for s in sliders():
            setattr(p, s['id'], float(new.get(s['id'], 0)))
        p.skin, p.height = float(new.get('skin', 0)), float(new.get('height', 1))
        hair, eyes = new.get('hair', 'ORIGINAL'), new.get('eyes', 'ORIGINAL')
        p.hair = hair if hair in dict((i[0], 1) for i in HAIR_ITEMS) else 'ORIGINAL'
        p.eyes = eyes if eyes in dict((i[0], 1) for i in EYES) else 'ORIGINAL'
        if 'hair_color' in new:
            p.hair_color = new['hair_color']
    finally:
        QUIET[0] = False
    reshape(rig)
    recolor(rig)
    resize(rig)


def surprise(rig, seed=None):
    """A new, believable person: many small changes instead of a few extreme ones."""
    rng = np.random.default_rng(seed)
    info = cast.meta()['cast'][rig['figden_character']]
    new = {}
    for s in sliders():
        if s['tab'] == 'BODY':
            continue
        new[s['id']] = float(np.clip(rng.normal(0, .42), -.95, .95))
    new['age'] = float(np.clip(rng.normal(0, .25), -.5, .6)) if info['age'] == 'young' else 0.0
    new['brow_tilt'] = new['brow_tilt'] * .5
    new['weight'] = float(np.clip(rng.normal(.02, .35), -.7, .9))
    if info['age'] != 'child':
        new['muscle'] = float(np.clip(rng.normal(0, .35), -.6, .8))
        new['hips'] = float(rng.uniform(-.3, .4))
    new['skin'] = float(np.clip(rng.normal(0, .35), -.8, .8))
    new['height'] = float(np.clip(rng.normal(1, .04), .9, 1.1))
    dark = info['skin'][0] < .55
    natural = ['ORIGINAL', 'BLACK', 'DARK', 'BROWN'] if dark else ['ORIGINAL', 'DARK', 'BROWN', 'AUBURN', 'GINGER', 'BLONDE']
    new['hair'] = str(rng.choice(natural)) if info['age'] != 'old' else str(rng.choice(['ORIGINAL', 'SILVER', 'WHITE']))
    new['eyes'] = str(rng.choice(['ORIGINAL', 'eyes_darkbrown', 'eyes_brown'] if dark else [e[0] for e in EYES]))
    set_values(rig, new)


# -- My people -----------------------------------------------------------------------------------
def book():
    return os.path.join(folder(), 'people.json')


def people():
    try:
        with open(book(), encoding='utf-8') as f:
            found = json.load(f)
        return {k: v for k, v in found.items() if isinstance(v, dict) and v.get('base') in cast.meta().get('cast', {})}
    except (OSError, ValueError, AttributeError):
        return {}


def keep(name, entry):
    """entry None removes the person."""
    every = people()
    every.pop(name, None)
    if entry:
        every[name] = entry
    path = book()
    with open(path + '.new', 'w', encoding='utf-8') as f:
        json.dump(every, f, indent=1)
    os.replace(path + '.new', path)
