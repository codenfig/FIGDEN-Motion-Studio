# SPDX-FileCopyrightText: 2026 Michael Baltazar Chambi (FIGDEN)
# SPDX-License-Identifier: GPL-3.0-or-later
"""FIGDEN Motion Studio Pro: rig, dress, animate, retarget and sequence characters."""
bl_info = {
    'name': 'FIGDEN Motion Studio Pro',
    'author': 'FIGDEN',
    'version': (1, 13, 1),
    'blender': (4, 3, 0),
    'location': '3D View > Sidebar > FIGDEN Studio',
    'description': 'One-click animation, fitted clothes with physics, auto-rig, retargeting and IK',
    'category': 'Animation',
}

import sys
# Blender runs this file again when a new version is installed over one that is in use. Parts of
# the old version are still in memory then, and must not be mixed with the new files.
for _name in [n for n in sys.modules if n.startswith(__name__ + '.')]:
    del sys.modules[_name]
    globals().pop(_name[len(__name__) + 1:], None)

import os
import random
import bpy
import bpy.utils.previews
from bpy.props import (BoolProperty, CollectionProperty, EnumProperty, FloatProperty,
                       FloatVectorProperty, IntProperty, PointerProperty, StringProperty)
from bpy.types import AddonPreferences, Operator, Panel, PropertyGroup
from bpy_extras.io_utils import ImportHelper
from mathutils import Euler, Vector
from . import (rigmap, ages, limbs, shaping, support, solver, motions, moves, rigging, controls, retarget, sequence, quick,
               styles, wardrobe, cast, scenery, library)


# -- Settings ------------------------------------------------------------------
class FIGDENPRO_BoneSlot(PropertyGroup):
    """`name` is the body part, `bone` the bone chosen by the user."""
    bone: StringProperty(name='Bone')


def is_character(self, obj):
    return obj.type in {'MESH', 'ARMATURE'}


def is_armature(self, obj):
    return obj.type == 'ARMATURE'


def pick_first_motion(self, context):
    self.motion = motions.motion_items(self, context)[0][0]


PICTURES = {}       # {'all': preview collection}


def picture(key):
    """Icon id of a garment's thumbnail (0 when there is none)."""
    found = PICTURES.get('all')
    return found[key].icon_id if found is not None and key in found else 0


_OUTFITS = {}


def refresh_library():
    """Read the user's own characters and their pictures again."""
    global LIBRARY
    try:
        LIBRARY = library.packs()
    except OSError:
        LIBRARY = {}
    DETAILS.clear()
    DETAILS.update({pack: library.details(pack) for pack in LIBRARY})
    if 'mine' in PICTURES:
        bpy.utils.previews.remove(PICTURES.pop('mine'))
    PICTURES['mine'] = found = bpy.utils.previews.new()
    for pack, names in LIBRARY.items():
        for name in names:
            path = library.picture_path(pack, name)
            if os.path.isfile(path):
                found.load(f'{pack}/{name}', path, 'IMAGE')


LIBRARY = {}        # {pack: [character names]}, kept so that drawing never reads the disk
DETAILS = {}        # {pack: its props, source and licence}
_PACKS = []


def pack_items(self, context):
    _PACKS[:] = [(p, f'{p} ({len(n)})', '') for p, n in LIBRARY.items()] or [('NONE', 'No packs yet', '')]
    return _PACKS


def outfit_items(self, context):
    if self.who not in _OUTFITS:        # Blender needs these strings kept alive
        _OUTFITS[self.who] = [(k, o[0], ', '.join(styles.STYLES[styles.item(i)[0]].label for i in o[2]), n)
                              for n, (k, o) in enumerate((k, o) for k, o in styles.OUTFITS.items()
                                                         if self.who in o[1])]
    return _OUTFITS[self.who]


def first_outfit(self, context):
    self.outfit = outfit_items(self, context)[0][0]


def change_playback(self, context):
    wardrobe.show_physics(context.scene, [o for o in context.scene.objects if o.get(wardrobe.TAG)])
    for rig in {rigging.find_armature(o) for o in context.scene.objects if o.get(wardrobe.TAG)}:
        if rig:
            wardrobe.lighten(context.scene, rig)
    simplify(context.scene)
    context.scene.frame_set(context.scene.frame_start)


def simplify(scene):
    """Subdivision multiplies the work of every frame: leave it to the render."""
    r = scene.render
    fast = scene.figden_pro_settings.playback == 'FAST'
    heavy = any(m.type == 'SUBSURF' and m.levels for o in scene.objects if o.type == 'MESH'
                and rigging.find_armature(o) for m in o.modifiers)
    if fast and heavy and not r.use_simplify:
        r.use_simplify, r.simplify_subdivision = True, 0
        scene['figden_simplify'] = True
    elif not fast and scene.get('figden_simplify'):
        r.use_simplify = False
        del scene['figden_simplify']


PERSON_TABS = (('FACE', 'Face', 'Shape of the head'), ('EYES', 'Eyes', 'Eyes and eyebrows'), ('NOSE', 'Nose', ''),
               ('MOUTH', 'Mouth', ''), ('MORE', 'Ears', 'Ears, and small differences between left and right'),
               ('MIX', 'Mix', 'Heritage, masculine and feminine'), ('BODY', 'Body', 'Height and build'),
               ('LOOK', 'Look', 'Skin, hair, beard, glasses and eyes'),
               ('MAKEUP', 'Make-Up', 'Lipstick, eye shadow, blush, eyeliner and freckles'),
               ('LIMBS', 'Limbs', 'Hands, fingers, claws, feet, toes, arms, legs and head size'))


class FIGDENPRO_Settings(PropertyGroup):
    playback: EnumProperty(name='Playback', update=change_playback, items=(
        ('FAST', 'Fast', 'Smooth, full-speed playback. Clothes follow the body; baked cloth '
                         'physics is shown too'),
        ('LIVE', 'Live Cloth', 'Calculate cloth physics while playing. Much slower than real time')))
    scene: EnumProperty(name='Scene', items=quick.SCENE_ITEMS, default='RAP_SHOW')
    script: StringProperty(name='Actions', default='walk, turn, wave',
                           description='Actions in order, separated by commas. Add a number to '
                                       'repeat, seconds for a length, or fast / slow. Example: '
                                       'walk 4, wave, dance 10 seconds, bow slowly')
    who: EnumProperty(name='For', items=styles.WHO_ITEMS, update=first_outfit)
    part: EnumProperty(name='Body Part', items=styles.PARTS)
    outfit: EnumProperty(name='Outfit', items=outfit_items)
    own_color: BoolProperty(name='My Color', description="Use this color instead of the garment's own")
    color: FloatVectorProperty(name='Color', subtype='COLOR', size=3, min=0, max=1,
                               default=(.5, .02, .03))
    fabric: EnumProperty(name='Fabric', items=[('AUTO', 'Matching Fabric', 'Each garment keeps '
                                                'its natural fabric')] + wardrobe.FABRIC_ITEMS)
    own_type: EnumProperty(name='Type', items=wardrobe.TYPE_ITEMS)
    click: EnumProperty(name='Click To', items=(
        ('PLAY', 'Play Now', 'The motion replaces the current animation and starts playing'),
        ('ADD', 'Add to Sequence', 'The motion is added after the previous one')))
    pack: EnumProperty(name='Pack', items=pack_items)
    person_tab: EnumProperty(name='Shape', items=PERSON_TABS)
    find: StringProperty(name='Find', description='Type a word to find a motion in all groups, for example walk, dance or phone',
                         options={'TEXTEDIT_UPDATE'})
    wear_what: EnumProperty(name='Show', items=(('OUTFITS', 'Outfits', 'Complete outfits: one click dresses the character'),
                                                ('ITEMS', 'Single Items', 'Shirts, trousers, shoes and so on, one at a time')))
    outfit_group: EnumProperty(name='Outfits', items=[(k, v, '') for k, v in styles.GROUPS])
    roots: EnumProperty(name='Heritage', items=shaping.ROOTS, description='Which faces New Face may invent')
    variety: FloatProperty(name='Variety', description='How far new faces differ from the average', default=1,
                           min=.2, max=1.6, subtype='FACTOR')
    person_name: StringProperty(name='Name', default='My Person', description='Name to save this person under')
    dressed: BoolProperty(name='Dressed', default=True, description='Add characters with an outfit')
    looseness: FloatProperty(name='Looseness', default=.5, min=0, max=1.5, subtype='FACTOR',
                             description='0 is tight, 1 is baggy')
    length: FloatProperty(name='Length', default=1, min=.5, max=1.4)
    physics: BoolProperty(name='Cloth Physics', default=True,
                          description='Clothes swing and fold as the character moves')
    resize: BoolProperty(name='Resize to Fit', default=True,
                         description='Move and scale the clothing onto the body when it is '
                                     'far off')
    character: PointerProperty(name='Character', type=bpy.types.Object, poll=is_character,
                               description='Body mesh or rig. Leave empty to use the active object')
    category: EnumProperty(name='Category', items=motions.CATEGORIES_ENUM,
                           update=pick_first_motion)
    motion: EnumProperty(name='Motion', items=motions.motion_items)
    intensity: FloatProperty(name='Intensity', default=1, min=.2, max=1.6, soft_max=1.4,
                             description='How big the movement is')
    speed: FloatProperty(name='Speed', default=1, min=.2, max=4,
                         description='How fast the character moves. Leave it at 1 when a dance has '
                                     'to match the BPM of your music')
    bpm: FloatProperty(name='BPM', default=90, min=40, max=240, precision=1,
                       description='Tempo of your track. One motion beat equals one music beat')
    cycles: IntProperty(name='Repeats', default=4, min=1, max=200)
    contact: BoolProperty(name='Keep Hands Out of Body', default=True,
                          description='Let hands and arms rest on the body and clothes instead of sinking in. '
                                      'Click the motion again after changing clothes')
    mirror: BoolProperty(name='Mirror', description='Swap left and right')
    travel: BoolProperty(name='Move Forward',
                         description='Walk through the scene instead of on the spot')
    key_step: IntProperty(name='Key Every', default=2, min=1, max=6, subtype='TIME',
                          description='Frames between keys. Higher is easier to edit by hand, '
                                      '1 is the most exact')
    fit_timeline: BoolProperty(name='Fit Timeline', default=True,
                               description='Set the scene frame range to the result')
    fade: IntProperty(name='Crossfade', default=8, min=0, max=60, subtype='TIME',
                      description='Frames of blending between sequence clips')
    source: PointerProperty(name='Source Rig', type=bpy.types.Object, poll=is_armature)
    in_place: BoolProperty(name='In Place', description='Remove travel across the ground')
    keep_source: BoolProperty(name='Keep Imported Rig')
    action: PointerProperty(name='Action', type=bpy.types.Action)


# -- Operators -----------------------------------------------------------------
class Base:
    bl_options = {'REGISTER', 'UNDO'}

    def execute(self, context):
        s = context.scene.figden_pro_settings
        try:
            message = self.run(context, s)
        except (ValueError, RuntimeError) as exc:
            if isinstance(exc, RuntimeError):
                support.remember(self.bl_idname)
            self.report({'ERROR'}, str(exc).strip())
            return {'CANCELLED'}
        except Exception as exc:        # never show a buyer raw program code
            support.remember(self.bl_idname)
            self.report({'ERROR'}, f'{self.bl_label} did not work ({type(exc).__name__}). '
                                   'Open Help in the FIGDEN Studio tab and click Copy Support Report')
            return {'CANCELLED'}
        if message:
            self.report({'INFO'}, message)
        return {'FINISHED'}


def chosen(context, s):
    """The character field wins; if it was deleted or empty, use the active object."""
    obj = s.character
    if obj and obj.name not in context.scene.objects:
        obj = None
    return rigging.detect_character(context, obj)


def view_of(context):
    """The 3D view the user works in, or None."""
    space = context.space_data
    if getattr(space, 'type', '') == 'VIEW_3D':
        return space
    areas = getattr(context.screen, 'areas', ())
    return next((a.spaces.active for a in areas if a.type == 'VIEW_3D'), None)


def look_at(context, spot, rotation, distance):
    space = view_of(context)
    if space is None:
        return False
    view = space.region_3d
    view.view_perspective = 'PERSP'
    view.view_location, view.view_rotation, view.view_distance = spot, rotation, distance
    if space.shading.type in ('SOLID', 'WIREFRAME'):
        space.shading.type = 'MATERIAL'         # skin, hair and fabric only show here
    return True


def default_cube(scene):
    """The cube of a new Blender scene, if nobody has touched it. Characters would arrive inside it."""
    o = scene.objects.get('Cube')
    if o and o.type == 'MESH' and len(o.data.vertices) == 8 and not (o.modifiers or o.children or o.parent or o.animation_data) \
            and o.location.length < 1e-6 and all(abs(d - 2) < 1e-4 for d in o.dimensions) and not o.hide_get():
        return o


def arrive(context, rig):
    """The first character of a scene: clear the stage and show the whole person from the front."""
    others = [o for o in context.scene.objects if o != rig and (o.get('figden_character') or o.get('figden_library'))]
    if others:
        return ''
    cube = default_cube(context.scene)
    if cube:
        cube.hide_set(True)
        cube.hide_render = True
    context.view_layer.update()
    tall = max([(rig.matrix_world @ Vector(c)).z for o in rig.children if o.type == 'MESH' for c in o.bound_box] or [1.8])
    look_at(context, rig.matrix_world.translation + Vector((0, 0, tall * .5)), Euler((1.45, 0, .35)).to_quaternion(), tall * 2.1)
    return '. The default cube is hidden' if cube else ''


def need_rig(context, s):
    _, rig = chosen(context, s)
    if not rig:
        raise ValueError('Select a rigged character, or use Auto-Rig first')
    return rig


def fps_of(scene):
    return scene.render.fps / scene.render.fps_base


def options(context, s):
    m = motions.LIBRARY[s.motion]
    return dict(cycles=s.cycles if m.loop else 1, speed=s.speed, bpm=s.bpm,
                intensity=s.intensity, contact=s.contact, mirror=s.mirror, travel=s.travel, step=s.key_step)


def fit(context, s, start, end):
    if s.fit_timeline:
        context.scene.frame_start, context.scene.frame_end = round(start), round(end)
    rig = chosen(context, s)[1]
    if rig:         # clothes have to be simulated again for the new movement
        wardrobe.refresh(context.scene, rig)


def prepare(context, rig):
    """Generated motion is FK, so IK must let go or it would override the result."""
    rigging.object_mode(context)
    controls.set_influence(rig, 0)


def drop_unused(action):
    if action and action.name.startswith('FIGDEN ') and not action.users:
        bpy.data.actions.remove(action)


class FIGDENPRO_OT_detect(Base, Operator):
    """Use the selected mesh or rig as the character"""
    bl_idname = 'figden_pro.detect_character'
    bl_label = 'Use Selected'

    def run(self, context, s):
        mesh, rig = rigging.detect_character(context)
        if not (mesh or rig):
            raise ValueError('Select a character mesh or rig')
        s.character = rig or mesh
        if not rig:
            return f'{mesh.name}: no rig yet. Use Auto-Rig'
        found = rigmap.get_map(rig)
        missing = rigmap.missing_slots(found)
        return (f'{rig.name}: ' + (f'{len(missing)} body parts not recognised' if missing
                                   else 'ready to animate'))


class FIGDENPRO_OT_rig(Base, Operator):
    """Fit a skeleton to the mesh and bind it. The mesh should stand upright facing -Y"""
    bl_idname = 'figden_pro.create_rig'
    bl_label = 'Auto-Rig Character'

    bind: BoolProperty(name='Bind Mesh', default=True)

    def run(self, context, s):
        mesh, rig = chosen(context, s)
        if rig:
            s.character = rig
            return f'{rig.name} is already rigged'
        if not mesh:
            raise ValueError('Select the character mesh')
        extra = [o for o in context.selected_objects
                 if o.type == 'MESH' and not rigging.find_armature(o)]
        meshes = list(dict.fromkeys([mesh] + extra
                                    + [c for c in mesh.children_recursive if c.type == 'MESH']))
        rig = rigging.create_basic_rig(context, mesh)
        s.character = rig
        if not self.bind:
            return f'Created {rig.name}'
        return bind_report(*rigging.attach_meshes(context, rig, meshes))


def bind_report(count, repaired):
    text = f'Bound {count} mesh(es)'
    return text + (f'; {repaired} vertices used fallback weights, check them' if repaired else '')


class FIGDENPRO_OT_bind(Base, Operator):
    """Bind the selected meshes (clothes, hair, body) to the character's rig"""
    bl_idname = 'figden_pro.bind_mesh'
    bl_label = 'Bind Selected Meshes'

    def run(self, context, s):
        meshes = [o for o in context.selected_objects if o.type == 'MESH']
        rig = need_rig(context, s)
        meshes = meshes or [c for c in rig.children_recursive if c.type == 'MESH']
        if not meshes:
            raise ValueError('Select the meshes to bind')
        count, repaired = rigging.attach_meshes(context, rig, meshes)
        return bind_report(count, repaired) if count else 'Those meshes are already bound'


def ensure_rig(context, s):
    """Rig of the character, auto-rigging an unrigged mesh so beginners can skip a step."""
    mesh, rig = chosen(context, s)
    if not (mesh or rig):
        raise ValueError('Select your character first')
    if not rig:
        rig = rigging.create_basic_rig(context, mesh)
        rigging.attach_meshes(context, rig, [mesh])
    s.character = rig
    return rig


class FIGDENPRO_OT_quick(Base, Operator):
    """Make a complete animation. Rigs the character first if needed, and replaces the
    current sequence"""
    bl_idname = 'figden_pro.quick_animate'
    bl_label = 'Create Animation'

    def run(self, context, s):
        steps = quick.parse(quick.SCRIPTS.get(s.scene, s.script), s.bpm)
        rig = ensure_rig(context, s)
        prepare(context, rig)
        strip = quick.build(rig, steps, fps_of(context.scene), s.bpm, s.intensity, s.fade,
                            contact=s.contact)
        context.scene.frame_start, context.scene.frame_end = 1, round(strip.frame_end)
        wardrobe.refresh(context.scene, rig)
        context.scene.frame_set(1)
        play(context)
        return f'{len(steps)} actions, {strip.frame_end / fps_of(context.scene):.0f} seconds'


def play(context):
    """Start playback if a screen is available (there is none in background mode)."""
    scene = context.scene
    if scene.figden_pro_settings.playback == 'FAST' and scene.sync_mode == 'NONE':
        scene.sync_mode = 'FRAME_DROP'      # keep the right tempo even on a slow computer
    elif scene.figden_pro_settings.playback == 'LIVE' and scene.sync_mode == 'FRAME_DROP':
        scene.sync_mode = 'NONE'            # physics needs every frame
    simplify(scene)
    screen = context.screen
    if not bpy.app.background and screen and not screen.is_animation_playing:
        bpy.ops.screen.animation_play()


class FIGDENPRO_OT_do_motion(Base, Operator):
    """Click to animate the character"""
    bl_idname = 'figden_pro.do_motion'
    bl_label = 'Do Motion'

    motion: StringProperty(options={'SKIP_SAVE'})

    @classmethod
    def description(cls, context, properties):
        m = motions.LIBRARY.get(properties.motion)
        return m.info if m else cls.__doc__

    def run(self, context, s):
        m = motions.LIBRARY.get(self.motion)
        if not m:
            raise ValueError('Choose a motion')
        ensure_rig(context, s)
        if s.category != m.category:
            s.category = m.category
        s.motion = m.key
        s.cycles = quick.SHORT.get(m.key, 1)    # one bow, but several steps
        op = FIGDENPRO_OT_motion if s.click == 'PLAY' else FIGDENPRO_OT_seq_add
        message = op.run(self, context, s)
        context.scene.frame_set(context.scene.frame_start)
        play(context)
        return message


class Dressing(Base):
    """Shared by the wardrobe: measures the body, runs, then cleans up."""
    def run(self, context, s):
        rig = ensure_rig(context, s)
        mesh = rigging.detect_character(context, rig)[0]
        if not mesh:
            raise ValueError('This rig has no body mesh to dress')
        rigging.object_mode(context)
        frame = context.scene.frame_current
        body = wardrobe.Body(context, mesh, rig)
        try:
            message = self.dress(context, s, body)
        finally:
            body.free()
        wardrobe.lighten(context.scene, rig)
        rigging.select_only(context, [rig], rig)
        # Physics always starts from the first frame.
        context.scene.frame_set(context.scene.frame_start if s.physics else frame)
        return message


def tailoring(s):
    return dict(looseness=s.looseness, length=s.length, physics=s.physics,
                color=s.color if s.own_color else None,
                fabric=None if s.fabric == 'AUTO' else s.fabric)


def need_person(context, s):
    rig = need_rig(context, s)
    if not shaping.supported(rig):
        raise ValueError('Choose one of the FIGDEN characters, added with this version')
    return rig


def put_on(context, rig, mesh, clothes):
    """clothes: [style, recipe] pairs, from the skin outwards."""
    body = wardrobe.Body(context, mesh, rig)
    try:
        for key, how in clothes:
            wardrobe.wear(context, body, key, **how)
    finally:
        body.free()
    wardrobe.lighten(context.scene, rig)


def move_again(context, s, rig):
    """The same motion, worked out for new proportions."""
    key = rig.get('figden_motion')
    action = rig.animation_data.action if rig.animation_data else None
    if key in motions.LIBRARY and action and action.get('figden_motion') == key:
        frame, s.category, s.motion = context.scene.frame_current, motions.LIBRARY[key].category, key
        FIGDENPRO_OT_motion.run(None, context, s)
        context.scene.frame_set(frame)


def refit_all(context, s, rig):
    worn = sorted((o for o in wardrobe.garments(rig) if wardrobe.style_of(o)),
                  key=lambda o: wardrobe.style_of(o).order)
    if not worn:
        return 0
    rigging.object_mode(context)
    clothes = [(o[wardrobe.TAG], wardrobe.recipe(o)) for o in worn]
    for o in worn:
        wardrobe.take_off(rig, o)
    put_on(context, rig, rigging.detect_character(context, rig)[0], clothes)
    rigging.select_only(context, [rig], rig)
    context.scene.frame_set(context.scene.frame_current)
    return len(clothes)


def dress_up(context, s, body, outfit):
    """Take everything off and put on a complete outfit."""
    for old in wardrobe.garments(body.rig):
        wardrobe.take_off(body.rig, old)
    name, _, items, _ = styles.OUTFITS[outfit]
    how = dict(tailoring(s), length=1.0)
    for key, color in sorted(map(styles.item, items), key=lambda i: styles.STYLES[i[0]].order):
        wardrobe.wear(context, body, key, **dict(how, color=color))
    return f'{name} outfit fitted'


class FIGDENPRO_OT_outfit(Dressing, Operator):
    """Put on a complete outfit, made to measure. Replaces what is worn"""
    bl_idname = 'figden_pro.wear_outfit'
    bl_label = 'Wear Outfit'

    outfit: StringProperty(options={'SKIP_SAVE'})

    @classmethod
    def description(cls, context, properties):
        found = styles.OUTFITS.get(properties.outfit)
        return ', '.join(styles.STYLES[styles.item(i)[0]].label for i in found[2]) if found else cls.__doc__

    def dress(self, context, s, body):
        return dress_up(context, s, body, self.outfit or s.outfit)


class FIGDENPRO_OT_any_outfit(Dressing, Operator):
    """Try on something else from this group. Click again for another one"""
    bl_idname = 'figden_pro.any_outfit'
    bl_label = 'Surprise Me'

    def dress(self, context, s, body):
        return dress_up(context, s, body, random.choice(
            [k for k, o in styles.OUTFITS.items() if o[3] == s.outfit_group and s.who in o[1]]))


class FIGDENPRO_OT_wear(Dressing, Operator):
    """Click to put it on, click again to take it off. It is cut to fit this character and
    goes to the right part of the body by itself"""
    bl_idname = 'figden_pro.wear'
    bl_label = 'Wear'

    style: StringProperty(options={'SKIP_SAVE'})

    @classmethod
    def description(cls, context, properties):
        style = styles.STYLES.get(properties.style)
        return f'{style.label}. Click to wear, click again to take off' if style else cls.__doc__

    def dress(self, context, s, body):
        style = styles.STYLES.get(self.style)
        if not style:
            raise ValueError('Choose a garment')
        for old in wardrobe.garments(body.rig):
            if old.get(wardrobe.TAG) == style.key:
                wardrobe.take_off(body.rig, old)
                wardrobe.settle_layers(body)
                return f'{style.label} taken off'
        wardrobe.wear(context, body, style.key, **tailoring(s))
        return f'{style.label} fitted'


class FIGDENPRO_OT_refit(Dressing, Operator):
    """Make everything that is worn again, with the current looseness, fabric and physics"""
    bl_idname = 'figden_pro.refit'
    bl_label = 'Apply to Worn Clothes'

    def dress(self, context, s, body):
        worn = sorted((o for o in wardrobe.garments(body.rig) if wardrobe.style_of(o)),
                      key=lambda o: wardrobe.style_of(o).order)
        if not worn:
            raise ValueError('Put some clothes on first')
        keys = [(o[wardrobe.TAG], tuple(o['figden_color'])) for o in worn]
        for o in worn:
            wardrobe.take_off(body.rig, o)
        for key, color in keys:
            how = tailoring(s)
            wardrobe.wear(context, body, key, **dict(how, color=how['color'] or color))
        return f'Refitted {len(keys)} item(s)'


class FIGDENPRO_OT_fit_own(Dressing, Operator):
    """Fit the selected clothing meshes to the character. Tops go to the upper body, trousers and
    skirts to the lower body, and so on"""
    bl_idname = 'figden_pro.fit_clothing'
    bl_label = 'Fit Selected Clothing'

    def execute(self, context):
        self.meshes = [o for o in context.selected_objects if o.type == 'MESH']
        return super().execute(context)

    def dress(self, context, s, body):
        meshes = [o for o in self.meshes if o != body.mesh and not o.get(wardrobe.PROXY)]
        if not meshes:
            raise ValueError('Set the character first, then select the clothing to fit')
        found = [wardrobe.fit_own(context, body, o, s.own_type, s.resize,
                                  'COTTON' if s.fabric == 'AUTO' else s.fabric, s.physics)
                 for o in meshes]
        return 'Fitted as: ' + ', '.join(wardrobe.TYPES[k][0].lower() for k in found)


class FIGDENPRO_OT_import_clothes(Dressing, Operator, ImportHelper):
    """Bring in clothing you own (FBX, OBJ, GLB or BLEND) and fit it to the character"""
    bl_idname = 'figden_pro.import_clothing'
    bl_label = 'Import Clothing File'

    filter_glob: StringProperty(default='*.fbx;*.obj;*.glb;*.gltf;*.blend', options={'HIDDEN'})

    def execute(self, context):
        s = context.scene.figden_pro_settings
        mesh, rig = chosen(context, s)      # importing changes the selection
        if rig or mesh:
            s.character = rig or mesh
        return super().execute(context)

    def dress(self, context, s, body):
        meshes = wardrobe.import_meshes(context, self.filepath)
        # A whole collection cannot be worn at once: leave it beside the character to pick from.
        if len(meshes) > 5:
            x = body.rig.matrix_world.translation.x + body.world
            for o in meshes:
                o.matrix_world.translation.x += x
            return f'Imported {len(meshes)} items. Select the ones you want and use Fit Selected'
        fitted, skipped = [], []
        for o in meshes:
            try:
                fitted.append(wardrobe.fit_own(
                    context, body, o, s.own_type, s.resize,
                    'COTTON' if s.fabric == 'AUTO' else s.fabric, s.physics))
            except ValueError:
                skipped.append(o.name)
        if not fitted:
            raise ValueError('Choose the clothing type, select ' + ', '.join(skipped)
                             + ' and use Fit Selected Clothing')
        return 'Fitted as: ' + ', '.join(wardrobe.TYPES[k][0].lower() for k in fitted) + (
            f'. Not recognised: {", ".join(skipped)}' if skipped else '')


class FIGDENPRO_OT_character(Base, Operator):
    """Add this rigged character, dressed and ready to animate"""
    bl_idname = 'figden_pro.add_character'
    bl_label = 'Add Character'

    person: StringProperty(options={'SKIP_SAVE'})

    @classmethod
    def description(cls, context, properties):
        info = cast.meta().get('cast', {}).get(properties.person)
        return info['info'] + '. Click to add' if info else cls.__doc__

    def run(self, context, s):
        people = cast.meta().get('cast', {})
        if self.person not in people:
            raise ValueError('Choose a character')
        rigging.object_mode(context)
        mesh, rig = cast.create(context, self.person)
        s.character = rig
        if s.dressed:
            body = wardrobe.Body(context, mesh, rig)
            try:
                for key in sorted(people[self.person]['outfit'], key=lambda k: styles.STYLES[k].order):
                    wardrobe.wear(context, body, key, physics=s.physics)
            finally:
                body.free()
            wardrobe.lighten(context.scene, rig)
        rigging.select_only(context, [rig], rig)
        context.scene.frame_set(context.scene.frame_start)
        return f"{people[self.person]['label']} added" + arrive(context, rig)


class FIGDENPRO_OT_surprise(Base, Operator):
    """Invent a new person from this character. Click again for another one"""
    bl_idname = 'figden_pro.surprise'
    bl_label = 'New Face'

    only: StringProperty(options={'SKIP_SAVE'})

    def run(self, context, s):
        rig = need_person(context, s)
        number = shaping.surprise(rig, None, s.roots, s.variety, self.only)
        if self.only in ('', 'BODY', 'LIMBS'):
            refit_all(context, s, rig)
            move_again(context, s, rig)
        else:
            shaping.tidy(context, rig)
        return 'Changed' if self.only else f'This is person number {number}'


class FIGDENPRO_OT_face_part(Base, Operator):
    """Change just this part of the face. Fine-tune it with the sliders below"""
    bl_idname = 'figden_pro.face_part'
    bl_label = 'Choose Part'

    tab: StringProperty(options={'SKIP_SAVE'})
    part: StringProperty(options={'SKIP_SAVE'})

    def run(self, context, s):
        rig = need_person(context, s)
        shaping.choose_part(rig, self.tab, self.part)
        if self.tab == 'LIMBS':
            refit_all(context, s, rig)
            move_again(context, s, rig)
        shaping.tidy(context, rig)
        return f'{self.part} chosen'


class FIGDENPRO_OT_set_age(Base, Operator):
    """The same person at this age: body, face, skin and hair. Clothes and motion are fitted again"""
    bl_idname = 'figden_pro.set_age'
    bl_label = 'Set Age'

    years: IntProperty(options={'SKIP_SAVE'}, default=25)

    def run(self, context, s):
        rig = need_person(context, s)
        rig.figden_pro_person.years = self.years
        refit_all(context, s, rig)
        move_again(context, s, rig)
        shaping.tidy(context, rig)
        return f'{self.years} years old'


class FIGDENPRO_OT_look_at_face(Base, Operator):
    """Move the view close to the face and show skin, hair and make-up as they are"""
    bl_idname = 'figden_pro.look_at_face'
    bl_label = 'Look at Face'

    def run(self, context, s):
        rig = need_person(context, s)
        body = shaping.members(rig)[1]
        size = rig['figden_head'] * max(v.co.z for v in body.data.vertices) * rig.matrix_world.to_scale().z
        head = rig.pose.bones['head']
        turn = rig.matrix_world.to_quaternion() @ Euler((1.5708, 0, .25)).to_quaternion()
        if not look_at(context, rig.matrix_world @ head.head + Vector((0, 0, size * .42)), turn, size * 2.6):
            raise ValueError('Open a 3D view first')
        rig.select_set(False)                   # otherwise the outline of the skeleton lies over the face
        return 'Looking at the face'


class FIGDENPRO_OT_use_number(Base, Operator):
    """Make the person with this number. Character, Heritage and Variety must be the same as before"""
    bl_idname = 'figden_pro.use_number'
    bl_label = 'Make This Number'

    def run(self, context, s):
        rig = need_person(context, s)
        shaping.surprise(rig, rig.figden_pro_person.number, s.roots, s.variety)
        refit_all(context, s, rig)
        move_again(context, s, rig)
        return f'This is person number {rig.figden_pro_person.number}'


class FIGDENPRO_OT_random_person(Base, Operator):
    """Add somebody nobody has seen before: man, woman or child, dressed and ready to move"""
    bl_idname = 'figden_pro.random_person'
    bl_label = 'Add a New Person'

    def run(self, context, s):
        rigging.object_mode(context)
        people = cast.meta()['cast']
        key = random.choice(sorted(people))
        mesh, rig = cast.create(context, key)
        s.character = rig
        number = shaping.surprise(rig, None, s.roots, s.variety)
        if s.dressed:
            who = 'M' if people[key]['sex'] == 'male' else 'W'
            groups = ('EVERYDAY',) if people[key]['age'] == 'child' else ('EVERYDAY', 'STREET', 'OFFICE', 'PARTY', 'AFRICAN', 'SEASON')
            look = random.choice([o[2] for o in styles.OUTFITS.values() if who in o[1] and o[3] in groups])
            put_on(context, rig, mesh, [(k, {'color': c}) for k, c in sorted(
                map(styles.item, look), key=lambda i: styles.STYLES[i[0]].order)])
        rigging.select_only(context, [rig], rig)
        context.scene.frame_set(context.scene.frame_start)
        return f"New person added, number {number}, made from {people[key]['label']}" + arrive(context, rig)


class FIGDENPRO_OT_reset_person(Base, Operator):
    """Back to the original face, body and colours"""
    bl_idname = 'figden_pro.reset_person'
    bl_label = 'Reset Person'

    def run(self, context, s):
        rig = need_person(context, s)
        shaping.set_values(rig, {})
        refit_all(context, s, rig)
        move_again(context, s, rig)
        return 'Original person restored'


class FIGDENPRO_OT_fit_again(Base, Operator):
    """Make the clothes and the motion again for the new body. Style, colour, fabric and size settings stay"""
    bl_idname = 'figden_pro.fit_again'
    bl_label = 'Fit Clothes and Motion'

    def run(self, context, s):
        rig = need_person(context, s)
        n = refit_all(context, s, rig)
        move_again(context, s, rig)
        return f'{n} item(s) fitted to the new body' if n else 'Nothing worn that needs fitting'


class FIGDENPRO_OT_save_person(Base, Operator):
    """Keep this person, with the clothes, for all your projects"""
    bl_idname = 'figden_pro.save_person'
    bl_label = 'Save Person'

    def run(self, context, s):
        rig = need_person(context, s)
        name = s.person_name.strip()
        if not name:
            raise ValueError('Type a name first')
        worn = sorted((o for o in wardrobe.garments(rig) if wardrobe.style_of(o)),
                      key=lambda o: wardrobe.style_of(o).order)
        shaping.keep(name, dict(base=rig['figden_character'], values=shaping.values(rig),
                                clothes=[[o[wardrobe.TAG], wardrobe.recipe(o)] for o in worn]))
        rig.name = name
        return f'{name} saved'


class FIGDENPRO_OT_my_person(Base, Operator):
    """Add this person, dressed as saved"""
    bl_idname = 'figden_pro.my_person'
    bl_label = 'Add My Person'

    person: StringProperty(options={'SKIP_SAVE'})

    def run(self, context, s):
        entry = shaping.people().get(self.person)
        if not entry:
            raise ValueError('That person is no longer saved')
        rigging.object_mode(context)
        mesh, rig = cast.create(context, entry['base'])
        rig.name = self.person
        s.character = rig
        shaping.set_values(rig, entry.get('values', {}))
        if s.dressed:
            put_on(context, rig, mesh, [c for c in entry.get('clothes', ()) if c[0] in styles.STYLES])
        rigging.select_only(context, [rig], rig)
        context.scene.frame_set(context.scene.frame_start)
        return f'{self.person} added' + arrive(context, rig)


class FIGDENPRO_OT_forget_person(Base, Operator):
    """Remove this person from the list. People already in your scenes stay"""
    bl_idname = 'figden_pro.forget_person'
    bl_label = 'Remove from List'

    person: StringProperty(options={'SKIP_SAVE'})

    def invoke(self, context, event):
        return context.window_manager.invoke_confirm(self, event)

    def run(self, context, s):
        shaping.keep(self.person, None)
        return f'{self.person} removed from the list'


class FIGDENPRO_OT_add_pack(Base, Operator, ImportHelper):
    """Choose character or prop packs that you may use: downloaded ZIPs work as they are, and you can select several. Characters without a skeleton are rigged automatically; houses and trees become props"""
    bl_idname = 'figden_pro.add_pack'
    bl_label = 'Add Character or Prop Packs'
    bl_options = {'UNDO'}

    filter_glob: StringProperty(default='*.zip;*.rar;*.fbx;*.glb;*.gltf;*.obj;*.blend', options={'HIDDEN'})

    files: CollectionProperty(type=bpy.types.OperatorFileListElement, options={'HIDDEN', 'SKIP_SAVE'})
    directory: StringProperty(subtype='DIR_PATH', options={'HIDDEN', 'SKIP_SAVE'})

    def run(self, context, s):
        paths = [os.path.join(self.directory, f.name) for f in self.files if f.name] \
            or [bpy.path.abspath(self.filepath)]
        if not all(os.path.isfile(p) for p in paths):
            raise ValueError('Choose a file')
        wm = context.window_manager
        wm.progress_begin(0, 1000)
        added, failed, trouble, pack = 0, [], [], None
        try:
            for k, path in enumerate(paths):
                try:
                    pack, names, bad = library.add_pack(context, path, lambda done, total: wm.progress_update(
                        int(1000 * (k + done / total) / len(paths))))
                    added += len(names)
                    failed += bad
                except (ValueError, OSError) as exc:
                    if len(paths) == 1:
                        raise ValueError(str(exc)) from exc
                    trouble.append(str(exc))        # one bad pack must not stop the others
        finally:
            wm.progress_end()
            refresh_library()
        for text in trouble:
            self.report({'WARNING'}, text)
        if pack is None:
            raise ValueError('None of those packs could be added')
        s.pack = pack
        if failed:
            self.report({'WARNING'}, 'Could not be used: ' + ', '.join(failed[:6])
                        + (' ...' if len(failed) > 6 else ''))
        return f'{added} ready. Click one to add it, and note where each pack came from'


class FIGDENPRO_OT_credit(Base, Operator):
    """Note who made this pack and what its licence allows. You need this before you publish or sell"""
    bl_idname = 'figden_pro.pack_credit'
    bl_label = 'Source and Licence'
    bl_options = {'REGISTER'}

    author: StringProperty(name='Made by')
    link: StringProperty(name='Web page')
    licence: StringProperty(name='Licence', description='As written on the page you downloaded it from')

    def invoke(self, context, event):
        known = DETAILS.get(context.scene.figden_pro_settings.pack, {}).get('credit') or {}
        self.author, self.link, self.licence = (known.get(k, '') for k in ('author', 'link', 'licence'))
        return context.window_manager.invoke_props_dialog(self, width=420)

    def run(self, context, s):
        library.set_credit(s.pack, self.author, self.link, self.licence)
        refresh_library()
        return f'Noted for {s.pack}'


class FIGDENPRO_OT_scenery(Base, Operator):
    """Add this piece of scenery behind the cast"""
    bl_idname = 'figden_pro.add_scenery'
    bl_label = 'Add Scenery'

    item: StringProperty(options={'SKIP_SAVE'})

    @classmethod
    def description(cls, context, properties):
        found = scenery.ITEMS.get(properties.item)
        return found[1] + '. Click to add' if found else cls.__doc__

    def run(self, context, s):
        if self.item not in scenery.ITEMS:
            raise ValueError('Choose a piece of scenery')
        rigging.object_mode(context)
        obj = scenery.add(context, self.item)
        rigging.select_only(context, [obj], obj)
        return f'{obj.name} added. Press G to move it'


class FIGDENPRO_OT_my_character(Base, Operator):
    """Add this character to the scene, rigged and ready to animate"""
    bl_idname = 'figden_pro.add_my_character'
    bl_label = 'Add My Character'

    pack: StringProperty(options={'SKIP_SAVE'})
    person: StringProperty(options={'SKIP_SAVE'})

    def run(self, context, s):
        rigging.object_mode(context)
        rig = library.add_character(context, self.pack, self.person,
                                    lambda half: cast.free_spot(context, half))
        if rig.type != 'ARMATURE':
            rigging.select_only(context, [rig], rig)
            return f'{self.person} added. Press G to move it'
        s.character = rig
        rigging.select_only(context, [rig], rig)
        return f'{self.person} added' + arrive(context, rig)


class FIGDENPRO_OT_remove_pack(Base, Operator):
    """Remove this pack from My Characters. Your original file and characters already in scenes stay"""
    bl_idname = 'figden_pro.remove_pack'
    bl_label = 'Remove Pack from List'
    bl_options = {'REGISTER'}

    def invoke(self, context, event):
        return context.window_manager.invoke_confirm(self, event)

    def run(self, context, s):
        pack = s.pack
        library.remove_pack(pack)
        refresh_library()
        if LIBRARY:
            s.pack = next(iter(LIBRARY))
        return f'{pack} removed from the list'


class FIGDENPRO_OT_face(Base, Operator):
    """Change the face, and key it at the current frame when Auto Keying is on"""
    bl_idname = 'figden_pro.set_face'
    bl_label = 'Set Face'

    face: StringProperty(options={'SKIP_SAVE'})

    def run(self, context, s):
        key = context.scene.tool_settings.use_keyframe_insert_auto
        if self.face not in {f[0] for f in cast.FACES}:
            raise ValueError('Choose a face')
        cast.set_face(need_rig(context, s), self.face, context.scene.frame_current if key else None)


class FIGDENPRO_OT_blink(Base, Operator):
    """Add natural blinking over the whole animation"""
    bl_idname = 'figden_pro.auto_blink'
    bl_label = 'Auto Blink'

    talk: BoolProperty(name='Talking Mouth', options={'SKIP_SAVE'})

    def run(self, context, s):
        scene = context.scene
        n = cast.blink_and_talk(need_rig(context, s), scene.frame_start, scene.frame_end,
                                fps_of(scene), self.talk)
        return f'{n} blinks added'


class FIGDENPRO_OT_take_off(Base, Operator):
    """Remove this garment. Clothing you made yourself is kept, but let go"""
    bl_idname = 'figden_pro.take_off'
    bl_label = 'Take Off'

    garment: StringProperty()

    def run(self, context, s):
        rig = need_rig(context, s)
        items = [o for o in wardrobe.garments(rig) if self.garment in ('', o.name)]
        if not items:
            raise ValueError('Nothing to take off')
        for o in items:
            wardrobe.take_off(rig, o)
        wardrobe.lighten(context.scene, rig)


class FIGDENPRO_OT_bake(Base, Operator):
    """Calculate the cloth for the whole animation, so it plays smoothly and renders right.
    Blender is busy until it finishes"""
    bl_idname = 'figden_pro.bake_cloth'
    bl_label = 'Bake Cloth Physics'

    def run(self, context, s):
        n = wardrobe.bake(context, need_rig(context, s))
        context.scene.frame_set(context.scene.frame_start)
        return f'Baked {n} garment(s)'


class FIGDENPRO_OT_edit_map(Base, Operator):
    """List the body parts so that wrong or missing bones can be corrected"""
    bl_idname = 'figden_pro.edit_mapping'
    bl_label = 'Edit Bone Mapping'

    def run(self, context, s):
        rig = need_rig(context, s)
        found = rigmap.get_map(rig)
        rig.figden_pro_bones.clear()
        for slot in rigmap.SLOTS:
            item = rig.figden_pro_bones.add()
            item.name, item.bone = slot, found.get(slot, '')


class FIGDENPRO_OT_reset_map(Base, Operator):
    """Forget manual corrections and recognise the bones automatically"""
    bl_idname = 'figden_pro.reset_mapping'
    bl_label = 'Back to Automatic'

    def run(self, context, s):
        need_rig(context, s).figden_pro_bones.clear()


class FIGDENPRO_OT_motion(Base, Operator):
    """Animate the character with this motion"""
    bl_idname = 'figden_pro.apply_motion'
    bl_label = 'Apply Motion'

    def run(self, context, s):
        rig = need_rig(context, s)
        prepare(context, rig)
        old = rig.animation_data.action if rig.animation_data else None
        start = context.scene.frame_current if not s.fit_timeline else 1
        action = motions.apply_motion(rig, s.motion, fps_of(context.scene), start=start,
                                      **options(context, s))
        drop_unused(old)
        rig['figden_motion'] = action['figden_motion'] = s.motion
        fit(context, s, *action.frame_range)
        context.scene.frame_set(start)
        return (f'{motions.LIBRARY[s.motion].label}: '
                f'{round(action.frame_range[1] - action.frame_range[0])} frames')


class FIGDENPRO_OT_seq_add(Base, Operator):
    """Add this motion to the end of the sequence. It continues from the last position"""
    bl_idname = 'figden_pro.sequence_add'
    bl_label = 'Add to Sequence'

    def run(self, context, s):
        rig = need_rig(context, s)
        prepare(context, rig)
        strip = sequence.add_strip(rig, s.motion, fps_of(context.scene), 1, s.fade,
                                   **options(context, s))
        fit(context, s, 1, strip.frame_end)
        return f'{strip.name}: frames {round(strip.frame_start)} to {round(strip.frame_end)}'


class FIGDENPRO_OT_seq_undo(Base, Operator):
    """Remove the last clip"""
    bl_idname = 'figden_pro.sequence_remove'
    bl_label = 'Remove Last'

    def run(self, context, s):
        rig = need_rig(context, s)
        if not sequence.remove_last(rig):
            raise ValueError('The sequence is empty')
        strip = sequence.last_strip(rig)
        if strip:
            fit(context, s, 1, strip.frame_end)


class FIGDENPRO_OT_seq_clear(Base, Operator):
    """Remove every clip in the sequence"""
    bl_idname = 'figden_pro.sequence_clear'
    bl_label = 'Clear'

    def run(self, context, s):
        return f'Removed {sequence.clear(need_rig(context, s))} clip(s)'


class FIGDENPRO_OT_retarget(Base, Operator):
    """Copy the source rig's animation onto the character"""
    bl_idname = 'figden_pro.retarget'
    bl_label = 'Copy Animation'

    def run(self, context, s):
        rig = need_rig(context, s)
        if not s.source:
            raise ValueError('Choose a source rig')
        prepare(context, rig)
        action = retarget.retarget(context, s.source, rig, 1, s.key_step, s.in_place)
        fit(context, s, *action.frame_range)
        return f'Copied {round(action.frame_range[1])} frames'


class FIGDENPRO_OT_import(Base, Operator, ImportHelper):
    """Import motion capture and copy it onto the character"""
    bl_idname = 'figden_pro.import_motion'
    bl_label = 'Import BVH / FBX'

    filter_glob: StringProperty(default='*.bvh;*.fbx', options={'HIDDEN'})

    def run(self, context, s):
        rig = need_rig(context, s)
        prepare(context, rig)
        source, new, actions = retarget.import_file(context, self.filepath)
        try:
            action = retarget.retarget(context, source, rig, 1, s.key_step, s.in_place)
        finally:
            if s.keep_source:
                s.source = source
            else:
                retarget.cleanup(new, actions)
            rigging.select_only(context, [rig], rig)
        fit(context, s, *action.frame_range)
        return f'Imported {round(action.frame_range[1])} frames'


class FIGDENPRO_OT_action(Base, Operator):
    """Assign an Action from this file. Its bone names must match this rig"""
    bl_idname = 'figden_pro.apply_action'
    bl_label = 'Assign Action'

    def run(self, context, s):
        rig = need_rig(context, s)
        if not s.action:
            raise ValueError('Choose an Action')
        solver.assign_action(rig, s.action)
        fit(context, s, *s.action.frame_range)


class FIGDENPRO_OT_pose_mode(Base, Operator):
    """Select the rig and start posing"""
    bl_idname = 'figden_pro.pose_mode'
    bl_label = 'Pose Mode'

    def run(self, context, s):
        rig = need_rig(context, s)
        rigging.select_only(context, [rig], rig)
        bpy.ops.object.mode_set(mode='POSE')


class FIGDENPRO_OT_key_pose(Base, Operator):
    """Key every bone at the current frame"""
    bl_idname = 'figden_pro.key_pose'
    bl_label = 'Key Full Pose'

    def run(self, context, s):
        rig = need_rig(context, s)
        frame = context.scene.frame_current
        paths = {'QUATERNION': 'rotation_quaternion', 'AXIS_ANGLE': 'rotation_axis_angle'}
        for pb in rig.pose.bones:
            for path in ('location', paths.get(pb.rotation_mode, 'rotation_euler'), 'scale'):
                pb.keyframe_insert(path, frame=frame, group=pb.name)
        return f'Keyed {len(rig.pose.bones)} bones at frame {frame}'


class FIGDENPRO_OT_reset_pose(Base, Operator):
    """Detach the current Action and return every bone to its rest pose"""
    bl_idname = 'figden_pro.reset_pose'
    bl_label = 'Reset Pose'

    def run(self, context, s):
        rig = need_rig(context, s)
        if rig.animation_data:
            rig.animation_data.action = None
        for pb in rig.pose.bones:
            pb.matrix_basis.identity()


class FIGDENPRO_OT_add_ik(Base, Operator):
    """Add IK handles for hands and feet, with elbow and knee pointers"""
    bl_idname = 'figden_pro.add_ik'
    bl_label = 'Add IK Controls'

    def run(self, context, s):
        controls.add_ik(context, need_rig(context, s))
        return 'IK controls added'


class FIGDENPRO_OT_switch(Base, Operator):
    """Switch between IK and FK while keeping the current pose"""
    bl_idname = 'figden_pro.switch_ik'
    bl_label = 'Switch IK / FK'

    ik: BoolProperty(name='IK')

    def run(self, context, s):
        rig = need_rig(context, s)
        (controls.to_ik if self.ik else controls.to_fk)(context, rig)


class FIGDENPRO_OT_remove_ik(Base, Operator):
    """Remove the IK controls and keep the pose"""
    bl_idname = 'figden_pro.remove_ik'
    bl_label = 'Remove IK'

    def run(self, context, s):
        controls.remove_ik(context, need_rig(context, s))


# -- Panels --------------------------------------------------------------------
class Tab:
    bl_space_type = 'VIEW_3D'
    bl_region_type = 'UI'
    bl_category = 'FIGDEN Studio'


def columns(context, size):
    """How many pictures fit side by side. More when the sidebar is made wider."""
    region = context.region
    width = region.width / context.preferences.system.ui_scale if region else 260
    return max(2, int((width - 30) // size))


class FIGDENPRO_PT_main(Tab, Panel):
    bl_label = 'Character'
    bl_idname = 'FIGDENPRO_PT_main'

    def draw(self, context):
        s = context.scene.figden_pro_settings
        col = self.layout.column()
        row = col.row(align=True)
        row.prop(s, 'character', text='')
        row.operator('figden_pro.detect_character', text='', icon='EYEDROPPER')
        mesh, rig = chosen(context, s)
        if mesh and not rig and mesh == default_cube(context.scene):
            mesh = None
        if rig:
            missing = rigmap.missing_slots(rigmap.get_map(rig))
            if missing:
                col.label(text=f'{len(missing)} body parts not recognised', icon='ERROR')
            else:
                col.label(text=f'{rig.name}: ready', icon='CHECKMARK')
            col.operator('figden_pro.bind_mesh', icon='MOD_ARMATURE')
        elif mesh:
            col.label(text=f'{mesh.name}: no rig yet', icon='INFO')
            big = col.column()
            big.scale_y = 1.4
            big.operator('figden_pro.create_rig', icon='ARMATURE_DATA')
        else:
            col.label(text='Start here: click a portrait below', icon='INFO')
            col.label(text='or select your own character')


class FIGDENPRO_PT_cast(Tab, Panel):
    bl_label = 'Characters'
    bl_idname = 'FIGDENPRO_PT_cast'

    def draw(self, context):
        s = context.scene.figden_pro_settings
        col = self.layout.column()
        grid = col.grid_flow(row_major=True, columns=3, even_columns=True, even_rows=True)
        for key, info in cast.meta().get('cast', {}).items():
            cell = grid.column(align=True)
            icon = picture('CAST_' + key)
            if icon:
                cell.template_icon(icon_value=icon, scale=5)
            cell.operator('figden_pro.add_character', text=info['label']).person = key
        col.prop(s, 'dressed')
        rig = chosen(context, s)[1]
        if rig and rig.get('figden_character'):
            col.label(text='Face')
            grid = col.grid_flow(row_major=True, columns=3, even_columns=True, align=True)
            for key, label, _ in cast.FACES:
                grid.operator('figden_pro.set_face', text=label).face = key
            row = col.row(align=True)
            row.operator('figden_pro.auto_blink').talk = False
            row.operator('figden_pro.auto_blink', text='Blink and Talk').talk = True


class FIGDENPRO_PT_person(Tab, Panel):
    bl_label = 'Create a Person'
    bl_options = {'DEFAULT_CLOSED'}

    def draw(self, context):
        s = context.scene.figden_pro_settings
        col = self.layout.column()
        col.operator('figden_pro.random_person', icon='ADD')
        rig = chosen(context, s)[1]
        if not shaping.supported(rig):
            col.label(text='Or add a character above, then shape it here', icon='INFO')
            if rig and rig.get('figden_character'):
                col.label(text='This one is from an older version')
        else:
            p = rig.figden_pro_person
            row = col.row(align=True)
            row.scale_y = 1.4
            row.operator('figden_pro.surprise', text='New Face', icon='FILE_REFRESH').only = ''
            row.operator('figden_pro.look_at_face', text='', icon='ZOOM_IN')
            row.operator('figden_pro.reset_person', text='', icon='LOOP_BACK')
            box = col.box().column(align=True)
            box.prop(p, 'years', slider=True)
            grid = box.grid_flow(row_major=True, columns=4, even_columns=True, align=True)
            for name, years in ages.PRESETS:
                grid.operator('figden_pro.set_age', text=name).years = years
            row = col.row(align=True)
            row.prop(p, 'number')
            row.operator('figden_pro.use_number', text='', icon='CHECKMARK')
            col.prop(s, 'roots')
            col.prop(s, 'variety', slider=True)
            grid = col.grid_flow(row_major=True, columns=4, even_columns=True, align=True)
            for tab in PERSON_TABS:
                grid.prop_enum(s, 'person_tab', tab[0])
            child = p.years < 15
            ready = shaping.LOOKS if s.person_tab == 'MAKEUP' else limbs.SHAPES if s.person_tab == 'LIMBS' else shaping.PARTS.get(s.person_tab, ())
            if ready:
                grid = col.grid_flow(row_major=True, columns=3, even_columns=True, align=True)
                for name in ready:
                    op = grid.operator('figden_pro.face_part', text=name)
                    op.tab, op.part = s.person_tab, name
            sub = col.column(align=True)
            if s.person_tab == 'LOOK':
                sub = col.column()
                for name in ('photo', 'skin', 'hair_style', 'hair', 'hair_color', 'beard', 'glasses', 'eyes', 'eye_color'):
                    if (name != 'hair_color' or p.hair == 'CUSTOM') and (name != 'eye_color' or p.eyes == 'CUSTOM') \
                            and (name != 'beard' or not child):
                        sub.prop(p, name)
            elif s.person_tab == 'MAKEUP':
                for name, (_, _, color, _) in shaping.MAKEUP.items():
                    row = sub.row(align=True)
                    row.prop(p, name, slider=True)
                    if isinstance(color, str):
                        part = row.row(align=True)
                        part.ui_units_x = 2
                        part.prop(p, color, text='')
            elif s.person_tab == 'LIMBS':
                group = ''
                for name, (_, title, _) in limbs.SLIDERS.items():
                    if title != group:
                        group = title
                        sub.label(text=title)
                    sub.prop(p, name, slider=True)
            elif s.person_tab == 'MIX':
                for name in shaping.GROUPS['MIX']:
                    sub.prop(p, name, slider=True)
            if s.person_tab == 'BODY':
                sub.prop(p, 'height', slider=True)
            for item in shaping.sliders():
                if item['tab'] == s.person_tab and not (child and item['id'] in ('muscle', 'hips')):
                    sub.prop(p, item['id'], slider=True)
            title = next(tab[1] for tab in PERSON_TABS if tab[0] == s.person_tab)
            col.operator('figden_pro.surprise', text=f'Change Only {title}', icon='FILE_REFRESH').only = s.person_tab
            if s.person_tab in ('BODY', 'LIMBS') or ages.chosen(rig):
                col.operator('figden_pro.fit_again', icon='MOD_CLOTH')
            row = col.row(align=True)
            row.prop(s, 'person_name', text='')
            row.operator('figden_pro.save_person', text='Save', icon='FILE_TICK')
        for name in shaping.people():
            row = col.row(align=True)
            row.operator('figden_pro.my_person', text=name, icon='USER').person = name
            row.operator('figden_pro.forget_person', text='', icon='X').person = name


class FIGDENPRO_PT_mine(Tab, Panel):
    bl_label = 'My Characters and Props'

    def draw(self, context):
        s = context.scene.figden_pro_settings
        col = self.layout.column()
        col.operator('figden_pro.add_pack', icon='IMPORT')
        if not LIBRARY:
            col.label(text='ZIP, RAR, FBX, GLB, OBJ or BLEND')
            return
        row = col.row(align=True)
        row.prop(s, 'pack', text='')
        row.operator('figden_pro.remove_pack', text='', icon='X')
        licence = ((DETAILS.get(s.pack) or {}).get('credit') or {}).get('licence')
        col.operator('figden_pro.pack_credit', text=f'Licence: {licence}' if licence else 'Licence not noted yet',
                     icon='CHECKMARK' if licence else 'ERROR')
        pictures = PICTURES.get('mine')
        grid = col.grid_flow(row_major=True, columns=3, even_columns=True, even_rows=True, align=True)
        for name in LIBRARY.get(s.pack, ()):
            cell = grid.column(align=True)
            key = f'{s.pack}/{name}'
            icon = pictures[key].icon_id if pictures is not None and key in pictures else 0
            if icon:
                cell.template_icon(icon_value=icon, scale=4.5)
            op = cell.operator('figden_pro.add_my_character', text=name)
            op.pack, op.person = s.pack, name


class FIGDENPRO_PT_scenery(Tab, Panel):
    bl_label = 'Scenery'
    bl_options = {'DEFAULT_CLOSED'}

    def draw(self, context):
        grid = self.layout.grid_flow(row_major=True, columns=columns(context, 110), even_columns=True, even_rows=True)
        for key, (label, _, _) in scenery.ITEMS.items():
            cell = grid.column(align=True)
            icon = picture('SCENE_' + key)
            if icon:
                cell.template_icon(icon_value=icon, scale=4)
            cell.operator('figden_pro.add_scenery', text=label).item = key


class FIGDENPRO_PT_animate(Tab, Panel):
    bl_idname = 'FIGDENPRO_PT_animate'
    bl_label = 'Animate'

    def draw(self, context):
        s = context.scene.figden_pro_settings
        col = self.layout.column()
        col.row().prop(s, 'click', expand=True)
        col.row().prop(s, 'playback', expand=True)
        col.prop(s, 'speed', text='Motion Speed')
        big = col.column()
        big.scale_y = 1.4
        playing = getattr(context.screen, 'is_animation_playing', False)
        big.operator('screen.animation_play', text='Stop' if playing else 'Play', icon='PAUSE' if playing else 'PLAY')
        col.prop(s, 'find', text='', icon='VIEWZOOM')
        word = s.find.strip().lower()
        if not word:
            col.grid_flow(row_major=True, columns=3, even_columns=True, align=True).prop(s, 'category', expand=True)
        grid = col.grid_flow(row_major=True, columns=2, even_columns=True, align=True)
        grid.scale_y = 1.25
        any_found = False
        for m in motions.LIBRARY.values():
            if f' {word}' in f' {m.label} {m.info} {m.category}'.lower() if word else m.category == s.category:
                any_found = True
                grid.operator('figden_pro.do_motion', text=m.label).motion = m.key
        if not any_found:
            col.label(text='No motion with this word')


class FIGDENPRO_PT_motion(Tab, Panel):
    bl_label = 'Motion Settings'
    bl_parent_id = 'FIGDENPRO_PT_animate'
    bl_options = {'DEFAULT_CLOSED'}

    def draw(self, context):
        s = context.scene.figden_pro_settings
        sub = self.layout.column(align=True)
        sub.prop(s, 'intensity', slider=True)
        sub.prop(s, 'bpm', text='Music BPM')
        sub.prop(s, 'cycles')
        sub.prop(s, 'key_step')
        col = self.layout.column()
        col.prop(s, 'contact')
        row = col.row()
        row.prop(s, 'mirror')
        row.prop(s, 'travel')
        col.prop(s, 'fit_timeline')
        col.operator('figden_pro.apply_motion', text='Apply Again', icon='FILE_REFRESH')


class FIGDENPRO_PT_quick(Tab, Panel):
    bl_label = 'Ready-Made Scenes'

    def draw(self, context):
        s = context.scene.figden_pro_settings
        col = self.layout.column()
        col.prop(s, 'scene', text='')
        if s.scene == 'CUSTOM':
            col.prop(s, 'script', text='')
            col.label(text='Example: walk 4, wave, dance, bow')
        else:
            col.label(text=quick.SCRIPTS[s.scene])
        big = col.column()
        big.scale_y = 1.5
        big.operator('figden_pro.quick_animate', icon='PLAY')


class FIGDENPRO_PT_wardrobe(Tab, Panel):
    bl_idname = 'FIGDENPRO_PT_wardrobe'
    bl_label = 'Wardrobe'

    def draw(self, context):
        s = context.scene.figden_pro_settings
        rig = chosen(context, s)[1]
        worn = wardrobe.garments(rig) if rig else []
        on = {o[wardrobe.TAG] for o in worn}
        col = self.layout.column()
        row = col.row()
        row.scale_y = 1.2
        row.prop(s, 'who', expand=True)
        if worn:
            box = col.box().column(align=True)
            for o in worn:
                row = box.row(align=True)
                style = wardrobe.style_of(o)
                row.label(text=style.label if style else o.name, icon='MATCLOTH')
                row.operator('figden_pro.take_off', text='', icon='X').garment = o.name
            box.operator('figden_pro.take_off', text='Take Everything Off').garment = ''
        if any(wardrobe.cloth_modifier(o) for o in worn):
            col.operator('figden_pro.bake_cloth', icon='PHYSICS')
        col.row().prop(s, 'wear_what', expand=True)
        if s.wear_what == 'OUTFITS':
            col.grid_flow(row_major=True, columns=4, even_columns=True, align=True).prop(s, 'outfit_group', expand=True)
            col.operator('figden_pro.any_outfit', icon='FILE_REFRESH')
            grid = col.grid_flow(row_major=True, columns=columns(context, 110), even_columns=True, even_rows=True)
            for key, (label, who, _, group) in styles.OUTFITS.items():
                if group == s.outfit_group and s.who in who:
                    cell = grid.column(align=True)
                    icon = picture(f'OUTFIT_{key}_{s.who}')
                    if icon:
                        cell.template_icon(icon_value=icon, scale=6.4)
                    cell.operator('figden_pro.wear_outfit', text=label).outfit = key
        else:
            col.grid_flow(row_major=True, columns=2, even_columns=True, align=True).prop(s, 'part', expand=True)
            grid = col.grid_flow(row_major=True, columns=columns(context, 110), even_columns=True, even_rows=True)
            for style in styles.listing(s.part, s.who):
                cell = grid.column(align=True)
                icon = picture(style.key)
                if icon:
                    cell.template_icon(icon_value=icon, scale=5)
                cell.operator('figden_pro.wear', text=style.label,
                              depress=style.key in on).style = style.key


class FIGDENPRO_PT_tailor(Tab, Panel):
    bl_label = 'Fit, Color and Fabric'
    bl_parent_id = 'FIGDENPRO_PT_wardrobe'
    bl_options = {'DEFAULT_CLOSED'}

    def draw(self, context):
        s = context.scene.figden_pro_settings
        col = self.layout.column()
        col.prop(s, 'physics')
        sub = col.column(align=True)
        sub.prop(s, 'looseness')
        sub.prop(s, 'length')
        col.prop(s, 'fabric', text='')
        row = col.row()
        row.prop(s, 'own_color')
        sub = row.row()
        sub.active = s.own_color
        sub.prop(s, 'color', text='')
        col.operator('figden_pro.refit', icon='FILE_REFRESH')


class FIGDENPRO_PT_own(Tab, Panel):
    bl_label = 'My Own Clothing'
    bl_parent_id = 'FIGDENPRO_PT_wardrobe'
    bl_options = {'DEFAULT_CLOSED'}

    def draw(self, context):
        s = context.scene.figden_pro_settings
        col = self.layout.column()
        col.prop(s, 'own_type', text='')
        col.prop(s, 'resize')
        col.operator('figden_pro.import_clothing', icon='IMPORT')
        col.operator('figden_pro.fit_clothing', icon='MOD_SHRINKWRAP')


class FIGDENPRO_PT_mapping(Tab, Panel):
    bl_label = 'Bone Mapping'
    bl_parent_id = 'FIGDENPRO_PT_main'
    bl_options = {'DEFAULT_CLOSED'}

    @classmethod
    def poll(cls, context):
        return chosen(context, context.scene.figden_pro_settings)[1] is not None

    def draw(self, context):
        rig = chosen(context, context.scene.figden_pro_settings)[1]
        col = self.layout.column(align=True)
        if not rig.figden_pro_bones:
            col.operator('figden_pro.edit_mapping', icon='BONE_DATA')
            return
        for item in rig.figden_pro_bones:
            row = col.split(factor=.38, align=True)
            optional = item.name in rigmap.OPTIONAL
            row.label(text=item.name.replace('_', ' ').capitalize(),
                      icon='NONE' if item.bone or optional else 'ERROR')
            row.prop_search(item, 'bone', rig.data, 'bones', text='')
        col.operator('figden_pro.reset_mapping', icon='LOOP_BACK')


class FIGDENPRO_PT_sequence(Tab, Panel):
    bl_label = 'Sequence'
    bl_options = {'DEFAULT_CLOSED'}

    def draw(self, context):
        s = context.scene.figden_pro_settings
        rig = chosen(context, s)[1]
        col = self.layout.column()
        strips = sorted((x for t in sequence.tracks(rig) for x in t.strips),
                        key=lambda x: x.frame_start) if rig else []
        for x in strips:
            col.label(text=f'{x.name}   {round(x.frame_start)} - {round(x.frame_end)}',
                      icon='ACTION')
        if not strips:
            col.label(text='Add motions to build a sequence')
        col.prop(s, 'fade')
        col.operator('figden_pro.sequence_add', text='Add Last Motion Again', icon='ADD')
        if strips:
            if rig.animation_data.action:
                col.label(text='Hidden by the active Action', icon='ERROR')
                col.operator('figden_pro.reset_pose', text='Show Sequence', icon='HIDE_OFF')
            row = col.row(align=True)
            row.operator('figden_pro.sequence_remove', icon='REMOVE')
            row.operator('figden_pro.sequence_clear', icon='TRASH')


class FIGDENPRO_PT_capture(Tab, Panel):
    bl_label = 'Motion Capture'
    bl_options = {'DEFAULT_CLOSED'}

    def draw(self, context):
        s = context.scene.figden_pro_settings
        col = self.layout.column()
        col.operator('figden_pro.import_motion', icon='IMPORT')
        col.prop(s, 'in_place')
        col.prop(s, 'keep_source')
        col.separator()
        col.label(text='From a rig in this scene')
        col.prop(s, 'source', text='')
        col.operator('figden_pro.retarget', icon='COPYDOWN')
        col.separator()
        col.label(text='From an Action in this file')
        col.prop(s, 'action', text='')
        col.operator('figden_pro.apply_action', icon='ACTION')


class FIGDENPRO_PT_pose(Tab, Panel):
    bl_label = 'Pose and IK'
    bl_options = {'DEFAULT_CLOSED'}

    def draw(self, context):
        rig = chosen(context, context.scene.figden_pro_settings)[1]
        col = self.layout.column()
        row = col.row(align=True)
        row.operator('figden_pro.pose_mode', icon='POSE_HLT')
        row.operator('figden_pro.reset_pose', icon='LOOP_BACK')
        col.operator('figden_pro.key_pose', icon='KEY_HLT')
        col.separator()
        if rig and controls.has_ik(rig):
            row = col.row(align=True)
            row.operator('figden_pro.switch_ik', text='Use IK').ik = True
            row.operator('figden_pro.switch_ik', text='Use FK').ik = False
            col.operator('figden_pro.remove_ik', icon='X')
        else:
            col.operator('figden_pro.add_ik', icon='CON_KINEMATIC')


class FIGDENPRO_OT_manual(Base, Operator):
    """Open the manual. It is part of the add-on and needs no internet"""
    bl_idname = 'figden_pro.manual'
    bl_label = 'Open Manual'
    bl_options = {'REGISTER'}

    def run(self, context, s):
        support.open_manual()


class FIGDENPRO_OT_support(Base, Operator):
    """Copy the versions and the last error, to paste into a message to support. No names of files or folders"""
    bl_idname = 'figden_pro.support_report'
    bl_label = 'Copy Support Report'
    bl_options = {'REGISTER'}

    def run(self, context, s):
        context.window_manager.clipboard = support.report(context)
        return 'Copied. Paste it into your message to support'


def draw_help(layout):
    col = layout.column()
    col.operator('figden_pro.manual', icon='HELP')
    col.operator('figden_pro.support_report', icon='COPYDOWN')
    if support.EMAIL:
        col.label(text=support.EMAIL, icon='URL')
    if support.WEBSITE:
        col.operator('wm.url_open', text='Website', icon='URL').url = support.WEBSITE
    col.label(text=f'Version {support.version()}. GNU GPL 3 or later')
    col.label(text='What you make with it is yours')


class FIGDENPRO_PT_help(Tab, Panel):
    bl_label = 'Help'
    bl_options = {'DEFAULT_CLOSED'}

    def draw(self, context):
        draw_help(self.layout)


class FIGDENPRO_Preferences(AddonPreferences):
    bl_idname = __name__

    def draw(self, context):
        self.layout.label(text='In the 3D view press N and open the FIGDEN Studio tab', icon='INFO')
        draw_help(self.layout)


CLASSES = (FIGDENPRO_Preferences, FIGDENPRO_OT_manual, FIGDENPRO_OT_support, FIGDENPRO_BoneSlot, shaping.FIGDENPRO_Person, FIGDENPRO_Settings, FIGDENPRO_OT_detect, FIGDENPRO_OT_rig, FIGDENPRO_OT_bind,
           FIGDENPRO_OT_quick, FIGDENPRO_OT_do_motion, FIGDENPRO_OT_outfit, FIGDENPRO_OT_any_outfit, FIGDENPRO_OT_wear,
           FIGDENPRO_OT_refit, FIGDENPRO_OT_fit_own, FIGDENPRO_OT_import_clothes,
           FIGDENPRO_OT_take_off, FIGDENPRO_OT_bake, FIGDENPRO_OT_character, FIGDENPRO_OT_add_pack, FIGDENPRO_OT_credit, FIGDENPRO_OT_scenery, FIGDENPRO_OT_my_character,
           FIGDENPRO_OT_remove_pack, FIGDENPRO_OT_face,
           FIGDENPRO_OT_blink, FIGDENPRO_OT_surprise, FIGDENPRO_OT_use_number, FIGDENPRO_OT_face_part, FIGDENPRO_OT_set_age, FIGDENPRO_OT_look_at_face, FIGDENPRO_OT_random_person,
           FIGDENPRO_OT_reset_person, FIGDENPRO_OT_fit_again,
           FIGDENPRO_OT_save_person, FIGDENPRO_OT_my_person, FIGDENPRO_OT_forget_person,
           FIGDENPRO_OT_edit_map, FIGDENPRO_OT_reset_map, FIGDENPRO_OT_motion, FIGDENPRO_OT_seq_add,
           FIGDENPRO_OT_seq_undo, FIGDENPRO_OT_seq_clear, FIGDENPRO_OT_retarget, FIGDENPRO_OT_import,
           FIGDENPRO_OT_action, FIGDENPRO_OT_pose_mode, FIGDENPRO_OT_key_pose, FIGDENPRO_OT_reset_pose,
           FIGDENPRO_OT_add_ik, FIGDENPRO_OT_switch, FIGDENPRO_OT_remove_ik, FIGDENPRO_PT_main,
           FIGDENPRO_PT_mapping, FIGDENPRO_PT_cast, FIGDENPRO_PT_person, FIGDENPRO_PT_mine, FIGDENPRO_PT_scenery, FIGDENPRO_PT_animate, FIGDENPRO_PT_motion, FIGDENPRO_PT_quick,
           FIGDENPRO_PT_wardrobe, FIGDENPRO_PT_tailor, FIGDENPRO_PT_own, FIGDENPRO_PT_sequence, FIGDENPRO_PT_capture,
           FIGDENPRO_PT_pose, FIGDENPRO_PT_help)


def register():
    for cls in CLASSES:
        bpy.utils.register_class(cls)
    bpy.types.Scene.figden_pro_settings = PointerProperty(type=FIGDENPRO_Settings)
    bpy.types.Object.figden_pro_person = PointerProperty(type=shaping.FIGDENPRO_Person)
    bpy.types.Object.figden_pro_bones = CollectionProperty(type=FIGDENPRO_BoneSlot)
    PICTURES['all'] = found = bpy.utils.previews.new()
    folder = os.path.join(os.path.dirname(__file__), 'thumbnails')
    for key in [*styles.STYLES, *(f'OUTFIT_{k}_{w}' for k, o in styles.OUTFITS.items() for w in o[1]), *('CAST_' + k for k in cast.meta().get('cast', {})),
                *('SCENE_' + k for k in scenery.ITEMS)]:
        path = os.path.join(folder, key + '.png')
        if os.path.isfile(path):
            found.load(key, path, 'IMAGE')
    refresh_library()


def unregister():
    while PICTURES:
        bpy.utils.previews.remove(PICTURES.popitem()[1])
    del bpy.types.Object.figden_pro_bones
    del bpy.types.Object.figden_pro_person
    del bpy.types.Scene.figden_pro_settings
    for cls in reversed(CLASSES):
        bpy.utils.unregister_class(cls)
