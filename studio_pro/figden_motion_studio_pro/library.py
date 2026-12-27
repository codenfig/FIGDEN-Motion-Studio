# SPDX-License-Identifier: GPL-3.0-or-later
"""My Characters: turns character packs the user owns into one-click characters.

A pack (ZIP, FBX, GLB, OBJ or BLEND) is unpacked, repaired and stored on the user's own
computer, in Blender's data folder. Nothing from it is ever part of this add-on.
"""
import hashlib
import json
import os
import re
import shutil
import subprocess
import zipfile
import bpy
import numpy as np
from mathutils import Matrix, Vector
from . import rigging, rigmap, scenery

MODELS = ('.fbx', '.glb', '.gltf', '.obj', '.blend', '.dae')
VAGUE = {'model', 'scene', 'source', 'untitled', 'export', 'mesh', 'object', 'final'}
IMAGES = ('.png', '.jpg', '.jpeg', '.tga', '.tif', '.tiff', '.bmp', '.webp')
KINDS = ('meshes', 'armatures', 'materials', 'images', 'actions', 'cameras', 'lights',
         'curves', 'node_groups', 'collections')
MAX_BYTES, MAX_FILES = 4 * 1024 ** 3, 20000


def folder():
    # FIGDEN_LIBRARY lets tests, or users with a second drive, choose the place.
    path = os.environ.get('FIGDEN_LIBRARY') or bpy.utils.user_resource(
        'DATAFILES', path='figden_characters', create=True)
    os.makedirs(path, exist_ok=True)
    return path


def clean(name):
    return re.sub(r'[^\w .-]+', '_', name).strip(' ._') or 'Character'


def packs():
    """{pack: [character names]} of everything in the library."""
    out = {}
    root = folder()
    for pack in sorted(os.listdir(root)):
        index = os.path.join(root, pack, 'index.json')
        if os.path.isfile(index):
            try:
                with open(index, encoding='utf-8') as f:
                    out[pack] = [str(n) for n in json.load(f)['characters']]
            except (OSError, ValueError, KeyError, TypeError):
                continue
    return out


def details(pack):
    """What is known about a pack: its props, where it came from and its licence."""
    try:
        with open(os.path.join(folder(), pack, 'index.json'), encoding='utf-8') as f:
            info = json.load(f)
        return info if isinstance(info, dict) else {}
    except (OSError, ValueError):
        return {}


def set_credit(pack, author, link, licence):
    if pack not in packs():
        raise ValueError('That pack is not in the library')
    info = details(pack)
    info['credit'] = {'author': author.strip(), 'link': link.strip(), 'licence': licence.strip()}
    with open(os.path.join(folder(), pack, 'index.json'), 'w', encoding='utf-8') as f:
        json.dump(info, f)


def fingerprint(path):
    h = hashlib.sha256()
    with open(path, 'rb') as f:
        for block in iter(lambda: f.read(1 << 20), b''):
            h.update(block)
    return h.hexdigest()


def picture_path(pack, name):
    return os.path.join(folder(), pack, name + '.png')


# -- Reading a pack ------------------------------------------------------------------------
def unpack(path, target, depth=0, budget=None):
    """Extract a ZIP, and ZIPs inside it, without letting it write anywhere else."""
    budget = budget if budget is not None else [MAX_BYTES, MAX_FILES]
    root = os.path.realpath(target)
    os.makedirs(root, exist_ok=True)
    with zipfile.ZipFile(path) as z:
        for info in z.infolist():
            if info.is_dir() or not info.filename.lower().endswith(
                    MODELS + IMAGES + ('.zip', '.rar', '.bin', '.mtl')):
                continue
            budget[0] -= info.file_size
            budget[1] -= 1
            if min(budget) < 0:
                raise ValueError('That pack is too large to unpack safely')
            place = os.path.realpath(os.path.join(root, info.filename))
            if not place.startswith(root + os.sep):
                raise ValueError('That ZIP tries to write outside its own folder, so it was not opened')
            os.makedirs(os.path.dirname(place), exist_ok=True)
            with z.open(info) as src, open(place, 'wb') as dst:
                shutil.copyfileobj(src, dst)
            if place.lower().endswith('.zip') and depth < 3:
                unpack(place, place[:-4] + '_files', depth + 1, budget)
                os.remove(place)
            elif place.lower().endswith('.rar'):
                unrar(place, place[:-4] + '_files')
                os.remove(place)


def unrar(path, target):
    """Open a RAR with the system's own archive tool (macOS and Windows 10 or newer have one)."""
    help_text = 'This pack holds a RAR file. Open it yourself first, then choose the model inside'
    tool = shutil.which('bsdtar') or shutil.which('tar')
    try:
        kind = subprocess.run([tool or 'tar', '--version'], capture_output=True, text=True, timeout=20).stdout
        if 'bsdtar' not in kind:
            raise ValueError(help_text)
        listing = subprocess.run([tool, '-tf', path], capture_output=True, text=True, timeout=120)
        names = listing.stdout.splitlines()
        if listing.returncode or not names or len(names) > MAX_FILES:
            raise ValueError(help_text)
        if any(re.match(r'([/\\\\]|[A-Za-z]:)', n) or '..' in re.split(r'[/\\\\]', n) for n in names):
            raise ValueError('That RAR tries to write outside its own folder, so it was not opened')
        os.makedirs(target, exist_ok=True)
        done = subprocess.run([tool, '-xf', path, '-C', target], capture_output=True, timeout=600)
    except (OSError, subprocess.SubprocessError) as exc:
        raise ValueError(help_text) from exc
    if done.returncode:
        raise ValueError(help_text)
    for d, folders, files in os.walk(target):
        for n in folders + files:
            if os.path.islink(os.path.join(d, n)):
                os.remove(os.path.join(d, n))


def find_files(root, endings):
    return sorted(os.path.join(d, f) for d, _, files in os.walk(root) for f in files
                  if f.lower().endswith(endings) and not f.startswith('.'))


def best_files(files):
    """Packs often hold the same character twice, with and without a skeleton: keep the best."""
    best = {}
    for f in files:
        key = os.path.splitext(os.path.basename(f))[0].lower()
        score = ('rig' in os.path.dirname(f).lower(), os.path.getsize(f))
        if key not in best or score > best[key][0]:
            best[key] = score, f
    return [f for _, f in sorted(best.values(), key=lambda x: x[1])]


class Workspace:
    """Everything imported while a pack is processed is removed again from the open file."""
    def __enter__(self):
        self.before = {k: set(getattr(bpy.data, k)) for k in KINDS}
        self.objects = set(bpy.data.objects)
        context = bpy.context
        self.active = context.view_layer.objects.active
        self.selected = list(context.selected_objects)
        s = context.scene       # importers change the frame rate and range
        self.scene = s, [(o, k, getattr(o, k)) for o, k in (
            (s.render, 'fps'), (s.render, 'fps_base'), (s, 'frame_start'), (s, 'frame_end'))]
        return self

    def new_objects(self):
        return [o for o in bpy.data.objects if o not in self.objects]

    def __exit__(self, *_):
        for o in self.new_objects():
            bpy.data.objects.remove(o)
        for k in KINDS:
            fresh = [x for x in getattr(bpy.data, k) if x not in self.before[k]]
            if fresh:
                bpy.data.batch_remove(fresh)
        for owner, key, value in self.scene[1]:
            setattr(owner, key, value)
        bpy.context.view_layer.update()
        for o in bpy.context.view_layer.objects:
            o.select_set(o in self.selected)
        bpy.context.view_layer.objects.active = self.active


def load(path):
    ext = os.path.splitext(path)[1].lower()
    if ext == '.fbx':
        bpy.ops.import_scene.fbx(filepath=path)
    elif ext in ('.glb', '.gltf'):
        bpy.ops.import_scene.gltf(filepath=path)
    elif ext == '.obj':
        bpy.ops.wm.obj_import(filepath=path)
    elif ext == '.dae':
        if 'collada_import' not in dir(bpy.ops.wm):
            raise ValueError('Blender 5 no longer opens DAE files. Convert it in Blender 4.5 first')
        bpy.ops.wm.collada_import(filepath=path)
    else:
        with bpy.data.libraries.load(path) as (source, target):
            target.objects = list(source.objects)
        for o in target.objects:
            if o is not None:
                bpy.context.scene.collection.objects.link(o)


# -- Repairs ----------------------------------------------------------------------------------
def words(text):
    text = os.path.splitext(re.split(r'[\\/]', text)[-1])[0]
    return [w for w in re.split(r'[^a-z0-9]+', re.sub(r'([a-z])([A-Z])', r'\1 \2', text).lower())
            if w and w not in ('basecolor', 'base', 'color', 'colour', 'diffuse', 'albedo', 'col',
                               'mat', 'material', 'tex', 'texture', 'png', 'jpg', '001')]


def pick_image(names, images):
    """The picture whose file name matches any of these names best."""
    best, score = None, 0
    for f in images:
        have = words(f)
        if re.search(r'(normal|rough|metal|spec|gloss|_ao|occlusion|height|emissi|opacity)',
                     os.path.basename(f).lower()):
            continue
        for rank, n in enumerate(names):
            want = words(n)
            if not want or not have:
                continue
            if want == have:
                s = 10 - rank * .1
            else:
                same = len(set(want) & set(have))
                numbers = [w for w in want if w.isdigit()], [w for w in have if w.isdigit()]
                s = 0 if numbers[0] and numbers[1] and numbers[0] != numbers[1] else \
                    4 * same / max(len(want), len(have)) - rank * .1
            if s > score + 1e-6:
                best, score = f, s
    return best


EYE = ('eye', 'olho', 'iris', 'ojo', 'auge')


def repair_textures(meshes, images):
    """Reconnect textures whose stored path does not exist here. Returns how many were fixed."""
    fixed = 0
    usable = images
    for o in meshes:
        if not o.data.materials:
            o.data.materials.append(bpy.data.materials.new(o.name))
        for mat in {m for m in o.data.materials if m}:
            if mat.node_tree is None:
                mat.use_nodes = True
            tree = mat.node_tree
            bsdf = next((n for n in tree.nodes if n.type == 'BSDF_PRINCIPLED'), None)
            if not bsdf:
                continue
            for n in [n for n in tree.nodes if n.type == 'TEX_IMAGE' and n.image]:
                # Bump, gloss and so on: reconnect exact matches, drop the ones that are lost.
                if any(l.to_socket == bsdf.inputs['Base Color'] for l in n.outputs[0].links) or \
                        n.image.packed_file or os.path.isfile(bpy.path.abspath(n.image.filepath)):
                    continue
                stem = re.split(r'[\\/]', n.image.filepath)[-1].lower()
                same = next((f for f in images if os.path.basename(f).lower() == stem), None)
                if same:
                    space = n.image.colorspace_settings.name
                    n.image = bpy.data.images.load(same, check_existing=True)
                    n.image.colorspace_settings.name = space
                else:
                    tree.nodes.remove(n)
            socket = bsdf.inputs['Base Color']
            node = socket.links[0].from_node if socket.links else None
            node = node if node and node.type == 'TEX_IMAGE' else None
            old = node.image if node else None
            if old and (old.packed_file or os.path.isfile(bpy.path.abspath(old.filepath))):
                continue
            names = ([old.filepath, old.name] if old else []) + [mat.name, o.name, o.data.name]
            found = pick_image(names, usable)
            if not found and usable:
                eye = any(e in n.lower() for n in names for e in EYE)
                group = [f for f in usable if any(e in os.path.basename(f).lower() for e in EYE) == eye]
                # Only guess when the choice is obvious.
                found = group[0] if len(group) == 1 else None
                # One set of maps for the whole model: its colour map says so in its name.
                color = [f for f in usable if re.search(r'(albedo|base_?colou?r|diffuse)', os.path.basename(f).lower())]
                if not found and len({os.path.splitext(os.path.basename(f).lower())[0].split('.')[0]
                                      for f in color}) == 1:
                    found = color[0]
            if not found:
                if node:            # a missing picture shows up bright pink: plain grey is better
                    tree.nodes.remove(node)
                    socket.default_value = (.5, .5, .5, 1)
                continue
            if not node:
                node = tree.nodes.new('ShaderNodeTexImage')
                tree.links.new(node.outputs['Color'], socket)
            node.image = bpy.data.images.load(found, check_existing=True)
            fixed += 1
            bsdf.inputs['Roughness'].default_value = max(bsdf.inputs['Roughness'].default_value, .6)
    return fixed


def pose_to_rest(context, rig):
    """Make the pose that is showing now the rest pose, and drop the stored animation.

    Some exporters save a skeleton that faces sideways and correct it with a tiny animation;
    any new motion would undo that correction.
    """
    meshes = [o for o in rigging.child_meshes(rig)]
    if any(o.data.shape_keys for o in meshes):
        return False
    context.view_layer.update()
    rigging.object_mode(context)
    for o in meshes:
        if o.data.users > 1:
            o.data = o.data.copy()
        settings = [(m.name, m.object) for m in o.modifiers if m.type == 'ARMATURE' and m.object == rig]
        if not settings:
            continue
        dg = context.evaluated_depsgraph_get()
        hide = [m for m in o.modifiers if m.type != 'ARMATURE' and m.show_viewport]
        for m in hide:
            m.show_viewport = False
        context.view_layer.update()
        dg = context.evaluated_depsgraph_get()
        shape = o.evaluated_get(dg).to_mesh()
        co = np.empty(len(shape.vertices) * 3, np.float32)
        shape.vertices.foreach_get('co', co)
        o.evaluated_get(dg).to_mesh_clear()
        for m in hide:
            m.show_viewport = True
        if len(co) == len(o.data.vertices) * 3:
            o.data.vertices.foreach_set('co', co)
            if o.data.has_custom_normals:       # they belong to the old pose
                o.data.normals_split_custom_set([(0, 0, 0)] * len(o.data.loops))
            o.data.update()
    rigging.select_only(context, [rig], rig)
    bpy.ops.object.mode_set(mode='POSE')
    bpy.ops.pose.armature_apply(selected=False)
    bpy.ops.object.mode_set(mode='OBJECT')
    if rig.animation_data:
        rig.animation_data_clear()
    for pb in rig.pose.bones:
        pb.matrix_basis.identity()
    return True


def bounds(objects):
    pts = [o.matrix_world @ Vector(c) for o in objects for c in o.bound_box]
    return (Vector([min(p[i] for p in pts) for i in range(3)]),
            Vector([max(p[i] for p in pts) for i in range(3)]))


THINGS = re.compile(
    r'(?<![a-z])(trees?|palms?|houses?|cabins?|huts?|buildings?|cars?|trucks?|chairs?|tables?|sofas?|rocks?|'
    r'plants?|bush(es)?|flowers?|grass|fences?|lamps?|street|road|rooms?|props?|bridges?|boats?|castles?|'
    r'towers?|stages?|furniture|terrain|environment|city|town|village|log|shop|school|bed|couch)(?![a-z])')


def like_a_person(size):
    """Upright, no wider than outstretched arms, and not deep."""
    return size.z > 0 and max(size.x, size.y) < size.z * 1.25 and min(size.x, size.y) < size.z * .55


def is_prop(names, objects):
    """Houses, trees and other things that must not get a human skeleton."""
    rigs = [o for o in objects if o.type == 'ARMATURE']
    if any(not rigmap.missing_slots(rigmap.auto_map(r)) for r in rigs):
        return False        # a human skeleton settles it
    if any(THINGS.search(re.sub(r'[_\W\d]+', ' ', n).lower()) for n in names):
        return True
    if rigs:
        return False
    meshes = [o for o in objects if o.type == 'MESH' and len(o.data.vertices) > 3]
    if not meshes or like_a_person(Vector(b - a for a, b in zip(*bounds(meshes)))):
        return False
    return sum(like_a_person(m.dimensions) for m in meshes) < 2


def prepare_prop(context, label, meshes):
    """One object that stands on the ground, in a believable size."""
    context.view_layer.update()
    for m in meshes:
        world = m.matrix_world.copy()
        if m.data.users > 1:
            m.data = m.data.copy()
        for x in [x for x in m.modifiers if x.type == 'ARMATURE']:
            m.modifiers.remove(x)
        m.parent = None
        m.data.transform(world)
        if world.determinant() < 0:
            m.data.flip_normals()
        m.matrix_world = Matrix.Identity(4)
    main = max(meshes, key=lambda m: len(m.data.vertices))
    if len(meshes) > 1:
        rigging.select_only(context, meshes, main)
        bpy.ops.object.join()
    context.view_layer.update()
    lo, hi = bounds([main])
    height = hi.z - lo.z
    if max(hi - lo) < 1e-9:
        return None
    name = label.lower()
    scale = 1 if .05 < max(hi - lo) < 80 else 1.5 / max(hi - lo)
    for what, tall, least, most, usual in (     # things whose size everybody knows, in metres
            ('fallen|log', False, 1, 8, 3), ('tree|palm', True, 2, 40, 6),
            ('house|cabin|hut|building', True, 2, 40, 4.5), ('city|town|village', False, 20, 2000, 60),
            ('cars?(?![a-z])|truck', False, 2, 9, 4.2)):
        if re.search(what, name):
            now = height if tall else max(hi - lo)
            scale = 1 if least < now < most else usual / max(now, 1e-9)
            break
    middle = Vector(((lo.x + hi.x) / 2, (lo.y + hi.y) / 2, lo.z))
    main.data.transform(Matrix.Scale(scale, 4) @ Matrix.Translation(-middle))
    main.data.update()
    main.name = label
    main[scenery.TAG] = 'MINE'
    context.view_layer.update()
    return [main]


def split_people(objects):
    """[(name, rig or None, [meshes])]: one entry per character in an imported file."""
    rigs = [o for o in objects if o.type == 'ARMATURE']
    meshes = [o for o in objects if o.type == 'MESH' and len(o.data.vertices) > 3]
    out, used = [], set()
    for r in rigs:
        mine = [m for m in meshes if rigging.find_armature(m) == r]
        if mine:
            out.append([max(mine, key=lambda m: len(m.data.vertices)).name if len(rigs) > 1 else r.name, r, mine])
            used.update(mine)
    loose = [m for m in meshes if m not in used and m.dimensions.length > 1e-6]
    if not loose:
        return out
    lo, hi = bounds(loose)
    tall = hi.z - lo.z
    # A person is tall, and not much deeper than wide; anything else is a hat, eyes, a sword...
    people = [m for m in loose if m.dimensions.z > tall * .6 and bounds([m])[0].z < lo.z + tall * .12 and max(m.dimensions.x, m.dimensions.y)
              < m.dimensions.z * 1.6 and min(m.dimensions.x, m.dimensions.y) > m.dimensions.z * .06]
    if len(people) < 2:
        if not out:
            out.append([max(loose, key=lambda m: len(m.data.vertices)).name, None, loose])
        return out
    parts = {p: [p] for p in people}
    for m in loose:
        if m not in parts:
            c = sum(bounds([m]), Vector()) / 2
            home = min(people, key=lambda p: ((sum(bounds([p]), Vector()) / 2) - c).to_2d().length)
            parts[home].append(m)
    return out + [[p.name, None, group] for p, group in parts.items()]


def face_front(context, meshes):
    """Turn an unrigged character standing with its arms along Y to the usual front view."""
    lo, hi = bounds(meshes)
    size = hi - lo
    if size.y > size.x * 1.35:
        turn = Matrix.Rotation(-np.pi / 2, 4, 'Z')
        for m in meshes:
            m.matrix_world = turn @ m.matrix_world
        context.view_layer.update()


def prepare(context, name, rig, meshes):
    """Make one character ready: skeleton, rest pose, position. Returns its objects or None."""
    if rig:
        if rig.animation_data and rig.animation_data.action:
            a, b = rig.animation_data.action.frame_range
            context.scene.frame_set(round(a))
            context.view_layer.update()
            if b - a <= 3:      # a stored pose, not an animation
                pose_to_rest(context, rig)
        if rigmap.missing_slots(rigmap.auto_map(rig)):
            # Its own skeleton lacks something, such as feet: keep the shape, make a new one.
            if any(m.data.shape_keys for m in meshes):
                return None
            for m in meshes:
                world = m.matrix_world.copy()
                for x in [x for x in m.modifiers if x.type == 'ARMATURE']:
                    m.modifiers.remove(x)
                m.vertex_groups.clear()
                m.parent = None
                m.matrix_world = world
            bpy.data.objects.remove(rig)
            rig = None
    if not rig:
        for m in meshes:
            world = m.matrix_world.copy()
            m.parent = None
            m.matrix_world = world
            if m.data.users > 1:
                m.data = m.data.copy()
            m.data.transform(m.matrix_world)
            m.matrix_world = Matrix.Identity(4)
        context.view_layer.update()
        face_front(context, meshes)
        for m in meshes:
            m.data.transform(m.matrix_world)
            m.matrix_world = Matrix.Identity(4)
        lo, hi = bounds(meshes)
        height = hi.z - lo.z
        if height < 1e-6:
            return None
        # Bring centimetre, inch and toy scales to about human size.
        scale = 1 if .4 < height < 3 else 1.75 / height
        middle = Vector(((lo.x + hi.x) / 2, (lo.y + hi.y) / 2, lo.z))
        for m in meshes:
            m.data.transform(Matrix.Scale(scale, 4) @ Matrix.Translation(-middle))
            m.data.update()
        context.view_layer.update()
        body = max(meshes, key=lambda m: len(m.data.vertices))
        rig = rigging.create_basic_rig(context, body)
        rigging.attach_meshes(context, rig, meshes)
    # Stand the character on the origin, and give every rig a sensible size.
    context.view_layer.update()
    lo, hi = bounds(meshes)
    height = hi.z - lo.z
    if not .4 < height < 3 and height > 1e-6:
        rig.scale *= 1.75 / height
        context.view_layer.update()
        lo, hi = bounds(meshes)
    root = rig
    while root.parent:
        root = root.parent
    root.location -= Vector(((lo.x + hi.x) / 2, (lo.y + hi.y) / 2, lo.z))
    rig.name = name
    rig['figden_library'] = True
    rig['figden_half'] = (hi.x - lo.x) / 2
    context.view_layer.update()
    return [rig] + meshes


def portrait(objects, path, whole=False):
    """Small picture for the panel, made in a scene of its own."""
    scene = bpy.data.scenes.new('FIGDEN portrait')
    made = []
    try:
        for o in objects:
            scene.collection.objects.link(o)
        lo, hi = bounds([o for o in objects if o.type == 'MESH'])
        size = hi - lo
        cam_data = bpy.data.cameras.new('FIGDEN')
        cam = bpy.data.objects.new('FIGDEN', cam_data)
        sun_data = bpy.data.lights.new('FIGDEN', 'SUN')
        sun = bpy.data.objects.new('FIGDEN', sun_data)
        made += [cam, sun]
        for o in made:
            scene.collection.objects.link(o)
        aim = Vector(((lo.x + hi.x) / 2, (lo.y + hi.y) / 2, lo.z + size.z * .72))
        cam_data.type, cam_data.ortho_scale = 'ORTHO', size.z * .66
        if whole:
            aim.z, cam_data.ortho_scale = (lo.z + hi.z) / 2, max(size) * 1.2
            size.z = max(size)
        cam.location = aim + Vector((1.0, -5, .5)) * size.z
        cam.rotation_euler = (aim - cam.location).to_track_quat('-Z', 'Y').to_euler()
        cam_data.clip_end = size.z * 20
        sun_data.energy, sun_data.angle, sun.rotation_euler = 2.4, .5, (.8, .1, .4)
        world = bpy.data.worlds.new('FIGDEN')
        world.use_nodes = True
        world.node_tree.nodes['Background'].inputs[0].default_value = (.75, .77, .82, 1)
        scene.world, scene.camera = world, cam
        r = scene.render
        r.engine = 'CYCLES'
        scene.cycles.samples, scene.cycles.device, scene.cycles.max_bounces = 16, 'CPU', 2
        r.resolution_x = r.resolution_y = 128
        r.resolution_percentage = 100
        r.film_transparent = True
        r.image_settings.file_format, r.image_settings.color_mode = 'PNG', 'RGBA'
        scene.view_settings.view_transform = 'Standard'
        r.filepath = path
        bpy.ops.render.render(write_still=True, scene=scene.name)
    except (RuntimeError, TypeError, AttributeError):
        pass                    # a missing picture is no reason to lose the character
    finally:
        world = scene.world
        for o in made:
            data = o.data
            bpy.data.objects.remove(o)
            bpy.data.batch_remove([data])
        bpy.data.scenes.remove(scene)
        if world:
            bpy.data.worlds.remove(world)


# -- Building the library ---------------------------------------------------------------------------
def add_pack(context, path, progress=lambda done, total: None):
    """Process a pack. Returns (pack name, what was added, [files that did not work])."""
    title = clean(re.sub(r'^[0-9a-f]{8}-', '', os.path.splitext(os.path.basename(path))[0]))
    home = os.path.join(folder(), title)
    work = home + '_unpacking'
    shutil.rmtree(work, ignore_errors=True)
    names, failed, props = [], [], []
    mark = fingerprint(path)
    for other in packs():
        if other != title and details(other).get('mark') == mark:
            raise ValueError(f'"{title}" is the same file as "{other}", which is already here')
    frame = context.scene.frame_current
    try:
        if path.lower().endswith(('.zip', '.rar')):
            try:
                (unpack if path.lower().endswith('.zip') else unrar)(path, work)
            except (zipfile.BadZipFile, NotImplementedError, EOFError) as exc:
                raise ValueError('That ZIP file is damaged or uses an unusual format') from exc
            files, images = best_files(find_files(work, MODELS)), find_files(work, IMAGES)
        elif path.lower().endswith(MODELS):
            files = [path]
            # Look for textures next to the model, but do not search half the disk.
            near = os.path.dirname(path)
            images = [f for d in {near, os.path.join(near, 'textures'), os.path.join(near, 'Textures'),
                                  os.path.join(os.path.dirname(near), 'textures')} if os.path.isdir(d)
                      for f in (os.path.join(d, n) for n in sorted(os.listdir(d)))
                      if f.lower().endswith(IMAGES)]
        else:
            raise ValueError('Choose a ZIP, RAR, FBX, GLB, OBJ or BLEND file')
        if not files:
            raise ValueError('There are no 3D models in that pack')
        old = details(title).get('credit', {})      # adding it again keeps the notes
        os.makedirs(home, exist_ok=True)
        rigging.object_mode(context)
        for i, f in enumerate(files):
            progress(i, len(files))
            stem = os.path.splitext(os.path.basename(f))[0]
            with Workspace() as space:
                try:
                    load(f)
                    context.view_layer.update()
                    fresh = space.new_objects()
                    thing = is_prop((title, stem), fresh)
                    people = [[stem, None, [o for o in fresh if o.type == 'MESH' and len(o.data.vertices)]]] \
                        if thing else split_people(fresh)
                except Exception as exc:        # one broken file must not stop the rest
                    print(f'FIGDEN: could not read {f}: {exc}')
                    people, thing = [], False
                if len(files) > 1 and len(people) > 1 and all(
                        any(clean(p[0]).lower() == os.path.splitext(os.path.basename(g))[0].lower()
                            for g in files) for p in people):
                    continue            # a group file of characters that also come one by one
                if not people:
                    failed.append(stem)
                for j, (name, rig, meshes) in enumerate(people):
                    progress(i + j / len(people), len(files))
                    label = clean(name if len(people) > 1 else stem)
                    if re.fullmatch(r'[0-9a-fA-F-]{20,}', label) or \
                            len(files) == len(people) == 1 and label.lower() in VAGUE:
                        label = clean(title)        # a serial number says nothing
                    while label in names:
                        label += ' B'
                    try:
                        repair_textures(meshes, images)
                        ready = prepare_prop(context, label if THINGS.search(label.lower()) else title, meshes) \
                            if thing else prepare(context, label, rig, meshes)
                    except Exception as exc:
                        print(f'FIGDEN: could not prepare {label}: {exc}')
                        ready = None
                    if not ready:
                        failed.append(label)
                        continue
                    if thing:
                        props.append(label)
                    for image in {n.image for m in ready if m.type == 'MESH' for mat in m.data.materials if mat and mat.node_tree
                                  for n in mat.node_tree.nodes if n.type == 'TEX_IMAGE' and n.image}:
                        if not image.packed_file:
                            try:
                                image.pack()        # the character file carries its own textures
                            except RuntimeError:
                                pass
                    portrait(ready, os.path.join(home, label + '.png'), whole=thing)
                    bpy.data.libraries.write(os.path.join(home, label + '.blend'), set(ready),
                                             fake_user=False, compress=True)
                    names.append(label)
        if not names:
            raise ValueError('No characters or props that can be used were found in that pack')
        with open(os.path.join(home, 'index.json'), 'w', encoding='utf-8') as out:
            json.dump({'characters': names, 'props': props, 'source': os.path.basename(path),
                       'mark': mark, 'credit': old}, out)
    except Exception:
        if not os.path.isfile(os.path.join(home, 'index.json')):
            shutil.rmtree(home, ignore_errors=True)
        raise
    finally:
        shutil.rmtree(work, ignore_errors=True)
        context.scene.frame_set(frame)
    return title, names, failed


def remove_pack(pack):
    """Forget a pack. Only its folder inside the library is deleted, never the original file."""
    home = os.path.realpath(os.path.join(folder(), pack))
    if pack not in packs() or os.path.dirname(home) != os.path.realpath(folder()):
        raise ValueError('That pack is not in the library')
    shutil.rmtree(home, ignore_errors=True)


def add_character(context, pack, name, place=None):
    """Bring a character from the library into the scene. Returns its rig.

    `place` is called with half its width and gives its position along X.
    """
    if name not in packs().get(pack, ()):
        raise ValueError('That character is not in the library any more')
    path = os.path.join(folder(), pack, name + '.blend')
    if not os.path.isfile(path):
        raise ValueError('The file of that character is missing. Add its pack again')
    with bpy.data.libraries.load(path) as (source, target):
        target.objects = list(source.objects)
    objects = [o for o in target.objects if o is not None]
    if not any(o.type == 'ARMATURE' for o in objects):
        return add_prop(context, objects[0])
    rig = next(o for o in objects if o.type == 'ARMATURE')
    x = place(rig.get('figden_half', .55)) if place else 0
    collection = bpy.data.collections.new(name)
    context.scene.collection.children.link(collection)
    for o in objects:
        collection.objects.link(o)
    root = rig
    while root.parent:
        root = root.parent
    root.location.x += x
    context.view_layer.update()
    return rig


def add_prop(context, obj):
    """Stand a house or a tree behind the cast, beside the scenery that is already there."""
    context.scene.collection.objects.link(obj)
    context.view_layer.update()
    lo, hi = bounds([obj])
    obj.location = scenery.free_x(context, hi.x - lo.x + .3) - (lo.x + hi.x) / 2, 1.5 + (hi.y - lo.y) / 2, 0
    obj['figden_backdrop'] = True
    context.view_layer.update()
    return obj
