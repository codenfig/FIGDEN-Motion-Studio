# SPDX-License-Identifier: GPL-3.0-or-later
"""Create a Person: sliders that reshape and recolour a FIGDEN character while you drag them.

Shape changes are added to the resting mesh and to every facial expression, so nothing else has to
know about them. The skeleton stays as it is; only the flesh around the bones changes.
"""
import json
import os
import bpy
import numpy as np
from bpy.props import EnumProperty, FloatProperty, FloatVectorProperty, IntProperty
from bpy.types import PropertyGroup
from mathutils.kdtree import KDTree
from . import ages, cast, limbs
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
        ('eyes_grey', 'Grey', ''), ('CUSTOM', 'My Color', ''))
HAIR = {'BLACK': ('Black', (.012, .010, .009)), 'DARK': ('Dark Brown', (.045, .022, .013)),
        'BROWN': ('Brown', (.115, .055, .028)), 'AUBURN': ('Auburn', (.24, .055, .022)),
        'GINGER': ('Ginger', (.42, .13, .035)), 'BLONDE': ('Blonde', (.58, .37, .16)),
        'SILVER': ('Silver', (.55, .54, .53)), 'WHITE': ('White', (.86, .85, .83))}
HAIR_ITEMS = [('ORIGINAL', 'Original', ''), *((k, v[0], '') for k, v in HAIR.items()), ('CUSTOM', 'My Color', '')]


# -- What can be exchanged between people ------------------------------------------------------
STYLES = {'Long': 'Long and Straight', 'Waves': 'Long and Loose', 'Fringe': 'Bob with Fringe', 'Bob': 'Angled Bob',
          'Side': 'Side-Swept Bob', 'Braid': 'Side Braid', 'Crop': 'Short and Textured', 'Slick': 'Combed Back',
          'Sweep': 'Side Parting'}
OWN_HAIR = {'ZURI': 'Natural Curls', 'KITO': 'Short Curls', 'IMANI': 'Two Puffs', 'NIA': 'High Ponytail', 'BIBI': 'Bun',
            'LENA': 'Straight Bob', 'MARCO': 'Quiff', 'KENJI': 'Swept Back', 'TOBI': 'Tousled', 'AMINA': 'Headscarf'}
HAIR_STYLES = [('ORIGINAL', 'Original', ''), ('BALD', 'No Hair', ''), ('BUZZ', 'Close Shave', ''),
               *((k, v, '') for k, v in OWN_HAIR.items()), *((k, v, '') for k, v in STYLES.items())]
BEARDS = (('ORIGINAL', 'Original', ''), ('NONE', 'None', ''), ('STUBBLE', 'Stubble', ''), ('MOUSTACHE', 'Moustache', ''),
          ('BABU', 'Short Beard', ''), ('JABARI', 'Full Beard', ''))
GLASSES = (('ORIGINAL', 'Original', ''), ('NONE', 'None', ''), ('Square', 'Square', ''), ('Gold', 'Round Gold', ''),
           ('KITO', 'Round Blue', ''), ('BABU', 'Round Brown', ''), ('BIBI', 'Round Red', ''))
MOUSTACHE_ONLY = 2600 * 5       # Babu's first strands are his moustache
PAINT = {'STUBBLE': (.34, .10), 'MOUSTACHE': (0, .55), 'BABU': (.30, .50), 'JABARI': (.82, 0)}     # full beard, moustache
CLOSE = {'BUZZ': .88, 'ZURI': .92, 'KITO': .95, 'IMANI': .92, 'Braid': .9, 'Side': .9}       # styles that need a dark scalp below them
# Which photographs suit whom: heritage, sex, age.
PHOTOS = {'JABARI': ('african', 'male', 'young'), 'ZURI': ('african', 'female', 'young'), 'NIA': ('african', 'female', 'young'),
          'AMINA': ('mixed', 'female', 'young'), 'MARCO': ('european', 'male', 'young'), 'LENA': ('european', 'female', 'young'),
          'KENJI': ('asian', 'male', 'young'), 'BABU': ('african', 'male', 'old'), 'BIBI': ('african', 'female', 'old'),
          'TOBI': ('european', 'child', 'young'), 'IMANI': ('african', 'child', 'young'), 'KITO': ('african', 'child', 'young')}
AGES = {'young': 'Young', 'middleage': 'Middle-Aged', 'old': 'Older'}


def photo_items():
    m = cast.meta()
    out = [('ORIGINAL', 'Original', ''), *((k, v['label'], '') for k, v in m.get('cast', {}).items())]
    for name in m.get('skins', ()):
        age, race, sex = name.split('_')
        race = race.replace('caucasian', 'european')
        PHOTOS[name] = race, sex.rstrip('2'), age
        out.append((name, f"{AGES[age]} {race.title()} {'Woman' if sex.startswith('f') else 'Man'}{' 2' if sex[-1] == '2' else ''}", ''))
    return out


PHOTO_ITEMS = photo_items()
LINEAR = ('african', 'asian', 'feminine')       # one-way shapes: minus is the exact opposite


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


def shape_name(info, name, sign):
    whole = _CACHE.setdefault('whole', {s['id']: s['whole'] for s in sliders()})
    kind = f"{info['sex']}_{info['age']}" if name in LINEAR or whole.get(name) else 'any'
    return f'{name}{sign}/{kind}'


def body_change(key, change):
    """change: {slider: [(sign, difference)]}. Returns the displacement of every point of the body."""
    info, m = cast.meta()['cast'][key], matrices(key)[0]
    total = np.zeros((len(m), 3), np.float32)
    for name, signed in change.items():
        for sign, amount in signed:
            total += spread(shape_name(info, name, sign) + '/body', len(m), amount)
    return np.einsum('vij,vj->vi', m, total)


def proxy_change(key, count, proxy, change):
    """The same for eyes, lashes, eyebrows, teeth and tongue, which have stored changes of their own."""
    info, total = cast.meta()['cast'][key], np.zeros((count, 3), np.float32)
    for name, signed in change.items():
        for sign, amount in signed:
            total += spread(f'{shape_name(info, name, sign)}/{proxy}', count, amount)
    return total @ matrices(key)[1].T


def skin_normals(skin):
    """Smooth outward direction at every point of the body."""
    if 'corners' not in _CACHE:
        with np.load(cast.PATH, allow_pickle=False) as z:
            flat, sizes = z['faces'].astype(int), z['sizes'].astype(int)
        first = np.cumsum(sizes) - sizes
        _CACHE['corners'] = np.stack([flat[first], flat[first + 1], flat[first + 2], flat[first + sizes - 1]], 1)
    c = _CACHE['corners']
    f = np.cross(skin[c[:, 2]] - skin[c[:, 0]], skin[c[:, 3]] - skin[c[:, 1]])
    n = np.zeros((len(skin), 3))
    for i in range(4):
        for a in range(3):
            n[:, a] += np.bincount(c[:, i], f[:, a], len(skin))
    return (n / np.maximum(np.linalg.norm(n, axis=1, keepdims=True), 1e-12)).astype(np.float32)


def ties(home, part):
    """For hair, beards and glasses: where they sit on the person they were made for, and which points
    of the skin each of their points follows. All bodies share one layout, so this fits everybody."""
    if (home, part['name']) in _CACHE:
        return _CACHE[home, part['name']]
    with np.load(cast.PATH, allow_pickle=False) as z:
        skin = z[home + '/v'].astype(np.float32) / cast.meta()['cast'][home]['scale']
        points = z[f"{home}/{part['name']}/v"].astype(np.float32) / part['scale']
        flat, ends = z['faces'].astype(int), np.cumsum(z['sizes'].astype(int))
        head = np.unique(np.concatenate([flat[ends[f] - z['sizes'][f]:ends[f]] for f in z['head']]))
    pick = np.nonzero(skin[:, 2] > skin[:, 2].max() - np.ptp(skin[:, 2]) * .24)[0]
    tree = KDTree(len(pick))
    for n, i in enumerate(pick):
        tree.insert(skin[i], n)
    tree.balance()
    if part['kind'] == 'glasses':       # one stiff piece, carried by the nose and temples around it
        ids = np.unique(pick[[f[1] for q in points[::7] for f in tree.find_n(q, 3)]])
        out = dict(points=points, skin=skin, head=head, stiff=ids)
    else:
        strands = len(points) > 20000     # loose strands start on the skin: four points each will do
        n = 4 if strands else 10
        ids, share = np.zeros((len(points), n), int), np.zeros((len(points), n), np.float32)
        for i, q in enumerate(points):
            found = tree.find_n(q, n + 1)
            ids[i] = pick[[f[1] for f in found[:n]]]
            far = found[n][2] + 1e-6
            share[i] = [(1 - f[2] / far) ** 2 / (f[2] + .004) + 1e-6 for f in found[:n]]
        share /= share.sum(1, keepdims=True)
        base = (skin[ids] * share[..., None]).sum(1)
        n = (skin_normals(skin)[ids] * share[..., None]).sum(1)
        n /= np.maximum(np.linalg.norm(n, axis=1, keepdims=True), 1e-6)
        off = points - base
        near = np.clip(1.6 - np.linalg.norm(off, axis=1) / .025, 0, 1)      # only hair lying on the head
        out = dict(points=points, skin=skin, head=head, ids=ids, share=share, base=base,
                   above=(off * n).sum(1), near=near, off=off, strands=strands)
    _CACHE[home, part['name']] = out
    return out


def place(home, part, skin):
    """Where the piece belongs on a person with this skin (all points of the body)."""
    t = ties(home, part)
    size = float(np.sqrt(skin[t['head']].var(0).sum() / t['skin'][t['head']].var(0).sum()))
    if 'stiff' in t:
        a, b = t['skin'][t['stiff']], skin[t['stiff']]
        grow = np.clip(np.sqrt(b.var(0) / a.var(0)), size * .8, size * 1.25)
        return (t['points'] - a.mean(0)) * (grow[0], grow[1], size) + b.mean(0)
    base = np.einsum('ij,ijk->ik', t['share'], skin[t['ids']])
    out = base + t['off'] * size
    if t['strands']:
        return out
    n = np.einsum('ij,ijk->ik', t['share'], skin_normals(skin)[t['ids']])
    n /= np.maximum(np.linalg.norm(n, axis=1, keepdims=True), 1e-6)
    lift = .005 if part['count'] < 1100 else 0      # coarse hair would let the head through between its points
    short = t['above'] * size + lift - ((out - base) * n).sum(1)       # sunk deeper than where it was made
    return out + n * (np.maximum(short, 0) * t['near'])[:, None]


def moved(home, part, before, after):
    """How far the piece moves when the skin changes."""
    t = ties(home, part)
    if t.get('strands'):
        a, b = t['skin'][t['head']], [np.sqrt(s[t['head']].var(0).sum()) for s in (before, after)]
        size = float((b[1] - b[0]) / np.sqrt(a.var(0).sum()))
        return np.einsum('ij,ijk->ik', t['share'], (after - before)[t['ids']]) + t['off'] * size
    return place(home, part, after) - place(home, part, before)


def difference(name, old, new):
    """Steps from the old to the new value of a slider. Plus and minus are different shapes."""
    if name in LINEAR:
        return [('+', new - old)] if abs(new - old) > 1e-6 else []
    out = []
    for sign, a, b in (('+', max(old, 0), max(new, 0)), ('-', max(-old, 0), max(-new, 0))):
        if abs(b - a) > 1e-6:
            out.append((sign, b - a))
    return out


def coords(points):
    co = np.empty(len(points) * 3, np.float32)
    points.foreach_get('co', co)
    return co.reshape(-1, 3)


def push(mesh, d):
    """Move the resting points and every expression by the same amount."""
    for points in [mesh.vertices, *([k.data for k in mesh.shape_keys.key_blocks] if mesh.shape_keys else [])]:
        points.foreach_set('co', (coords(points) + d).astype(np.float32).ravel())
    mesh.update()


def part_info(obj):
    """The description of a piece, wherever it was made."""
    m, name, home = cast.meta(), obj.get('figden_piece'), obj.get('figden_home')
    if name in m['styles'] and m['styles'][name]['home'] == home:
        return m['styles'][name]
    return next((p for p in m['cast'].get(home, {}).get('parts', ()) if p['name'] == name), None)


def members(rig):
    """(key, body, [(object, part description)]) for everything that belongs to the head."""
    body = next((o for o in rig.children if o.get('figden_body')), None)
    return rig['figden_character'], body, [(o, part_info(o)) for o in rig.children if o.get('figden_piece') and part_info(o)]


def supported(rig):
    return bool(rig and rig.get(READY) == 2 and rig.get('figden_character') in cast.meta().get('cast', {}))


def heritage(rig):
    """How far this person's features are from the photographed European face, after mixing."""
    p, info = rig.figden_pro_person, cast.meta()['cast'][rig['figden_character']]
    own = info['roots']
    mix = {'african': p.african, 'asian': p.asian, 'caucasian': p.european}
    total = sum(mix.values())
    share = min(total, 1)
    out = {r: round(share * (mix[r] / total if total else 0) - share * own.get(r, 0), 5) for r in ('african', 'asian')}
    f = p.feminine
    towards = f > 0 if info['sex'] == 'male' else f < 0
    out['feminine'] = round(f * (.8 if towards else .3), 5)
    return out


def reshape(rig):
    """Face and body sliders work on the natural proportions; limbs are stretched again afterwards."""
    have, new = json.loads(rig.get(limbs.STATE, '{}')), limbs.wanted(rig)
    old, years = rig.get(ages.SHAPED, 0), ages.chosen(rig)
    if not have and not new and old == years:
        return reshape_flesh(rig)
    limbs.convert(rig, {})
    done = reshape_flesh(rig)
    if done and old != years:
        limbs.carry(rig, old, years)
        rig[ages.SHAPED] = years
        key = rig['figden_character']
        rig['figden_head'] = cast.meta()['cast'][key]['head'] * ages.measure(key, years, 0) * ages.measure(key, 0, 1) / ages.measure(key, years, 1)
    limbs.convert(rig, new)
    limbs.set_bones(rig)
    return done


def reshape_flesh(rig):
    """Bring all meshes in line with the sliders. Only what changed is calculated."""
    key, body, parts = members(rig)
    if body is None or len(body.data.vertices) != 13380:
        return False
    want = {s['id']: round(getattr(rig.figden_pro_person, s['id']), 5) for s in sliders()} | heritage(rig) | {'years': ages.chosen(rig)}
    note = json.dumps({k: v for k, v in want.items() if v})

    def step(mesh):
        have = json.loads(mesh.get(DONE, '{}'))
        change = {k: difference(k, have.get(k, 0), v) for k, v in want.items() if k != 'years'}
        return {k: v for k, v in change.items() if v}, (have.get('years', 0), want['years'])

    def grow(mesh, part, years):
        """The same person at another age. Expressions keep their proportion to the size of the head."""
        a, b = years
        if a == b:
            return 0
        k = ages.measure(key, b, 0) / ages.measure(key, a, 0)
        if mesh.shape_keys:
            first = coords(mesh.vertices)
            for block in mesh.shape_keys.key_blocks[1:]:
                block.data.foreach_set('co', (first + (coords(block.data) - first) * k).astype(np.float32).ravel())
        return ages.total(key, b, part) - ages.total(key, a, part)
    change, years = step(body.data)
    before = after = None
    if change or years[0] != years[1]:
        before = coords(body.data.vertices)
        d = body_change(key, change) + grow(body.data, 'body', years)
        after = before + d
        push(body.data, d)
        body.data[DONE] = note
    for obj, info in parts:
        mesh = obj.data
        if len(mesh.vertices) < 3 or (len(mesh.vertices) != info['count'] and 'figden_cut' not in obj):
            continue                     # edited by hand: leave it alone
        if info.get('proxy') and info['kind'] != 'hair':
            own, span = step(mesh)
            if own or span[0] != span[1]:
                push(mesh, proxy_change(key, len(mesh.vertices), info['proxy'], own) + grow(mesh, info['name'], span))
                mesh[DONE] = note
        elif after is not None:
            if mesh.shape_keys and years[0] != years[1]:
                grow(mesh, 'body', years)
            d = moved(obj['figden_home'], info, before, after)
            push(mesh, d[:len(mesh.vertices)])
    return True


# -- Exchanging hair, beards and glasses -------------------------------------------------------------
def pieces(key, slot, value):
    """[(home, part description, points to keep)] for one choice."""
    m = cast.meta()
    if value in ('NONE', 'BALD', 'BUZZ', 'STUBBLE'):
        return []
    if value in m['styles']:
        return [(m['styles'][value]['home'], m['styles'][value], None)]
    home, keep_first = key if value == 'ORIGINAL' else value, None
    if value == 'MOUSTACHE':
        home, keep_first = 'BABU', MOUSTACHE_ONLY
    return [(home, p, keep_first) for p in m['cast'][home]['parts'] if cast.slot_of(p) == slot]


def discard(obj):
    mesh = obj.data
    mats = [m for m in mesh.materials if m]
    bpy.data.objects.remove(obj)
    if mesh.users == 0:
        bpy.data.meshes.remove(mesh)
    for m in mats:
        if m.users == 0:
            bpy.data.materials.remove(m)


def beard_of(rig):
    """Boys have no beard."""
    return 'NONE' if 0 < ages.chosen(rig) < 17 else rig.figden_pro_person.beard


def exchange(rig):
    with limbs.natural(rig):
        return exchange_pieces(rig)


def exchange_pieces(rig):
    """Put on the chosen hairstyle, beard and glasses. Returns True if anything changed."""
    p, (key, body, parts) = rig.figden_pro_person, members(rig)
    if body is None or len(body.data.vertices) != 13380:
        return False
    worn = json.loads(rig.get('figden_slots', '{}'))
    want = {'hair': p.hair_style, 'beard': beard_of(rig), 'glasses': p.glasses}
    changed = [s for s, v in want.items() if worn.get(s, 'ORIGINAL') != v]
    if not changed:
        return False
    skin, keys = coords(body.data.vertices), body.data.shape_keys.key_blocks
    collection = body.users_collection[0]
    label = cast.meta()['cast'][key]['label']
    with np.load(cast.PATH, allow_pickle=False) as z:
        for slot in changed:
            for obj, info in parts:
                if cast.slot_of(info) == slot:
                    discard(obj)
            for home, info, first in pieces(key, slot, want[slot]):
                points, moves = place(home, info, skin), None
                if slot == 'beard':
                    t = ties(home, info)
                    moves = {k.name: ((coords(k.data) - skin)[t['ids']] * t['share'][..., None]).sum(1) for k in keys[1:]}
                obj = cast.build_part(z, rig, collection, label, info, home, points, moves, skin)
                if first:
                    trim(obj, first)
                if moves:
                    for k in obj.data.shape_keys.key_blocks[1:]:
                        k.value = keys[k.name].value
                    follow_expressions(body, obj)
    rig['figden_slots'] = json.dumps(want)
    return True


def follow_expressions(body, obj):
    """If the face is already animated, a new beard plays the same animation."""
    have = body.data.shape_keys.animation_data
    if have and have.action:
        ad = obj.data.shape_keys.animation_data_create()
        ad.action = have.action
        if hasattr(ad, 'action_slot') and have.action_slot:
            ad.action_slot = have.action_slot


def trim(obj, first):
    """Keep only the first points (whole strands)."""
    import bmesh
    bm = bmesh.new()
    bm.from_mesh(obj.data)
    bm.verts.ensure_lookup_table()
    bmesh.ops.delete(bm, geom=bm.verts[first:], context='VERTS')
    bm.to_mesh(obj.data)
    bm.free()
    obj['figden_cut'] = first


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
    return next((n for n in mat.node_tree.nodes if n.type in ('TEX_IMAGE', 'ATTRIBUTE') and not n.name.startswith('FIGDEN ')), None)


def set_tone(mat, tone):
    """tone: -1 much lighter, 0 as photographed, 1 much darker."""
    socket, source = base_input(mat), color_source(mat)
    if socket is None or source is None:
        return
    gamma, tint = mixer(mat, 'FIGDEN Tone', 'ShaderNodeGamma'), mixer(mat, 'FIGDEN Tint', 'ShaderNodeMixRGB')
    links = mat.node_tree.links
    aged = mat.node_tree.nodes.get('FIGDEN Age Mix')
    links.new(aged.outputs[0] if aged else source.outputs['Color'], gamma.inputs['Color'])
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


# Make-up: setting -> picture, channel, colour setting (or a fixed colour), strongest effect
MAKEUP = {'eye_shadow': ('makeup', 1, 'shadow_color', .85), 'blush': ('makeup', 2, 'blush_color', .60), 'freckles': ('makeup2', 1, None, .62),
          'mole': ('makeup2', 2, None, .9), 'lipstick': ('makeup', 0, 'lip_color', .82), 'eyeliner': ('makeup2', 0, (.004, .003, .003), .95)}
MAKEUP_COLORS = {'lip_color': (.42, .018, .030), 'shadow_color': (.17, .060, .045), 'blush_color': (.60, .12, .11)}
LOOKS = {'None': {}, 'Natural': dict(lipstick=.35, lip_color=(.42, .12, .10), blush=.35, eyeliner=.35),
         'Day': dict(lipstick=.6, lip_color=(.50, .085, .095), blush=.5, eyeliner=.6, eye_shadow=.4, shadow_color=(.30, .12, .08)),
         'Red Lips': dict(lipstick=1, lip_color=(.46, .008, .012), blush=.3, eyeliner=.9),
         'Evening': dict(lipstick=.9, lip_color=(.20, .010, .030), blush=.5, eyeliner=1, eye_shadow=.9, shadow_color=(.035, .022, .025)),
         'Golden': dict(lipstick=.7, lip_color=(.36, .075, .035), blush=.5, blush_color=(.55, .17, .07), eyeliner=.9, eye_shadow=1, shadow_color=(.62, .33, .07)),
         'Bridal': dict(lipstick=.7, lip_color=(.58, .13, .15), blush=.6, blush_color=(.70, .20, .20), eyeliner=.7, eye_shadow=.6, shadow_color=(.62, .36, .32)),
         'Plum': dict(lipstick=1, lip_color=(.12, .008, .055), blush=.4, eyeliner=1, eye_shadow=.9, shadow_color=(.16, .025, .15)),
         'Ocean': dict(lipstick=.5, lip_color=(.50, .10, .14), eyeliner=1, eye_shadow=1, shadow_color=(.010, .13, .30)),
         'Carnival': dict(lipstick=1, lip_color=(.55, .015, .20), blush=1, blush_color=(.75, .06, .25), eyeliner=1, eye_shadow=1, shadow_color=(.02, .42, .28)),
         'Gothic': dict(lipstick=1, lip_color=(.018, .003, .006), eyeliner=1, eye_shadow=1, shadow_color=(.012, .008, .012))}


def paint_makeup(mat, p):
    """Lipstick and so on, over the photograph and the beard. Nothing is added to a face without make-up."""
    socket = base_input(mat)
    nodes, links = mat.node_tree.nodes, mat.node_tree.links
    if socket is None or not socket.links:
        return
    last = socket.links[0].from_socket
    for name, (file, channel, color, most) in MAKEUP.items():
        amount = getattr(p, name)
        if amount < .001:
            continue
        marks = mixer(mat, f'FIGDEN {file}', 'ShaderNodeTexImage')
        if marks.image is None:
            marks.image = cast.picture(file + '.webp')
            marks.image.colorspace_settings.name = 'Non-Color'
        split = mixer(mat, f'FIGDEN {file} Split', 'ShaderNodeSeparateColor')
        links.new(marks.outputs['Color'], split.inputs[0])
        strength = mixer(mat, f'FIGDEN {name} Amount', 'ShaderNodeMath')
        strength.operation, strength.inputs[1].default_value = 'MULTIPLY', amount * most
        links.new(split.outputs[channel], strength.inputs[0])
        mix = mixer(mat, f'FIGDEN {name}', 'ShaderNodeMixRGB')
        links.new(strength.outputs[0], mix.inputs[0])
        links.new(last, mix.inputs[1])
        if color is None:                       # darker than the skin around it
            mix.blend_type, mix.inputs[2].default_value = 'MULTIPLY', (.34, .19, .13, 1)
        else:
            mix.inputs[2].default_value = (*(getattr(p, color) if isinstance(color, str) else color), 1)
        last = mix.outputs[0]
    links.new(last, socket)


def set_iris(mat, color):
    """My own eye colour. None: as in the picture."""
    socket, source = base_input(mat), color_source(mat)
    if socket is None or source is None:
        return
    links = mat.node_tree.links
    if color is None:
        links.new(source.outputs['Color'], socket)
        return
    ring = mixer(mat, 'FIGDEN Iris', 'ShaderNodeTexImage')
    if ring.image is None:
        ring.image = cast.picture('iris.webp')
        ring.image.colorspace_settings.name = 'Non-Color'
    split = mixer(mat, 'FIGDEN Iris Split', 'ShaderNodeSeparateColor')
    either = mixer(mat, 'FIGDEN Iris Both', 'ShaderNodeMath')
    links.new(ring.outputs['Color'], split.inputs[0])
    links.new(split.outputs[0], either.inputs[0])
    links.new(split.outputs[1], either.inputs[1])
    tint = mixer(mat, 'FIGDEN Tint', 'ShaderNodeMixRGB')
    tint.blend_type, tint.inputs[2].default_value = 'MULTIPLY', (*(c * 2.6 for c in color), 1)
    links.new(either.outputs[0], tint.inputs[0])
    links.new(source.outputs['Color'], tint.inputs[1])
    links.new(tint.outputs[0], socket)


NATURAL = {'MARCO': 'BROWN', 'LENA': 'AUBURN', 'TOBI': 'BROWN', 'BABU': 'SILVER', 'BIBI': 'SILVER'}


def hair_of(rig):
    """(chosen colour or None, colour to use where there is no original)."""
    p = rig.figden_pro_person
    color = None if p.hair == 'ORIGINAL' else tuple(p.hair_color) if p.hair == 'CUSTOM' else HAIR[p.hair][1]
    first, years = HAIR[NATURAL.get(rig['figden_character'], 'BLACK')][1], ages.chosen(rig)
    if years and p.hair not in ('SILVER', 'WHITE'):
        young = color or (HAIR['BLACK'][1] if NATURAL.get(rig['figden_character']) == 'SILVER' else first)
        k = ages.grey(years)
        if k or color or young != first:
            color = tuple(a + (b - a) * k for a, b in zip(young, HAIR['WHITE' if years > 78 else 'SILVER'][1]))
    return color, color or first


def paint_marks(mat, full, moustache, crown, color):
    """Darken the photograph where a beard or very short hair grows."""
    socket = base_input(mat)
    if socket is None:
        return
    nodes, links = mat.node_tree.nodes, mat.node_tree.links
    marks = mixer(mat, 'FIGDEN Marks', 'ShaderNodeTexImage')
    if marks.image is None:
        marks.image = cast.picture('marks.webp')
        marks.image.colorspace_settings.name = 'Non-Color'
    split = mixer(mat, 'FIGDEN Split', 'ShaderNodeSeparateColor')
    links.new(marks.outputs['Color'], split.inputs[0])
    last = nodes['FIGDEN Tint'].outputs[0]
    beard = [mixer(mat, f'FIGDEN Beard {i}', 'ShaderNodeMath') for i in range(2)]
    beard[0].operation, beard[1].operation = 'MULTIPLY', 'MULTIPLY_ADD'
    beard[0].inputs[1].default_value, beard[1].inputs[1].default_value = full, moustache
    links.new(split.outputs[0], beard[0].inputs[0])
    links.new(split.outputs[1], beard[1].inputs[0])
    links.new(beard[0].outputs[0], beard[1].inputs[2])
    scalp = mixer(mat, 'FIGDEN Scalp', 'ShaderNodeMath')
    scalp.operation, scalp.inputs[1].default_value = 'MULTIPLY', crown
    links.new(split.outputs[2], scalp.inputs[0])
    for name, amount in (('FIGDEN Beard Color', beard[1]), ('FIGDEN Scalp Color', scalp)):
        mix = mixer(mat, name, 'ShaderNodeMixRGB')
        links.new(amount.outputs[0], mix.inputs[0])
        links.new(last, mix.inputs[1])
        dark = .30 if 'Scalp' in name else .8        # scalp shows between very short hairs
        mix.inputs[2].default_value = (*(c * dark + .004 for c in color), 1)
        last = mix.outputs[0]
    links.new(last, socket)


def set_photo(rig, body, name):
    """The skin: a photograph on the head and matching colours on the body. With a chosen age it is blended
    from photographs of two ages, both in this person's complexion."""
    key = rig['figden_character']
    name = key if name == 'ORIGINAL' else name
    first, second, share = ages.skins(key, ages.chosen(rig), name, PHOTOS)
    note = name if first == second == name else f'{name}: {first} {second} {share}'
    if body.data.get('figden_photo', key) == note:
        return
    file = lambda n: cast.picture(f'{n.lower()}_skin.webp' if n in cast.meta()['cast'] else f'skin_{n}.webp')
    gain = [ages.match(n, name) for n in (first, second)]
    for slot in body.material_slots:
        node = color_source(slot.material) if slot.material else None
        if node and node.type == 'TEX_IMAGE':
            node.image = file(first)
            if note != name or slot.material.node_tree.nodes.get('FIGDEN Age Mix'):
                other, mix = mixer(slot.material, 'FIGDEN Age Photo', 'ShaderNodeTexImage'), mixer(slot.material, 'FIGDEN Age Mix', 'ShaderNodeMixRGB')
                other.image, mix.inputs[0].default_value = file(second), share
                links = slot.material.node_tree.links
                for i, (photo, g) in enumerate(zip((node, other), gain)):
                    tint = mixer(slot.material, f'FIGDEN Age Tint {i}', 'ShaderNodeMixRGB')
                    tint.blend_type, tint.inputs[0].default_value, tint.inputs[2].default_value = 'MULTIPLY', 1, (*(float(c) for c in g), 1)
                    links.new(photo.outputs['Color'], tint.inputs[1])
                    links.new(tint.outputs[0], mix.inputs[i + 1])
    tint = ages.tone(first) ** 2.2 * gain[0] * (1 - share) + ages.tone(second) ** 2.2 * gain[1] * share
    attr = body.data.color_attributes.get('Skin')
    if attr and len(attr.data) == len(tint):
        attr.data.foreach_set('color', np.column_stack([tint, np.ones(len(tint))]).astype(np.float32).ravel())
    body.data['figden_photo'] = note


def recolor(rig):
    p = rig.figden_pro_person
    key, body, parts = members(rig)
    color, natural = hair_of(rig)
    beard = beard_of(rig)
    beard = key if beard == 'ORIGINAL' else beard
    if body:
        set_photo(rig, body, p.photo)
        for slot in body.material_slots:
            node = color_source(slot.material) if slot.material else None
            if node:
                set_tone(slot.material, p.skin)
                if node.type == 'TEX_IMAGE':
                    paint_marks(slot.material, *PAINT.get(beard, (0, 0)), CLOSE.get(p.hair_style, 0), natural)
                    paint_makeup(slot.material, p)
    for obj, info in parts:
        mats = [s.material for s in obj.material_slots if s.material]
        own = obj['figden_home'] == key and info['name'] not in cast.meta()['styles']
        if info['kind'] == 'hair' and obj['figden_home'] != 'AMINA':
            for m in mats:
                set_hair(m, color if own else natural)
        elif info['kind'] == 'brows':       # eyebrows are a little darker than the hair
            for m in mats:
                set_hair(m, color and tuple(c * .55 for c in color))
        elif info['kind'] == 'beard':
            for m in mats:
                set_hair(m, color if own else natural)
        elif info['kind'] == 'eyes' and mats:
            node = color_source(mats[0])
            name = f"eyes_{cast.meta()['cast'][key]['eye']}" if p.eyes == 'ORIGINAL' else 'eyes_grey' if p.eyes == 'CUSTOM' else p.eyes
            if node and node.image.get('figden_face') != name + '.webp':
                node.image = cast.picture(name + '.webp')
            set_iris(mats[0], tuple(p.eye_color) if p.eyes == 'CUSTOM' else None)


def resize(rig):
    first = rig.get('figden_scale')
    if first is None:
        first = rig['figden_scale'] = list(rig.scale)
    rig.scale = [c * rig.figden_pro_person.height for c in first]


# -- The settings of one person ----------------------------------------------------------------
def on_shape(self, context):
    if not QUIET[0] and supported(self.id_data):
        reshape(self.id_data)


def on_limb(self, context):
    if not QUIET[0] and supported(self.id_data):
        limbs.apply(self.id_data)


def get_years(self):
    return ages.chosen(self.id_data) or (ages.natural(self.id_data['figden_character']) if self.id_data.get('figden_character') else 25)


def set_years(self, value):
    rig = self.id_data
    if supported(rig) and value != ages.chosen(rig):
        rig[ages.YEARS] = int(value)
        if not QUIET[0]:
            reshape(rig)
            exchange(rig)
            recolor(rig)


def on_color(self, context):
    if not QUIET[0] and supported(self.id_data):
        recolor(self.id_data)


def on_piece(self, context):
    rig = self.id_data
    if not QUIET[0] and supported(rig) and exchange(rig):
        recolor(rig)
        tidy(context, rig)


def tidy(context, rig):
    """Hide the part of a new hairstyle that is under a hat."""
    from . import wardrobe
    if any(wardrobe.style_of(o) and wardrobe.style_of(o).kind == 'HAT' for o in wardrobe.garments(rig)):
        body = wardrobe.Body(context, members(rig)[1], rig)
        try:
            wardrobe.tuck_hair(body)
        finally:
            body.free()


def on_height(self, context):
    if not QUIET[0] and supported(self.id_data):
        resize(self.id_data)


class FIGDENPRO_Person(PropertyGroup):
    years: IntProperty(name='Age', description='Years. The same person as a child, an adult or in old age', min=ages.LOWEST, max=ages.HIGHEST,
                       subtype='FACTOR', get=get_years, set=set_years)
    skin: FloatProperty(name='Skin Tone', description='Lighter to the left, darker to the right',
                        min=-1, max=1, subtype='FACTOR', update=on_color)
    photo: EnumProperty(name='Skin', description='Whose skin: the photograph and its colours',
                        items=PHOTO_ITEMS, update=on_color)
    hair_style: EnumProperty(name='Hairstyle', items=HAIR_STYLES, update=on_piece)
    beard: EnumProperty(name='Beard', items=BEARDS, update=on_piece)
    glasses: EnumProperty(name='Glasses', items=GLASSES, update=on_piece)
    african: FloatProperty(name='African Features', min=0, max=1, subtype='FACTOR', update=on_shape)
    asian: FloatProperty(name='Asian Features', min=0, max=1, subtype='FACTOR', update=on_shape)
    european: FloatProperty(name='European Features', min=0, max=1, subtype='FACTOR', update=on_shape)
    feminine: FloatProperty(name='Masculine / Feminine', min=-1, max=1, subtype='FACTOR', update=on_shape)
    number: IntProperty(name='Face Number', min=0, max=2147483647,
                        description='Every number is a different person. Write it down to get the same one again')
    hair: EnumProperty(name='Hair Color', items=HAIR_ITEMS, update=on_color)
    hair_color: FloatVectorProperty(name='My Color', subtype='COLOR', size=3, min=0, max=1,
                                    default=(.30, .02, .10), update=on_color)
    eyes: EnumProperty(name='Eyes', items=EYES, update=on_color)
    eye_color: FloatVectorProperty(name='My Color', subtype='COLOR', size=3, min=0, max=1,
                                   default=(.05, .22, .30), update=on_color)
    lipstick: FloatProperty(name='Lipstick', min=0, max=1, subtype='FACTOR', update=on_color)
    eye_shadow: FloatProperty(name='Eye Shadow', min=0, max=1, subtype='FACTOR', update=on_color)
    blush: FloatProperty(name='Blush', min=0, max=1, subtype='FACTOR', update=on_color)
    eyeliner: FloatProperty(name='Eyeliner', min=0, max=1, subtype='FACTOR', update=on_color)
    freckles: FloatProperty(name='Freckles', min=0, max=1, subtype='FACTOR', update=on_color)
    mole: FloatProperty(name='Beauty Spot', min=0, max=1, subtype='FACTOR', update=on_color)
    lip_color: FloatVectorProperty(name='Lipstick Color', subtype='COLOR', size=3, min=0, max=1,
                                   default=MAKEUP_COLORS['lip_color'], update=on_color)
    shadow_color: FloatVectorProperty(name='Eye Shadow Color', subtype='COLOR', size=3, min=0, max=1,
                                      default=MAKEUP_COLORS['shadow_color'], update=on_color)
    blush_color: FloatVectorProperty(name='Blush Color', subtype='COLOR', size=3, min=0, max=1,
                                     default=MAKEUP_COLORS['blush_color'], update=on_color)
    height: FloatProperty(name='Height', description="1 is this person's natural height", default=1,
                          min=.7, max=1.35, soft_min=.85, soft_max=1.15, update=on_height)


def declare():
    """One property per slider in shapes.npz."""
    for s in sliders():
        FIGDENPRO_Person.__annotations__[s['id']] = FloatProperty(
            name=s['label'], min=-1.5, max=1.5, soft_min=-1, soft_max=1, subtype='FACTOR', update=on_shape)
    for k, (label, _, _) in limbs.SLIDERS.items():
        low = 0 if k == 'claws' else -1.5
        FIGDENPRO_Person.__annotations__[k] = FloatProperty(name=label, min=low, max=1.5, soft_min=max(low, -1), soft_max=1, subtype='FACTOR', update=on_limb)


declare()


CHOICES = {'photo': PHOTO_ITEMS, 'hair_style': HAIR_STYLES, 'beard': BEARDS, 'glasses': GLASSES, 'hair': HAIR_ITEMS, 'eyes': EYES}
NUMBERS = ('skin', 'african', 'asian', 'european', 'feminine', *MAKEUP, *limbs.SLIDERS)
COLORS = {'hair_color': (.30, .02, .10), 'eye_color': (.05, .22, .30), **MAKEUP_COLORS}


def values(rig):
    p = rig.figden_pro_person
    out = {k: round(getattr(p, k), 4) for k in (*(s['id'] for s in sliders()), *NUMBERS) if abs(getattr(p, k)) > 1e-4}
    out.update({k: getattr(p, k) for k in CHOICES})
    out.update(height=round(p.height, 4), number=p.number, years=ages.chosen(rig))
    out.update({k: [round(c, 4) for c in getattr(p, k)] for k in COLORS})
    return out


def set_values(rig, new):
    """Replace all settings at once. Anything not mentioned goes back to normal."""
    p = rig.figden_pro_person
    QUIET[0] = True
    try:
        for k in (*(s['id'] for s in sliders()), *NUMBERS):
            setattr(p, k, float(new.get(k, 0)))
        for k, items in CHOICES.items():
            v = new.get(k, 'ORIGINAL')
            setattr(p, k, v if any(v == i[0] for i in items) else 'ORIGINAL')
        rig[ages.YEARS] = int(new.get('years', 0))
        p.height, p.number = float(new.get('height', 1)), int(new.get('number', 0))
        for k, first in COLORS.items():
            setattr(p, k, new.get(k, first))
    finally:
        QUIET[0] = False
    reshape(rig)
    exchange(rig)
    recolor(rig)
    resize(rig)


# -- Ready-made parts -------------------------------------------------------------------------------
# One click changes one part of the face. The sliders of that part move with it and can be fine-tuned.
PARTS = {
    'FACE': {'Oval': dict(oval=.6, jaw=-.15, height_face=.1), 'Round': dict(fullness=.7, square=-.6, cheek_full=.6, height_face=-.35, jaw=-.1),
             'Square': dict(square=.8, jaw=.55, jaw_drop=.4, chin=.3, height_face=-.1), 'Heart': dict(heart=.8, forehead=.4, chin=-.4, jaw=-.5, cheeks=.3),
             'Long': dict(height_face=.8, width=-.45, fullness=-.2), 'Diamond': dict(oval=-.6, cheeks=.7, temples=-.5, jaw=-.4, chin=-.2),
             'Pear': dict(heart=-.7, jaw=.5, cheek_full=.5, temples=-.3), 'Slim': dict(fullness=-.8, width=-.4, cheek_full=-.6, cheeks=.4),
             'Strong Jaw': dict(jaw=.8, jaw_drop=.6, chin=.6, chin_height=.3), 'Soft Chin': dict(chin=-.6, chin_height=-.35, jaw=-.3, cheek_full=.25)},
    'EYES': {'Almond': dict(eye_tilt=.45, eye_open=-.1, eye_size=.2, eye_inner=-.2), 'Round': dict(eye_open=.7, eye_size=.4, eye_tilt=-.1),
             'Big': dict(eye_size=.9, eye_open=.3), 'Small': dict(eye_size=-.8, eye_open=-.2), 'Narrow': dict(eye_open=-.7, eye_size=.1),
             'Cat Eyes': dict(eye_tilt=.9, eye_inner=-.4, eye_open=-.15, brow_tilt=-.1, eye_size=.3), 'Drooping': dict(eye_tilt=-.7, eye_hood=.4, brow_tilt=.35),
             'Hooded': dict(eye_hood=.8, eye_open=-.25, brow_height=-.4), 'Wide Apart': dict(eye_gap=.8), 'Close Set': dict(eye_gap=-.7),
             'High Brows': dict(brow_height=.8, brow_ridge=-.3), 'Strong Brows': dict(brow_ridge=.8, brow_height=-.5)},
    'NOSE': {'Small': dict(nose_width=-.4, nose_length=-.5, nose_depth=-.5, nostrils=-.4), 'Button': dict(nose_length=-.6, nose_tip=.6, nose_curve=-.3, nose_point=.4, nose_width=-.1),
             'Straight': dict(nose_curve=0, nose_top=-.3, nose_mid=-.4, nose_bridge=.3, nose_width=-.25), 'Broad': dict(nose_width=.8, nostrils=.6, nose_point=.5, nose_bridge=-.4, nose_mid=.4),
             'Slim': dict(nose_width=-.8, nose_mid=-.6, nose_top=-.5, nose_point=-.6, nostrils=-.4), 'Roman': dict(nose_curve=.8, nose_bridge=.6, nose_length=.35, nose_depth=.3),
             'Turned Up': dict(nose_tip=.9, nose_curve=-.6, nose_length=-.3), 'Long': dict(nose_length=.9, nose_tip=-.3), 'Flat': dict(nose_bridge=-.8, nose_depth=-.6, nose_top=.4, nose_width=.3),
             'Big': dict(nose_depth=.8, nose_width=.45, nose_length=.4, nostrils=.3)},
    'MOUTH': {'Full': dict(lips=.8, lip_bow=.2), 'Thin': dict(lips=-.8), 'Wide': dict(mouth_width=.9), 'Small': dict(mouth_width=-.7, lips=.1), "Cupid's Bow": dict(lip_bow=.9, lips=.25, lip_upper=.2),
              'Pouting': dict(lips=.7, mouth_out=.6, mouth_width=-.35), 'Full Lower': dict(lip_lower=.8, lip_upper=-.2), 'Full Upper': dict(lip_upper=.8, lip_lower=-.1),
              'Smiling': dict(mouth_corners=.6, mouth_width=.2), 'Serious': dict(mouth_corners=-.5, lips=-.2)},
    'MORE': {'Small Ears': dict(ears=-.8, ear_wing=-.5), 'Big Ears': dict(ears=.9), 'Ears Out': dict(ear_wing=1.0), 'Long Lobes': dict(ear_lobe=1.0),
             'Uneven': dict(asym_brow=.35, asym_eye=-.3, asym_cheek=.35, asym_nose=.3, asym_mouth=-.35, asym_jaw=.3), 'Even': {}}}


def choose_part(rig, tab, name):
    """Use a ready-made part, or a make-up look. The rest of the face stays as it is."""
    now = values(rig)
    for k in GROUPS.get(tab) or [s['id'] for s in sliders() if s['tab'] == tab]:
        now.pop(k, None)
    most = {'EYES': 1.45, 'NOSE': 1.7, 'MOUTH': 1.5, 'MORE': 1.2}.get(tab, 1)       # small parts need more to be seen
    new = LOOKS[name] if tab == 'MAKEUP' else limbs.SHAPES[name] if tab == 'LIMBS' else {k: float(np.clip(v * most, -1.5, 1.5)) for k, v in PARTS[tab][name].items()}
    set_values(rig, {**now, **new})


# -- New faces without end ------------------------------------------------------------------------
GROUPS = {'MIX': ('african', 'asian', 'european', 'feminine'),
          'LOOK': ('photo', 'skin', 'hair_style', 'hair', 'beard', 'glasses', 'eyes'),
          'MAKEUP': (*MAKEUP, *MAKEUP_COLORS), 'LIMBS': tuple(limbs.SLIDERS)}
ROOTS = (('SAME', 'Same as Character', 'Keep the heritage of the chosen character'), ('ANY', 'Any', 'From anywhere in the world'),
         ('african', 'African', ''), ('asian', 'Asian', ''), ('european', 'European', ''))
# How strongly the finer sliders vary. The rest use 1.
CALM = {'brow_tilt': .5, 'age': .5, 'eye_up': .5, 'eye_inner': .6, 'nose_flare': .7, 'mouth_up': .5, 'mouth_corners': .45, 'laugh_lines': .5,
        'eye_bags': .4, 'chin_cleft': .6, 'depth': .6, 'height_face': .7, 'eye_open': .7, 'eye_gap': .7, 'brow_ridge': .7, 'mouth_out': .6,
        'nose_depth': .7, 'nose_bridge': .7, 'ear_wing': .6, 'nose_base': .6, 'mouth_width': .65, 'cheek_inner': .45, 'lips': .75, 'lip_upper': .7, 'lip_lower': .7, 'fullness': .8,
        'square': .8, 'cheek_full': .8, 'philtrum': .6, 'nose_curve': .7, 'nose_length': .8}
WOMEN = {'african': 'ZURI ZURI NIA NIA KITO BUZZ BIBI Braid IMANI AMINA', 'asian': 'Long Long Fringe Bob Waves Side NIA BIBI Braid',
         'european': 'LENA Long Waves Bob Fringe Side NIA BIBI Braid Braid'}
MEN = {'african': 'BUZZ BUZZ BUZZ KITO KITO BALD ZURI Crop', 'asian': 'KENJI Crop Crop Slick TOBI',
       'european': 'MARCO MARCO Crop Slick KENJI TOBI'}
GIRLS = {'african': 'IMANI IMANI IMANI ZURI NIA KITO', 'asian': 'Fringe Fringe Bob NIA Long', 'european': 'NIA Fringe LENA Long Braid'}
BOYS = {'african': 'KITO KITO BUZZ BUZZ', 'asian': 'Crop TOBI KENJI', 'european': 'TOBI TOBI Crop'}


def invent(key, number, roots='SAME', variety=1.0):
    """The settings of person number so-and-so. The same number always gives the same person."""
    info = cast.meta()['cast'][key]
    rng = np.random.default_rng([int(number), sorted(cast.meta()['cast']).index(key)])
    pick = lambda items: str(items[int(rng.integers(len(items)))])
    age, male = info['age'], info['sex'] == 'male'
    names = {'african': 'african', 'asian': 'asian', 'caucasian': 'european'}
    own = names[max(info['roots'], key=info['roots'].get)]
    main = {'SAME': own, 'ANY': pick(('african', 'asian', 'european'))}.get(roots, roots)
    new = {'number': int(number)}
    # Heritage: mostly one, often with something of another
    mixed = rng.random() < .35
    if main != own or mixed:
        other = pick([r for r in ('african', 'asian', 'european') if r != main])
        part = float(rng.uniform(.1, .4)) if mixed else 0
        new[main], new[other] = 1 - part, part
    new['feminine'] = float(np.clip(rng.normal(0, .22), -.5, .5)) * min(variety, 1.2)
    # Shape
    for s in sliders():
        k = s['id']
        if s['tab'] != 'BODY':
            wide = .37 * CALM.get(k, 1) * variety
            new[k] = float(np.clip(rng.normal(0, wide), -2.2 * wide, 2.2 * wide))
    new['brow_tilt'] = max(new['brow_tilt'], -.08)          # nobody is born angry
    if age != 'old':
        new['eye_bags'], new['laugh_lines'] = -abs(new['eye_bags']), min(new['laugh_lines'], .1)
    if age == 'child':
        new['age'] = -abs(new['age']) * .5
        new['nose_depth'], new['jaw'] = min(new['nose_depth'], 0), min(new['jaw'], .1)
    new['weight'] = float(np.clip(rng.normal(.02, .35), -.7, .9))
    if age != 'child':
        new['muscle'] = float(np.clip(rng.normal(0, .35), -.6, .8))
        new['hips'] = float(rng.uniform(-.3, .4))
    new['height'] = float(np.clip(rng.normal(1, .04), .9, 1.1))
    # Skin
    group = 'child' if age == 'child' else info['sex']
    ages = {'child': ('young',), 'young': ('young', 'young', 'young', 'middleage'), 'old': ('old', 'old', 'middleage')}[age]
    want = pick(ages)
    fits = [k for k, (r, s, a) in PHOTOS.items() if r == main and a == want and (s == group or (group == 'child' and s == 'female'))]
    fits += ['AMINA'] if mixed and group != 'male' and age != 'old' else []
    new['photo'] = pick(sorted(fits)) if fits else 'ORIGINAL'
    new['skin'] = float(np.clip(rng.normal(0, .30), -.7, .7))
    # Hair
    table = (BOYS if male else GIRLS) if age == 'child' else MEN if male else WOMEN
    new['hair_style'] = pick(table[main].split())
    if age == 'old' and new['hair_style'] in ('IMANI', 'Fringe', 'Side', 'KENJI', 'TOBI'):
        new['hair_style'] = 'Slick' if male else 'BIBI'
    colors = {'african': 'BLACK BLACK BLACK DARK', 'asian': 'BLACK BLACK DARK', 'european': 'DARK BROWN BROWN AUBURN GINGER BLONDE BLONDE'}
    new['hair'] = pick('SILVER SILVER WHITE'.split() if age == 'old' else colors[main].split())
    new['beard'], new['glasses'] = 'NONE', 'NONE'
    if male and age != 'child':
        new['beard'] = pick('NONE NONE NONE STUBBLE STUBBLE MOUSTACHE BABU JABARI JABARI'.split())
    if rng.random() < (.45 if age == 'old' else .15):
        new['glasses'] = pick(('Square', 'Square', 'Gold', 'KITO', 'BABU', 'BIBI'))
    new['eyes'] = pick('eyes_darkbrown eyes_darkbrown eyes_brown'.split() if main != 'european' else [e[0] for e in EYES[1:-1]])
    return new


def surprise(rig, number=None, roots='SAME', variety=1.0, only=None):
    """A new person. only: change just one tab and keep the rest."""
    if number is None:
        number = int(np.random.default_rng().integers(1, 2 ** 31 - 1))
    new = {**invent(rig['figden_character'], number, roots, variety), 'years': ages.chosen(rig)}
    if only == 'MAKEUP':
        rng = np.random.default_rng(number)
        new.update(LOOKS[str(rng.choice([k for k in LOOKS if k != 'None']))])
        new.update({'freckles': float(rng.uniform(.3, .9)) if rng.random() < .3 else 0, 'mole': float(rng.random() < .25)})
    if only == 'LIMBS':
        rng = np.random.default_rng(number)
        new.update({k: float(rng.uniform(-.8, .8)) for k in limbs.SLIDERS if k != 'claws'})
    if only:
        group = GROUPS.get(only) or [s['id'] for s in sliders() if s['tab'] == only] + (['height'] if only == 'BODY' else [])
        now = values(rig)
        for k in group:
            now.pop(k, None)
        new = {**now, **{k: v for k, v in new.items() if k in group}, 'number': 0}
    set_values(rig, new)
    return number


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
