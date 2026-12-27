# SPDX-License-Identifier: GPL-3.0-or-later
"""Ready-made rigged characters with realistic faces, made by tools/make_characters.py.

Built on MakeHuman's base mesh, skins, eyes and hair, released by their authors as CC0
(public domain). See CREDITS.md.
"""
import json
import os
import bpy
import numpy as np
from mathutils import Matrix, Vector

PATH = os.path.join(os.path.dirname(__file__), 'characters.npz')
PART = 'figden_part'        # hair, eyes and so on: belongs to a character, is not clothing
_META = {}
UNDERWEAR = (.10, .11, .13)
HAIR_TONE = (.03, .022, .018)


def meta():
    if not _META and os.path.isfile(PATH):
        with np.load(PATH, allow_pickle=False) as z:
            _META.update(json.loads(z['meta'].tobytes().decode()))
    return _META


def new_mesh(name, verts, flat, sizes):
    mesh = bpy.data.meshes.new(name)
    ends = np.cumsum(sizes.astype(int))
    faces = [flat[e - n:e].tolist() for e, n in zip(ends, sizes.astype(int))]
    mesh.from_pydata([tuple(v) for v in verts.tolist()], [], faces)
    mesh.polygons.foreach_set('use_smooth', [True] * len(mesh.polygons))
    return mesh


def picture(name):
    """A picture from the faces folder. It is stored in the .blend, so the file travels complete."""
    path = os.path.join(os.path.dirname(__file__), 'faces', name)
    image = next((i for i in bpy.data.images if i.get('figden_face') == name and i.has_data), None)
    if image is None:
        image = bpy.data.images.load(path, check_existing=False)
        image.name = 'FIGDEN ' + name
        image['figden_face'] = name
        image.pack()
    return image


def material(name, color, rough=.5, attribute=None, image=None, skin=False, clear=False):
    """attribute: colours painted on the mesh. image: a picture. clear: the picture has holes."""
    mat = bpy.data.materials.new(name)
    mat.diffuse_color = (*color, 1)
    if mat.node_tree is None:
        mat.use_nodes = True
    nodes, links = mat.node_tree.nodes, mat.node_tree.links
    bsdf = next((n for n in nodes if n.type == 'BSDF_PRINCIPLED'), None)
    if bsdf is None:
        return mat
    bsdf.inputs['Base Color'].default_value = (*color, 1)
    bsdf.inputs['Roughness'].default_value = rough
    if attribute:
        node = nodes.new('ShaderNodeAttribute')
        node.attribute_name = attribute
        node.location = (-300, 200)
        links.new(node.outputs['Color'], bsdf.inputs['Base Color'])
    if image:
        node = nodes.new('ShaderNodeTexImage')
        node.image = picture(image)
        node.location = (-320, 260)
        links.new(node.outputs['Color'], bsdf.inputs['Base Color'])
        nodes.active = node
        if clear and rough > .2:
            if 'Specular IOR Level' in bsdf.inputs:
                bsdf.inputs['Specular IOR Level'].default_value = .3
        if clear:
            links.new(node.outputs['Alpha'], bsdf.inputs['Alpha'])
    if skin and 'Subsurface Weight' in bsdf.inputs:
        bsdf.inputs['Subsurface Weight'].default_value = .10
        bsdf.inputs['Subsurface Radius'].default_value = (.010, .004, .002)
        bsdf.inputs['Subsurface Scale'].default_value = .5
    return mat


def free_spot(context, half=.55):
    """Next empty place to the right of the characters that are already there.

    `half` is half the width of the newcomer; imported people often stand with arms spread.
    """
    rigs = [o for o in context.scene.objects
            if o.get('figden_character') or o.get('figden_library')]
    return max(o.matrix_world.translation.x + max(o.get('figden_half', 0), .55)
               for o in rigs) + half if rigs else 0.0


def create(context, key):
    """Add one character. Returns (body mesh, rig)."""
    info = meta()['cast'][key]
    label = info['label']
    place = free_spot(context)      # before the newcomer itself is in the scene
    collection = bpy.data.collections.new(label)
    context.scene.collection.children.link(collection)
    with np.load(PATH, allow_pickle=False) as z:
        # Skeleton
        arm = bpy.data.armatures.new(label + ' Rig')
        rig = bpy.data.objects.new(label, arm)
        collection.objects.link(rig)
        bpy.ops.object.select_all(action='DESELECT')
        context.view_layer.objects.active = rig
        rig.select_set(True)
        bpy.ops.object.mode_set(mode='EDIT')
        names, parents = meta()['bones'], meta()['parents']
        for name, roll, row in zip(names, meta()['rolls'], z[key + '/bones']):
            b = arm.edit_bones.new(name)
            b.head, b.tail, b.roll = Vector(row[:3].tolist()), Vector(row[3:].tolist()), roll
        for name, parent in zip(names, parents):
            if parent:
                arm.edit_bones[name].parent = arm.edit_bones[parent]
        arm.edit_bones['Root'].use_deform = False
        bpy.ops.object.mode_set(mode='OBJECT')
        arm.display_type = 'STICK'
        rig['figden_character'] = key
        rig['figden_head'] = info['head']
        rig['figden_person'] = 2        # can be changed with Create a Person

        # Body
        verts = z[key + '/v'].astype(np.float32) / info['scale']
        mesh = new_mesh(label + ' Body', verts, z['faces'], z['sizes'])
        body = bpy.data.objects.new(label + ' Body', mesh)
        collection.objects.link(body)
        body['figden_body'] = 1
        groups = [body.vertex_groups.new(name=n) for n in names]
        for i, b, w in zip(z['wi'].tolist(), z['wb'].tolist(), z['ww'].tolist()):
            groups[b].add([i], w / 255, 'REPLACE')
        skin = info['skin']
        color = (z[key + '/tint'].astype(np.float32) / 255) ** 2.2
        attr = mesh.color_attributes.new('Skin', 'FLOAT_COLOR', 'POINT')
        attr.data.foreach_set('color', np.column_stack([color, np.ones(len(color))]).astype(np.float32).ravel())
        plain = tuple(c ** 2.2 for c in skin)
        mesh.materials.append(material(label + ' Skin', plain, .58, 'Skin', skin=True))
        mesh.materials.append(material(label + ' Underwear', UNDERWEAR, .8))
        mesh.materials.append(material(label + ' Face', plain, .54, image=key.lower() + '_skin.webp', skin=True))
        paint_underwear(z, names, mesh)
        paint_face(z, mesh)
        add_shapes(body, info['shapes'], len(verts), lambda n: (
            z[f'{key}/s/{n}/i'].astype(int), z[f'{key}/s/{n}/d'].astype(np.float32) / 200000))
        attach(body, rig)

        # Eyes, hair, brows, glasses, teeth: all follow the head
        for part in info['parts']:
            t = f"{key}/{part['name']}"
            moves = None
            if f'{t}/s/{info["shapes"][0]}' in z.files:
                moves = {n: z[f'{t}/s/{n}'].astype(np.float32) / 200000 for n in info['shapes']}
            build_part(z, rig, collection, label, part, key, z[t + '/v'].astype(np.float32) / part['scale'], moves, verts)
    for o in face_meshes(rig):          # a friendly resting face
        o.data.shape_keys.key_blocks['Smile'].value = .55
    from . import shaping               # it needs this module, so it is loaded here
    shaping.recolor(rig)
    rig.location.x = place
    context.view_layer.update()
    return body, rig


def slot_of(part):
    """Pieces that can be exchanged between people belong to a slot."""
    if part['kind'] == 'hair' or part['name'] == 'Bands':
        return 'hair'
    return part['kind'] if part['kind'] in ('beard', 'glasses') else ''


def build_part(z, rig, collection, label, part, home, points, moves, skin):
    """One piece of a head. home: the person it was made for; skin: the body it goes on."""
    t = f"{home}/{part['name']}"
    mesh = new_mesh(f"{label} {part['name']}", points, z[t + '/f'], z[t + '/n'])
    rough = {'eyes': .12, 'hair': .48}.get(part['kind'], .5)
    for i, c in enumerate(part['colors']):
        image = part.get('image') or None
        look = HAIR_TONE if part['kind'] == 'hair' and image else c
        mesh.materials.append(material(f"{label} {part['name']} {i + 1}", look, rough,
                                       image=image, clear=bool(image) and part['kind'] != 'mouth'))
    if t + '/uv' in z.files:
        layer = mesh.uv_layers.new(name='UVMap')
        layer.data.foreach_set('uv', (z[t + '/uv'].astype(np.float32) / 65535).ravel())
    mesh.polygons.foreach_set('material_index', z[t + '/m'].astype(np.int32))
    obj = bpy.data.objects.new(mesh.name, mesh)
    collection.objects.link(obj)
    obj[PART], obj['figden_piece'], obj['figden_home'] = part['kind'], part['name'], home
    weight_part(obj, points, skin, z, meta()['bones'], part['kind'])
    if moves:
        add_shapes(obj, list(moves), len(points), lambda n: (np.arange(len(points)), moves[n]))
    attach(obj, rig)
    return obj


def attach(obj, rig):
    obj.parent = rig
    if [g.name for g in obj.vertex_groups] == ['head'] and not obj.data.shape_keys:
        follow_head(obj, rig)
    else:
        obj.modifiers.new('Armature', 'ARMATURE').object = rig


def follow_head(obj, rig):
    """Rigid parts hang on the head bone, so their mesh never has to be calculated again."""
    obj.parent_type, obj.parent_bone = 'BONE', 'head'
    bone = rig.data.bones['head']
    # Undo the bone's rest position; bone children start at its tail.
    rest = bone.matrix_local @ Matrix.Translation((0, bone.length, 0))
    obj.matrix_parent_inverse = rest.inverted()


def weight_part(obj, points, body, z, names, kind):
    """Rigid on the head, except long scarves and hair, which lean on the neck and chest."""
    head = obj.vertex_groups.new(name='head')
    if kind != 'hair':
        head.add(range(len(points)), 1, 'REPLACE')
        return
    is_head = np.zeros(len(body))
    np.add.at(is_head, z['wi'].astype(int), (z['wb'] == names.index('head')) * z['ww'] / 255.0)
    chin = body[is_head > .6][:, 2].min()
    size = body[:, 2].max() - chin
    w = np.clip((points[:, 2] - (chin - size * .22)) / (size * .22), 0, 1)
    chest = obj.vertex_groups.new(name='spine_03')
    for i, x in enumerate(w.tolist()):
        if x > 0:
            head.add([i], x, 'REPLACE')
        if x < 1:
            chest.add([i], 1 - x, 'REPLACE')
    if w.min() >= 1:        # short hair: nothing leans on the chest
        obj.vertex_groups.remove(chest)


def paint_underwear(z, names, mesh):
    """Every character has a permanent vest and shorts, so none is ever undressed."""
    n = len(mesh.vertices)
    weight = np.zeros((n, len(names)), np.float32)
    weight[z['wi'].astype(int), z['wb'].astype(int)] = z['ww'] / 255.0
    best = np.array(names)[weight.argmax(1)]
    co = np.empty(n * 3, np.float32)
    mesh.vertices.foreach_get('co', co)
    height = co.reshape(-1, 3)[:, 2]
    thigh = height[np.char.startswith(best, 'thigh')]
    cut = thigh.min() + np.ptp(thigh) * .70
    arm = height[np.char.startswith(best, 'upperarm')].max()
    neckline = arm - np.ptp(height) * .10      # hidden under any neckline
    on = ((np.char.startswith(best, 'spine') & (height < neckline))
          | np.char.startswith(best, 'pelvis')
          | (np.char.startswith(best, 'thigh') & (height > cut)))
    slots = [int(all(on[i] for i in p.vertices)) for p in mesh.polygons]
    mesh.polygons.foreach_set('material_index', slots)


def paint_face(z, mesh):
    """The head shows a photograph; the rest of the skin has plain painted colours."""
    head = z['head'].astype(int)
    slots = np.empty(len(mesh.polygons), np.int32)
    mesh.polygons.foreach_get('material_index', slots)
    slots[head] = 2
    mesh.polygons.foreach_set('material_index', slots)
    starts = np.empty(len(mesh.polygons), np.int32)
    mesh.polygons.foreach_get('loop_start', starts)
    sizes = z['sizes'].astype(int)[head]
    loops = np.concatenate([np.arange(s, s + n) for s, n in zip(starts[head], sizes)])
    uv = np.full((len(mesh.loops), 2), .5, np.float32)
    uv[loops] = z['uv'].astype(np.float32) / 65535
    uv[loops, 1] = 1 - uv[loops, 1]
    mesh.uv_layers.new(name='Face').data.foreach_set('uv', uv.ravel())


def add_shapes(obj, names, count, read):
    base = np.empty(count * 3, np.float32)
    obj.data.vertices.foreach_get('co', base)
    obj.shape_key_add(name='Basis')
    for n in names:
        idx, d = read(n)
        co = base.reshape(-1, 3).copy()
        co[idx] += d
        key = obj.shape_key_add(name=n, from_mix=False)
        key.data.foreach_set('co', co.ravel())
        key.value = 0


# -- Faces ---------------------------------------------------------------------------------
FACES = (('NEUTRAL', 'Relaxed', {'Smile': .55}), ('HAPPY', 'Happy', {'Smile': 1}),
         ('LAUGH', 'Laughing', {'Smile': 1, 'Mouth Open': .7}), ('SAD', 'Sad', {'Sad': 1}),
         ('SURPRISED', 'Surprised', {'Surprise': 1}), ('SLEEPY', 'Eyes Closed', {'Blink': 1}))


def face_meshes(rig):
    return [o for o in rig.children if o.type == 'MESH' and o.data.shape_keys
            and 'Blink' in o.data.shape_keys.key_blocks]


def set_face(rig, key, frame=None):
    meshes = face_meshes(rig)
    if not meshes:
        raise ValueError('Faces work on the FIGDEN characters from the Characters panel')
    want = {k: v for k, _, v in FACES}[key]
    for o in meshes:
        for k in o.data.shape_keys.key_blocks[1:]:
            k.value = want.get(k.name, 0)
            if frame is not None:
                k.keyframe_insert('value', frame=frame)


def blink_and_talk(rig, start, end, fps, talk):
    """Key natural blinking, and optionally a talking mouth, over a frame range."""
    meshes = face_meshes(rig)
    if not meshes:
        raise ValueError('Faces work on the FIGDEN characters from the Characters panel')
    rng = np.random.default_rng(3)
    blinks, f = [], start + fps
    while f < end - 6:
        blinks.append(round(f))
        f += fps * rng.uniform(1.8, 4.2)
    moves, f = [(start, 0.0)], start + 2
    while f < end - 4:
        moves.append((round(f), float(rng.uniform(.05, .75)) if len(moves) % 7 else 0.0))
        f += max(2, fps * rng.uniform(.07, .15))
    moves.append((end, 0.0))
    for o in meshes:
        keys = o.data.shape_keys.key_blocks
        for b in blinks:
            for df, v in ((-2, 0), (0, 1), (1, 1), (4, 0)):
                keys['Blink'].value = v
                keys['Blink'].keyframe_insert('value', frame=b + df)
        if talk:
            for f, v in moves:
                keys['Mouth Open'].value = v
                keys['Mouth Open'].keyframe_insert('value', frame=f)
    return len(blinks)
