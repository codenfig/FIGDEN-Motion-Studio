"""Run with a Python that has the bpy module:  MPFB_DATA=.../mpfb/data python tests/test_addon.py"""
import tempfile, traceback
from math import degrees
from fixtures import *

RIGS = ('standard/rig.default', 'standard/rig.game_engine', 'standard/rig.cmu_mb',
        'standard/rig.mixamo', 'standard/rig.mixamo_unity', 'rigify/rig.human')
ops = lambda: bpy.ops.figden_pro
S = lambda: bpy.context.scene.figden_pro_settings


def start(rig='standard/rig.game_engine', weights=None):
    f = fresh()
    ob, c = human(True)
    S().character = r = mpfb_rig(rig, ob, c, weights)
    return f, ob, r


def pick(f, key, **kw):
    m = f.motions.LIBRARY[key]
    S().category, S().motion = m.category, key
    for k, v in kw.items():
        setattr(S(), k, v)


def at(rig, frame, bone, tail=False):
    bpy.context.scene.frame_set(frame)
    b = rig.pose.bones[bone]
    return rig.matrix_world @ (b.tail if tail else b.head)


def curves(action):
    if hasattr(action, 'layers') and action.layers:
        return [c for l in action.layers for s in l.strips for b in s.channelbags for c in b.fcurves]
    return list(action.fcurves)


def test_every_rig_is_recognised():
    for name in RIGS:
        f, ob, r = start(name)
        m = f.rigmap.get_map(r)
        assert not f.rigmap.missing_slots(m), (name, f.rigmap.missing_slots(m))
        assert r.data.bones[m['hand.L']].head_local.x > 0
        assert len(set(m.values())) == len(m), name
        if 'cmu' not in name:
            assert len(f.rigmap.find_fingers(r)) == 24, (name, len(f.rigmap.find_fingers(r)))


def test_every_motion_on_every_rig():
    for name in RIGS:
        f, ob, r = start(name)
        for key, m in f.motions.LIBRARY.items():
            pick(f, key, cycles=2)
            assert ops().apply_motion() == {'FINISHED'}
            a = r.animation_data.action
            s, e = map(round, a.frame_range)
            if m.loop:      # first and last frame must match, or the loop pops
                for b in ('head', 'hand.L', 'hand.R', 'foot.L'):
                    bone = f.rigmap.get_map(r)[b]
                    d = (at(r, s, bone, True) - at(r, e, bone, True)).length
                    assert d < 2e-3, (name, key, b, d)
            for c in curves(a):
                assert all(abs(k.co[1]) < 50 for k in c.keyframe_points)
    assert len([a for a in bpy.data.actions if a.name.startswith('FIGDEN')]) == 1


def test_planted_feet_do_not_slide_or_sink():
    f, ob, r = start()
    ground = min(r.data.bones[b].tail_local.z for b in ('ball_l', 'ball_r'))
    for key in ('WALK', 'STAGE_WALK', 'MARCH', 'SNEAK', 'RUN', 'STROLL', 'POWER_WALK', 'HEAVY_WALK', 'CARRY_A_BOX', 'OLD_PERSON_WALK'):
        pick(f, key, cycles=2, travel=True, key_step=1)
        ops().apply_motion()
        a, e = map(round, r.animation_data.action.frame_range)
        ball = [at(r, i, 'ball_l') for i in range(a, e + 1)]
        rest = r.data.bones['ball_l'].head_local.z
        slide = [(p - q).to_2d().length for p, q in zip(ball, ball[1:])
                 if abs(p.z - rest) < .002 and abs(q.z - rest) < .002]
        assert len(slide) > 4, (key, len(slide))
        slide.sort()
        assert slide[int(len(slide) * .8)] < .006, (key, slide[-5:])
        assert min(p.z for p in ball) > rest - .012, (key, min(p.z for p in ball) - rest)
        assert ball[-1].y < ball[0].y - (.5 if key == 'OLD_PERSON_WALK' else 1), key      # really moved forward


def test_mirror_and_axes():
    f, ob, r = start()
    pick(f, 'POINT'); ops().apply_motion()
    a = at(r, 30, 'hand_r')
    assert a.y < -.35 and a.x < 0, a
    S().mirror = True; ops().apply_motion()
    b = at(r, 30, 'hand_l')
    assert abs(b.x + a.x) < .02 and abs(b.y - a.y) < .02, (a, b)


def test_bpm_sets_length():
    f, ob, r = start()
    pick(f, 'HEAD_NOD', bpm=120, cycles=4, mirror=False)      # 8 beats at 120 BPM = 4 s
    ops().apply_motion()
    e = r.animation_data.action.frame_range
    assert abs((e[1] - e[0]) / bpy.context.scene.render.fps - 4) < .05


def test_rotated_scaled_rig():
    """Mixamo FBX files arrive Y-up, scaled to 0.01 and with Euler bones."""
    f, ob, r = start('standard/rig.mixamo')
    from mathutils import Matrix
    r.data.transform(Matrix.Rotation(-1.5707963, 4, 'X')); r.data.transform(Matrix.Scale(100, 4))
    r.rotation_euler.x = 1.5707963; r.scale = (.01,) * 3
    for pb in r.pose.bones: pb.rotation_mode = 'XYZ'
    bpy.context.view_layer.update()
    pick(f, 'WALK', cycles=2, travel=True)
    ops().apply_motion()
    p, q = at(r, 1, 'mixamorig:Head'), at(r, bpy.context.scene.frame_end, 'mixamorig:Head')
    assert q.y < p.y - 1.5 and abs(q.z - p.z) < .02 and p.z > 1.2, (p, q)


def test_autorig_and_bind():
    f = fresh(); ob, c = human(True)
    ops().create_rig()
    r = S().character
    assert r.type == 'ARMATURE' and ob.find_armature() == r
    assert r.data.bones['hand.L'].head_local.x > 0 > r.data.bones['hand.R'].head_local.x
    for joint, bone, tol in (('l-shoulder', 'upper_arm.L', .06), ('l-elbow', 'forearm.L', .06),
                             ('l-hand', 'hand.L', .06), ('l-knee', 'shin.L', .06),
                             ('l-ankle', 'foot.L', .06), ('l-upper-leg', 'thigh.L', .06)):
        d = (r.matrix_world @ r.data.bones[bone].head_local - c['joint-' + joint]).length
        assert d < tol, (bone, d)
    assert not ob.data.attributes.get('figden_id')
    names = {b.name for b in r.data.bones}
    assert not f.rigging.unweighted(ob, names)
    # clothing added later
    bpy.ops.mesh.primitive_cylinder_add(radius=.2, depth=.4, location=(0, 0, 1.1))
    shirt = bpy.context.object
    ops().bind_mesh()
    assert shirt.find_armature() == r and not f.rigging.unweighted(shirt, names)
    assert ops().bind_mesh() == {'FINISHED'}


def test_autorig_while_offset_and_lowpoly():
    f = fresh()
    bpy.ops.mesh.primitive_cube_add(scale=(.3, .15, .9), location=(3, 2, .9))
    ob = bpy.context.object
    ops().create_rig()
    r = S().character
    assert abs(r.matrix_world.translation.x - 3) < .01
    pick(f, 'WALK'); ops().apply_motion()
    assert abs(at(r, 1, 'head').x - 3) < .2


def test_ik():
    f, ob, r = start()
    pick(f, 'GROOVE'); ops().apply_motion()
    bpy.context.scene.frame_set(20)
    names = [n for k, n in f.rigmap.get_map(r).items() if k[:4] in ('hand', 'foot', 'fore', 'shin')]
    before = {n: r.pose.bones[n].matrix.copy() for n in names}
    ops().add_ik()
    r.animation_data.action = None
    def drift():
        bpy.context.view_layer.update()
        return max((r.pose.bones[n].head - before[n].to_translation()).length for n in names)
    assert drift() < .012, drift()
    ops().switch_ik(ik=False)
    assert drift() < .012, drift()
    ops().switch_ik(ik=True)
    hand = r.pose.bones['FIGDEN_hand_IK.L']
    goal = r.pose.bones['hand_l'].head + Vector((0, -.05, .1))
    m = hand.matrix.copy(); m.translation = goal; hand.matrix = m
    bpy.context.view_layer.update()
    assert (r.pose.bones['hand_l'].head - goal).length < .01
    ops().remove_ik()
    assert not f.controls.has_ik(r) and 'FIGDEN_hand_IK.L' not in r.data.bones
    # rigs with twist bones are refused with an explanation, not half-converted
    f, ob, r = start('standard/rig.default')
    try: ops().add_ik()
    except RuntimeError as e: assert 'twist' in str(e)
    else: raise AssertionError('expected a refusal')
    assert not any(b.name.startswith('FIGDEN') for b in r.data.bones)


def compare(f, src, dst, frames, tol):
    """Limb directions of both characters must agree in body space."""
    a, b = f.solver.Skeleton(src), f.solver.Skeleton(dst)
    worst = 0
    for i in frames:
        bpy.context.scene.frame_set(i)
        for p, q in (('upper_arm', 'forearm'), ('forearm', 'hand'), ('thigh', 'shin'), ('shin', 'foot')):
            for s in 'LR':
                v = [k.inv @ (r.pose.bones[k.map[f'{q}.{s}']].head - r.pose.bones[k.map[f'{p}.{s}']].head)
                     for k, r in ((a, src), (b, dst))]
                worst = max(worst, degrees(v[0].angle(v[1])))
    assert worst < tol, worst


def test_retarget_between_rigs():
    f, ob, src = start('standard/rig.mixamo')
    pick(f, 'FREESTYLE_GESTURE', cycles=1); ops().apply_motion()
    _, c = human(True)
    dst = mpfb_rig('standard/rig.default', bpy.data.objects['Human'], c)
    S().character, S().source, S().key_step = dst, src, 1
    ops().retarget()
    compare(f, src, dst, range(1, 100, 7), .5)


def test_import_bvh_and_fbx():
    for ext in ('bvh', 'fbx'):
        f, ob, src = start('standard/rig.cmu_mb')
        pick(f, 'WALK', cycles=2, travel=True); ops().apply_motion()
        end = bpy.context.scene.frame_end
        path = os.path.join(tempfile.mkdtemp(), 'clip.' + ext)
        bpy.ops.object.select_all(action='DESELECT')
        src.select_set(True); bpy.context.view_layer.objects.active = src
        if ext == 'bvh':
            bpy.ops.export_anim.bvh(filepath=path, frame_start=1, frame_end=end)
        else:
            bpy.ops.export_scene.fbx(filepath=path, use_selection=True, add_leaf_bones=False)
        dst = mpfb_rig('standard/rig.game_engine', ob, human(True)[1])
        S().character, S().key_step = dst, 1
        objects = set(o.name for o in bpy.data.objects)
        ops().import_motion(filepath=path)
        assert set(o.name for o in bpy.data.objects) == objects, 'import left objects behind'
        assert abs(bpy.context.scene.frame_end - end) <= 1, (bpy.context.scene.frame_end, end)
        compare(f, src, dst, range(1, end, 5), 2)
        assert at(dst, end - 1, 'head').y < at(dst, 1, 'head').y - 1


def test_sequence_continues_without_jumps():
    f, ob, r = start()
    pick(f, 'WALK', cycles=2, travel=True, key_step=2, fade=8); ops().sequence_add()
    pick(f, 'TURN'); ops().sequence_add()
    pick(f, 'WALK', cycles=2); ops().sequence_add()
    pick(f, 'IDLE', cycles=1); ops().sequence_add()
    e = bpy.context.scene.frame_end
    p = [at(r, i, 'pelvis') for i in range(1, e + 1)]
    step = max((a - b).length for a, b in zip(p, p[1:]))
    assert step < .12, step
    assert min(q.y for q in p) < -1.2 and p[-1].y > min(q.y for q in p) + 1, 'did not walk back'
    assert len(f.sequence.tracks(r)) == 4
    ops().sequence_remove(); assert len(f.sequence.tracks(r)) == 3
    ops().sequence_clear(); assert not f.sequence.tracks(r)


def test_manual_mapping_and_messages():
    f, ob, r = start()
    r.data.bones['hand_l'].name = 'mystery'
    pick(f, 'IDLE')
    try: ops().apply_motion()
    except RuntimeError as e: assert 'hand.L' in str(e)
    else: raise AssertionError
    ops().edit_mapping()
    r.figden_pro_bones['hand.L'].bone = 'mystery'
    assert ops().apply_motion() == {'FINISHED'}
    ops().reset_mapping(); assert not r.figden_pro_bones
    f = fresh()
    for op in ('apply_motion', 'sequence_add', 'create_rig', 'quick_animate', 'wear_outfit', 'wear', 'refit', 'do_motion', 'fit_clothing', 'import_clothing',
               'add_character', 'set_face', 'auto_blink',
               'take_off', 'bake_cloth', 'add_ik', 'retarget', 'key_pose'):
        try: getattr(ops(), op)()
        except RuntimeError as e: assert 'Traceback' not in str(e), e
        else: raise AssertionError(op)


def test_pose_tools_and_reload():
    f, ob, r = start()
    ops().pose_mode(); assert r.mode == 'POSE'
    ops().key_pose(); assert r.animation_data.action
    pick(f, 'WAVE_HELLO'); ops().apply_motion()     # must also work from Pose Mode
    ops().reset_pose()
    f.unregister(); f.register()
    assert not f.motions.LIBRARY['WALK'].beats


def test_words_become_actions():
    f = fresh(); q = f.quick
    assert [x[0] for x in q.parse('Walk 3, turn around then WAVE and sing')] == \
        ['WALK', 'TURN', 'WAVE_HELLO', 'SINGING']
    assert q.parse('walk 5')[0][1] == 5
    assert q.parse('dance 8 seconds', 120)[0] == ('GROOVE', 4, 1.0)
    assert q.parse('stage walk')[0][0] == 'STAGE_WALK' and q.parse('shake hands')[0][0] == 'HANDSHAKE'
    assert q.parse('run fast')[0][2] > 1 > q.parse('bow slowly')[0][2]
    for bad in ('', 'walk, fly'):
        try: q.parse(bad)
        except ValueError as e: assert bad == '' or 'fly' in str(e)
        else: raise AssertionError(bad)
    for name, text in q.SCRIPTS.items(): q.parse(text)


def test_one_click_from_bare_mesh():
    f = fresh(); ob, c = human(True)
    for scene in ('RAP_SHOW', 'SNEAKY'):
        S().scene = scene
        assert ops().quick_animate() == {'FINISHED'}
    r = S().character
    assert r.type == 'ARMATURE' and len(f.sequence.tracks(r)) == 3
    assert len([a for a in bpy.data.actions if a.name.startswith('FIGDEN')]) == 3
    e = bpy.context.scene.frame_end
    assert (at(r, 1, 'head') - at(r, e, 'head')).length > 1
    S().scene, S().script = 'CUSTOM', 'jump, bow'
    ops().quick_animate(); assert len(f.sequence.tracks(r)) == 2


def shape_of(o):
    import numpy as np
    e = o.evaluated_get(bpy.context.evaluated_depsgraph_get()); m = e.to_mesh()
    a = np.array([e.matrix_world @ v.co for v in m.vertices]); e.to_mesh_clear()
    return a


def bare_rig(kind, sex=None):
    f = fresh(); ob, c = human(True, sex)
    if kind == 'auto': ops().create_rig()
    else: S().character = mpfb_rig('standard/rig.' + kind, ob, c, 'weights.' + kind)
    return f, ob, S().character


def check_worn(f, r, start, head):
    import numpy as np
    for o in f.wardrobe.garments(r):
        s = shape_of(o)
        assert np.isfinite(s).all() and np.ptp(s, axis=0).max() < start[o.name] * 1.4, o.name
        assert np.abs(s.mean(0) - np.array(head)).max() < 1.8, o.name


def test_catalogue():
    from figden_motion_studio_pro import styles
    assert len(styles.STYLES) >= 40
    folder = os.path.join(os.path.dirname(styles.__file__), 'thumbnails')
    for w in 'MW':
        assert len([s for s in styles.STYLES.values() if w in s.who]) >= 40
        for p in styles.PARTS: assert styles.listing(p[0], w), (w, p)
        assert len([o for o in styles.OUTFITS.values() if w in o[1]]) >= 85
    assert len(styles.OUTFITS) >= 100 and len({o[0] for o in styles.OUTFITS.values()}) == len(styles.OUTFITS)
    for k, (_, who, items, group) in styles.OUTFITS.items():
        got = [styles.STYLES[styles.item(i)[0]] for i in items]
        slots = [x for s in got for x in s.slots]
        assert len(slots) == len(set(slots)) and {'upper', 'lower', 'feet'} <= set(slots), k
        assert all(set(who) <= set(s.who) for s in got) and group in dict(styles.GROUPS), k
        for w in who: assert os.path.getsize(f'{folder}/OUTFIT_{k}_{w}.png') > 5000, k
    drawn = {n[:-5] for n in os.listdir(os.path.join(folder, '..', 'tailoring'))}
    assert drawn == {k for k, d in styles.DETAILS.items() if d}, drawn ^ set(styles.DETAILS)
    for k in styles.STYLES: assert os.path.getsize(f'{folder}/{k}.png') > 1500, k


def test_every_style_on_men_and_women():
    """Each one is well formed, sits on its own body part, and survives a fast dance."""
    import numpy as np
    from figden_motion_studio_pro import styles
    for sex, who, kind in (('male', 'M', 'game_engine'), ('female', 'W', 'default')):
        f, ob, r = bare_rig(kind, sex); W = f.wardrobe
        pick(f, 'AFRO_DANCE', cycles=1, travel=False, bpm=120); ops().apply_motion()
        m = f.rigmap.get_map(r); b = lambda n: r.data.bones[m[n]].head_local.z
        for s in [s for s in styles.STYLES.values() if who in s.who]:
            assert ops().wear(style=s.key) == {'FINISHED'}
            o = next(o for o in W.garments(r) if o[W.TAG] == s.key)
            v = np.array([x.co for x in o.data.vertices])
            e = np.array([x.vertices[:] for x in o.data.edges])
            assert np.linalg.norm(v[e[:, 0]] - v[e[:, 1]], axis=1).min() > .0008, s.key
            assert not f.rigging.unweighted(o, {q.name for q in r.data.bones}), s.key
            lo, hi = v[:, 2].min(), v[:, 2].max()
            where = {'UPPER': lo > b('thigh.L') - .18, 'LOWER': hi < b('upper_arm.L') - .1,
                     'FULL': hi > b('upper_arm.L') - .16 and lo < b('thigh.L'),
                     'FEET': hi < b('shin.L') and lo < .03, 'HEAD': lo > b('head') - .03}[s.part]
            if s.kind != 'DRESS' or s.part == 'FULL': assert where, (s.key, s.part, lo, hi)
            start = {o.name: np.ptp(shape_of(o), axis=0).max()}
            for i in range(1, 16): bpy.context.scene.frame_set(i)
            check_worn(f, r, start, at(r, 15, m['head']))
            assert ops().wear(style=s.key) == {'FINISHED'} and not W.garments(r), s.key


def test_outfits_layer_cleanly():
    """Full outfits while running: nothing explodes and inner layers stay under outer ones."""
    import numpy as np
    from mathutils.bvhtree import BVHTree
    from mathutils.kdtree import KDTree
    from figden_motion_studio_pro import styles
    for sex, who in (('male', 'M'), ('female', 'W')):
        f, ob, r = bare_rig('default', sex); W = f.wardrobe
        S().who = who
        pick(f, 'RUN', cycles=2, travel=False); ops().apply_motion()
        for k in [k for k, o in styles.OUTFITS.items() if who in o[1]]:
            assert ops().wear_outfit(outfit=k) == {'FINISHED'}
            worn = W.garments(r)
            assert len(worn) == len(styles.OUTFITS[k][2]), k
            for a in worn:      # rest shape: a jacket must be outside the shirt it covers
                for b in worn:
                    sa, sb = W.style_of(a), W.style_of(b)
                    if sb.order <= sa.order or 'HAT' in (sa.kind, sb.kind) or sa.kind == 'SHOES': continue
                    t = BVHTree.FromPolygons([v.co for v in b.data.vertices], [p.vertices[:] for p in b.data.polygons])
                    count = {}
                    for p in b.data.polygons:
                        for q in p.edge_keys: count[q] = count.get(q, 0) + 1
                    rim = [b.data.vertices[i].co for q, c in count.items() if c == 1 for i in q]
                    kd = KDTree(len(rim)); [kd.insert(q, i) for i, q in enumerate(rim)]; kd.balance()
                    bad = n = 0; hem = min(v.co.z for v in b.data.vertices) + .03
                    for v in a.data.vertices:
                        h, nn, face, d = t.find_nearest(v.co, .04)
                        if h is not None and b.data.polygons[face].material_index == 1: continue      # hoods and collars fold over
                        if v.co.z > hem and h is not None and kd.find(h)[2] > .03: n += 1; bad += (v.co - h).dot(nn) > .004
                    assert n < 30 or bad < n * .12, (k, sa.key, 'through', sb.key, bad, n)
            start = {o.name: np.ptp(shape_of(o), axis=0).max() for o in worn}
            for i in range(1, 25): bpy.context.scene.frame_set(i)
            check_worn(f, r, start, at(r, 24, 'head'))


def test_click_motions():
    f, ob, r = bare_rig('game_engine')
    assert len(f.motions.LIBRARY) >= 250
    assert len({m.label for m in f.motions.LIBRARY.values()}) == len(f.motions.LIBRARY)
    for key, m in f.motions.LIBRARY.items():
        assert ops().do_motion(motion=key) == {'FINISHED'}
    assert r.animation_data.action and not f.sequence.tracks(r)
    S().click = 'ADD'
    for key in ('WALK', 'AFRO_DANCE', 'BOW'): ops().do_motion(motion=key)
    assert [t.strips[0].name for t in f.sequence.tracks(r)] == ['Walk', 'Afro Dance', 'Bow']
    bow = f.sequence.last_strip(r); assert bow.frame_end - bow.frame_start < 100, 'bowed more than once'
    f = fresh(); ob, c = human(True)        # one click on a bare mesh rigs and animates it
    ops().do_motion(motion='WALK')
    assert S().character.type == 'ARMATURE' and S().character.animation_data.action


def test_cloth_really_moves():
    import numpy as np
    f, ob, r = bare_rig('game_engine')
    pick(f, 'GROOVE', cycles=1); ops().apply_motion()
    ops().wear(style='SKIRT')
    o = f.wardrobe.garments(r)[0]; m = f.wardrobe.cloth_modifier(o)
    assert not m.show_viewport and not m.show_render; S().playback = 'LIVE'; assert m.show_viewport
    for i in range(1, 31): bpy.context.scene.frame_set(i)
    a = shape_of(o); m.show_viewport = False; bpy.context.view_layer.update(); b = shape_of(o)
    d = np.linalg.norm(a - b, axis=1)
    assert d.max() > .03 and np.percentile(d, 5) < .01, (d.max(), np.percentile(d, 5))
    assert m.point_cache.frame_end == bpy.context.scene.frame_end


def test_layers_replace_and_undress():
    f, ob, r = bare_rig('default'); W = f.wardrobe
    before = len(ob.data.vertices), len(ob.modifiers), len(ob.vertex_groups)
    objects = len(bpy.data.objects)
    kinds = lambda: sorted(o[W.TAG] for o in W.garments(r))
    for g in ('BLAZER', 'TSHIRT', 'JEANS', 'SHOES', 'BEANIE'): ops().wear(style=g)
    assert kinds() == ['BEANIE', 'BLAZER', 'JEANS', 'SHOES', 'TSHIRT']
    jeans = next(o for o in W.garments(r) if o[W.TAG] == 'JEANS')
    assert any(m.type == 'MASK' for m in jeans.modifiers), 'jeans not hidden under shirt'
    S().looseness, S().own_color, S().color = 1.0, True, (0, 1, 0)
    ops().refit(); assert len(kinds()) == 5
    assert tuple(W.garments(r)[0]['figden_color']) == (0, 1, 0)
    ops().wear(style='GOWN')
    assert kinds() == ['BEANIE', 'BLAZER', 'GOWN', 'SHOES']
    assert f.rigging.detect_character(bpy.context, r)[0] == ob
    ops().take_off(garment='')
    assert not W.garments(r) and not W.proxy_of(r) and len(bpy.data.objects) == objects
    assert (len(ob.data.vertices), len(ob.modifiers), len(ob.vertex_groups)) == before


def tube(name, holes=2):
    bpy.ops.mesh.primitive_cylinder_add(vertices=48, radius=3, depth=8, location=(9, 4, 2),
                                        end_fill_type='NOTHING')
    own = bpy.context.object; own.name = name
    bpy.ops.object.mode_set(mode='EDIT'); bpy.ops.mesh.select_all(action='SELECT')
    bpy.ops.mesh.subdivide(number_cuts=9); bpy.ops.object.mode_set(mode='OBJECT')
    return own


def test_fit_users_own_clothing():
    import numpy as np
    f, ob, r = bare_rig('game_engine'); W = f.wardrobe
    pick(f, 'GROOVE', cycles=1); ops().apply_motion()
    own = tube('Thing'); ops().fit_clothing()       # two openings: recognised as a skirt
    assert own[W.TAG] == 'CUSTOM' and W.cloth_modifier(own)
    s = shape_of(own)
    assert np.abs(s[:, :2]).max() < .6 and .3 < s[:, 2].min() and s[:, 2].max() < 1.2, (s.min(0), s.max(0))
    top = s[s[:, 2] > s[:, 2].max() - .03]
    assert np.ptp(top[:, 0]) < .46, np.ptp(top[:, 0])      # waistband drawn in
    start = {own.name: np.ptp(s, axis=0).max()}
    for i in range(1, 31): bpy.context.scene.frame_set(i)
    check_worn(f, r, start, at(r, 30, 'head'))
    ops().take_off(garment='Thing')
    assert 'Thing' in bpy.data.objects and not own.modifiers
    try: ops().fit_clothing()       # nothing but the rig selected
    except RuntimeError as e: assert 'select the clothing' in str(e)
    else: raise AssertionError
    for name, kind in (('Red Jacket.002', 'TOP'), ('jeans', 'BOTTOM'), ('wedding dress', 'DRESS')):
        o = tube(name); assert W.guess_type(o) == kind
        ops().fit_clothing(); z = shape_of(o)[:, 2].mean()
        assert (z > .95) if kind == 'TOP' else z < 1.0, (name, z)
        ops().take_off(garment=name)


def test_import_clothing_files():
    for ext in ('obj', 'glb', 'fbx', 'blend'):
        f, ob, r = bare_rig('game_engine'); W = f.wardrobe
        o = tube('Imported Skirt'); path = os.path.join(tempfile.mkdtemp(), 'skirt.' + ext)
        bpy.ops.object.select_all(action='DESELECT'); o.select_set(True)
        if ext == 'obj': bpy.ops.wm.obj_export(filepath=path, export_selected_objects=True)
        elif ext == 'glb': bpy.ops.export_scene.gltf(filepath=path, use_selection=True)
        elif ext == 'fbx': bpy.ops.export_scene.fbx(filepath=path, use_selection=True)
        else: bpy.data.libraries.write(path, {o})
        bpy.data.objects.remove(o)
        bpy.context.view_layer.objects.active = None
        assert ops().import_clothing(filepath=path) == {'FINISHED'}, ext
        worn = W.garments(r); assert len(worn) == 1, ext
        s = shape_of(worn[0]); assert .2 < s[:, 2].min() and s[:, 2].max() < 1.25, (ext, s.min(0), s.max(0))


def test_bake_and_new_motion_unbakes():
    f, ob, r = bare_rig('game_engine'); W = f.wardrobe
    pick(f, 'WAVE_HELLO', cycles=1); ops().apply_motion()
    bpy.context.scene.frame_end = 20
    ops().wear(style='SKIRT'); ops().bake_cloth()
    m = W.cloth_modifier(W.garments(r)[0]); assert m.point_cache.is_baked and m.show_viewport
    import numpy as np
    o = W.garments(r)[0]; bpy.context.scene.frame_set(15); a = shape_of(o)
    m.show_viewport = False; b = shape_of(o); m.show_viewport = True
    assert np.abs(a - b).max() > .005, 'the bake holds no movement'
    pick(f, 'WALK'); ops().apply_motion()
    m = W.cloth_modifier(W.garments(r)[0])
    assert not m.show_viewport and not m.point_cache.is_baked and m.point_cache.frame_end == bpy.context.scene.frame_end


def test_characters():
    """Every character arrives rigged, dressed and modest, and can dance, emote and wear hats."""
    import numpy as np
    f = fresh(); C, W = f.cast, f.wardrobe
    people = C.meta()['cast']; assert len(people) >= 10
    for key, info in people.items():
        assert ops().add_character(person=key) == {'FINISHED'}, key
        r = S().character; body = f.rigging.detect_character(bpy.context, r)[0]
        assert body.name.startswith(info['label'] + ' Body') and len(body.data.vertices) == 13380
        assert not f.rigmap.missing_slots(f.rigmap.get_map(r))
        assert sorted(o[W.TAG] for o in W.garments(r)) == sorted(info['outfit']), key
        assert sum(p.material_index == 1 for p in body.data.polygons) > 900, 'underwear missing'
        for o in r.children:
            assert not f.rigging.unweighted(o, {b.name for b in r.data.bones}), o.name
        ops().do_motion(motion='AFRO_DANCE')
        start = {o.name: 2.2 for o in W.garments(r)}
        for i in range(1, 13): bpy.context.scene.frame_set(i)
        check_worn(f, r, start, at(r, 12, 'head'))
        for face, _, want in C.FACES:
            ops().set_face(face=face)
            for o in C.face_meshes(r):
                for n, v in want.items(): assert abs(o.data.shape_keys.key_blocks[n].value - v) < 1e-4
        ops().auto_blink(talk=True)
        assert C.face_meshes(r)[0].data.shape_keys.animation_data.action
    xs = sorted(o.location.x for o in bpy.data.objects if o.get('figden_character'))
    assert min(b - a for a, b in zip(xs, xs[1:])) > .9      # side by side, not on top of each other
    assert os.path.isfile(os.path.join(os.path.dirname(C.__file__), 'thumbnails', 'CAST_ZURI.png'))
    f = fresh(); ops().add_character(person='ZURI'); r = S().character
    assert r.location.length < 1e-6     # the first one stands in the middle
    body = f.rigging.detect_character(bpy.context, r)[0]; b0 = shape_of(body)
    ops().set_face(face='SLEEPY'); bpy.context.view_layer.update()
    assert .008 < np.abs(shape_of(body) - b0).max() < .06       # the lids really travel
    f = fresh(); S().dressed = False; ops().add_character(person='TOBI')
    r = S().character; assert not f.wardrobe.garments(r)
    hair = next(o for o in r.children if o.get('figden_part') == 'hair')
    ops().wear(style='CAP'); assert any(m.type == 'MASK' for m in hair.modifiers)
    ops().take_off(garment=''); assert not any(m.type == 'MASK' for m in hair.modifiers)


def test_character_packs():
    """A messy ZIP: nested, textures with foreign paths, two unrigged people in one file,
    and a rig stored sideways with a one-pose animation."""
    import math, shutil, zipfile
    from mathutils import Matrix
    import numpy as np
    d = tempfile.mkdtemp(); inner = os.path.join(d, 'inner'); os.makedirs(inner)
    def paint(o, name):
        im = bpy.data.images.new(name, 8, 8); im.filepath_raw = os.path.join(d, name + '.png')
        im.file_format = 'PNG'; im.save()
        m = bpy.data.materials.new(name); m.use_nodes = True
        n = m.node_tree.nodes.new('ShaderNodeTexImage'); n.image = im
        m.node_tree.links.new(n.outputs[0], m.node_tree.nodes['Principled BSDF'].inputs[0])
        o.data.materials.append(m)
    def flat(o):        # only the visible body, like a downloaded model
        me = bpy.data.meshes.new_from_object(o.evaluated_get(bpy.context.evaluated_depsgraph_get()))
        o.modifiers.clear(); o.vertex_groups.clear(); o.data = me
    f = fresh()
    for i in (1, 2):
        o, _ = human(True); flat(o); o.name = f'Guy {i:02}'; paint(o, f'Guy {i:02}')
    bpy.ops.export_scene.fbx(filepath=os.path.join(inner, 'Guys.fbx'))
    f, ob, r = bare_rig('game_engine')
    ob.name = 'Turner'; paint(ob, 'Turner'); ob.modifiers.remove(ob.modifiers['Hide helpers'])
    turn = Matrix.Rotation(math.pi / 2, 4, 'Z')
    ob.data.transform(turn); r.data.transform(turn); r.data.update_tag(); r.update_tag()
    bpy.context.view_layer.update()
    top = next(b for b in r.pose.bones if not b.parent)
    top.matrix = turn.inverted() @ top.matrix
    top.rotation_mode = 'QUATERNION'
    bpy.context.view_layer.update()
    q = np.ptp(shape_of(ob), axis=0); assert q[0] > q[1] * 2, q       # looks right, but only thanks to the pose
    for fr in (1, 2): top.keyframe_insert('rotation_quaternion', frame=fr); top.keyframe_insert('location', frame=fr)
    bpy.ops.export_scene.fbx(filepath=os.path.join(inner, 'Turner.fbx'), add_leaf_bones=False)
    with zipfile.ZipFile(os.path.join(d, 'models.zip'), 'w') as z:
        for n in os.listdir(inner): z.write(os.path.join(inner, n), 'stuff/' + n)
    pack = os.path.join(d, 'My Pack.zip')
    with zipfile.ZipFile(pack, 'w') as z:
        z.write(os.path.join(d, 'models.zip'), 'source/models.zip'); z.writestr('readme.txt', 'hi')
        for n in ('Guy 01', 'Guy 02', 'Turner'): z.write(os.path.join(d, n + '.png'), f'textures/{n}.png')
    for n in ('Guy 01', 'Guy 02', 'Turner'): os.remove(os.path.join(d, n + '.png'))
    shutil.rmtree(inner)
    f = fresh(); L = f.library; sc = bpy.context.scene; sc.render.fps = 25; sc.frame_end = 99
    count = lambda: [len(getattr(bpy.data, k)) for k in (*L.KINDS, 'objects', 'scenes', 'worlds')]
    before = count()
    assert ops().add_pack(filepath=pack) == {'FINISHED'}
    assert count() == before, 'left something behind'
    assert (sc.render.fps, sc.frame_end) == (25, 99)
    assert L.packs() == {'My Pack': ['Guy 01', 'Guy 02', 'Turner']} == f.LIBRARY, L.packs()
    os.remove(pack)         # the library stands on its own
    for name in ('Guy 01', 'Guy 02', 'Turner'):
        assert os.path.isfile(L.picture_path('My Pack', name)), name
        assert ops().add_my_character(pack='My Pack', person=name) == {'FINISHED'}
        r = S().character; bpy.context.view_layer.update()
        assert not f.rigmap.missing_slots(f.rigmap.get_map(r))
        axes = f.rigmap.body_axes(r, f.rigmap.get_map(r))
        assert abs((r.matrix_world.to_3x3() @ axes.col[0]).normalized().x) > .95, (name, axes)
        body = f.rigging.detect_character(bpy.context, r)[0]
        im = [n.image for m in body.data.materials for n in m.node_tree.nodes if n.type == 'TEX_IMAGE']
        assert len(im) == 1 and im[0].packed_file and name in im[0].name, (name, im)
        a = shape_of(body); span = np.ptp(a, axis=0); assert span[0] > span[1] * 2, (name, span)
        ops().do_motion(motion='AFRO_DANCE'); sc.frame_set(12)
        b = shape_of(body); assert np.abs(b - a).max() > .2 and abs(b[:, 2].min()) < .12, name
    xs = sorted(o.matrix_world.translation.x for o in bpy.data.objects if o.get('figden_library'))
    assert min(q - p for p, q in zip(xs, xs[1:])) > 1
    bad = os.path.join(d, 'Bad.zip')
    with zipfile.ZipFile(bad, 'w') as z: z.writestr('../../escape.fbx', 'x')
    for path, text in ((bad, 'outside'), (os.path.join(d, 'none.zip'), 'Choose')):
        try: ops().add_pack(filepath=path); assert False
        except RuntimeError as e: assert text in str(e), e
    assert not os.path.exists(os.path.join(os.path.dirname(d), 'escape.fbx'))
    assert list(L.packs()) == ['My Pack'] and os.listdir(L.folder()) == ['My Pack']
    S().pack = 'My Pack'; assert ops().remove_pack() == {'FINISHED'}
    assert not L.packs() and not os.listdir(L.folder())


class FakeLayout:
    """Stands in for Blender's UI in background mode: checks every icon, property, operator."""
    icons = {i.identifier for i in bpy.types.UILayout.bl_rna.functions['prop']
             .parameters['icon'].enum_items}
    seen = set()

    def __getattr__(self, name):
        def call(*args, **kw):
            assert kw.get('icon', 'NONE') in self.icons, kw
            if name == 'template_icon': assert kw['icon_value'] > 0
            if name == 'operator' and args[0].startswith('figden_pro.'):
                FakeLayout.seen.add(args[0])
                op = getattr(ops(), args[0].split('.')[1]).get_rna_type()
                return type('Props', (), {k: None for k in op.properties.keys()})()
            if name in ('prop', 'prop_search'):
                assert args[1] in args[0].bl_rna.properties, args
            return FakeLayout()
        return call


def test_speed_works_on_dances_and_clothes_stay_on():
    import numpy as np
    f = fresh(); ops().add_character(person='NIA'); r = S().character; sc = bpy.context.scene
    ops().do_motion(motion='AFRO_DANCE'); n = sc.frame_end
    S().speed = 2; ops().do_motion(motion='AFRO_DANCE'); assert abs(sc.frame_end * 2 - n) < 4
    S().speed = 1; S().scene = 'CUSTOM'; S().script = 'walk 3, wave'; ops().quick_animate()
    worn = [o for o in f.wardrobe.garments(r) if f.wardrobe.cloth_modifier(o)]; assert worn
    def apart():        # jump straight to the end, as a still render does
        sc.frame_set(sc.frame_end); m = f.rigmap.get_map(r)
        hips = r.matrix_world @ r.pose.bones[f.rigmap.get_map(r)['hips']].head
        return max(np.linalg.norm(shape_of(o).mean(0)[:2] - np.array(hips)[:2]) for o in worn)
    assert not any(f.wardrobe.cloth_modifier(o).show_render for o in worn)
    assert apart() < .2; ops().bake_cloth()
    assert all(f.wardrobe.cloth_modifier(o).show_render for o in worn); assert apart() < .25, apart()


def test_motions_are_smooth_and_playback_is_light():
    import numpy as np
    f = fresh(); W = f.wardrobe; ops().add_character(person='JABARI'); r = S().character; sc = bpy.context.scene
    ops().do_motion(motion='WALK'); m = f.rigmap.get_map(r); n = sc.frame_end
    def path(slot, a, b):
        out = []
        for i in range(a, b + 1):
            sc.frame_set(i); out.append(list(r.matrix_world @ r.pose.bones[m[slot]].tail))
        return np.array(out) * 1000
    for slot in ('foot.L', 'foot.R', 'hand.L', 'head'):
        p = path(slot, 1, n); lap = np.vstack([p[:-1], p[:6]])     # run over the loop point too
        assert np.linalg.norm(np.diff(lap, 3, axis=0), axis=1).max() < 45, slot
    S().travel = True; ops().apply_motion()     # a planted foot must not slide
    p = path('foot.L', 1, sc.frame_end); down = p[:, 2] < p[:, 2].min() + 4
    step = np.linalg.norm(np.diff(p[:, :2], axis=0), axis=1)[down[1:] & down[:-1]]
    assert len(step) > 8 and np.median(step) < 6, np.median(step)
    body = f.rigging.detect_character(bpy.context, r)[0]
    shown = [x for x in body.modifiers if x.type == 'MASK' and x.show_viewport]
    assert [x.name for x in shown] == [W.PREVIEW] and not shown[0].show_render
    assert all(x.show_render for x in body.modifiers if x.name.startswith(W.COVER))
    a = len(shape_of(body)); S().playback = 'LIVE'; assert len(shape_of(body)) == a
    assert W.PREVIEW not in body.modifiers and W.PREVIEW not in body.vertex_groups
    solid = [x for o in W.garments(r) for x in o.modifiers if x.type == 'SOLIDIFY']
    assert all(x.show_viewport for x in solid); S().playback = 'FAST'
    assert not any(x.show_viewport for x in solid) and all(x.show_render for x in solid)
    ops().take_off(garment=''); assert W.PREVIEW not in body.modifiers
    hair = next(o for o in r.children if o.get('figden_part') == 'eyes')
    sc.frame_set(9); head = r.matrix_world @ r.pose.bones[m['head']].head
    assert (hair.matrix_world @ hair.data.vertices[0].co - head).length < .45
    # a subdivided character of the user's own is simplified in the viewport only
    body.modifiers.new('Subdivision', 'SUBSURF').levels = 2; ops().do_motion(motion='WALK')
    assert sc.render.use_simplify and sc.render.simplify_subdivision == 0
    S().playback = 'LIVE'; assert not sc.render.use_simplify


def test_scenery_and_prop_packs():
    import shutil, stat, tarfile, zipfile
    f = fresh(); L = f.library; ops().add_character(person='ZURI'); r = S().character
    for key in f.scenery.ITEMS: assert ops().add_scenery(item=key) == {'FINISHED'}
    ops().add_scenery(item='PALM'); bpy.context.view_layer.update()
    back = [o for o in bpy.data.objects if o.get('figden_backdrop')]; assert len(back) == 7
    spans = sorted(f.scenery.width_of([o]) for o in back)
    assert all(a[1] <= b[0] + 1e-4 for a, b in zip(spans, spans[1:])), spans
    for o in back:
        low = min((o.matrix_world @ v.co).z for v in o.data.vertices); assert -.25 < low < .06, (o.name, low)
        assert min((o.matrix_world @ v.co).y for v in o.data.vertices) > -.2, o.name     # clear of the cast
    assert f.rigging.detect_character(bpy.context, back[0])[0] is None or not f.rigging.detect_character(bpy.context, back[0])[0].get('figden_prop')
    d = tempfile.mkdtemp(); f = fresh(); L = f.library
    bpy.ops.object.select_all(action='DESELECT')
    bpy.ops.mesh.primitive_cube_add(size=90); bpy.ops.mesh.primitive_cone_add(radius1=80, depth=60, location=(0, 0, 75))
    bpy.ops.object.select_all(action='SELECT'); bpy.ops.wm.obj_export(filepath=d + '/model.obj', export_selected_objects=True)
    with zipfile.ZipFile(d + '/Little House.zip', 'w') as z: z.write(d + '/model.obj', 'source/model.obj')
    shutil.copy(d + '/Little House.zip', d + '/Copy.zip')
    fresh(); human(True); bpy.ops.wm.obj_export(filepath=d + '/person.obj', export_selected_objects=True, apply_modifiers=True)
    f = fresh(); L = f.library
    names = ('Little House.zip', 'Copy.zip', 'person.obj')
    assert ops().add_pack(directory=d, files=[{'name': n} for n in names]) == {'FINISHED'}
    assert L.packs() == {'Little House': ['Little House'], 'person': ['person']}, L.packs()     # the copy is skipped
    assert (L.details('Little House')['props'], L.details('person')['props']) == (['Little House'], []), [L.details(k) for k in L.packs()]
    ops().add_my_character(pack='Little House', person='Little House')
    o = bpy.context.object; assert o.type == "MESH" and o.get("figden_prop") and abs(o.dimensions.z - 4.5) < .01, (o.name, o.dimensions[:])
    S().pack = 'person'; assert ops().pack_credit(author='Me', link='', licence='CC0') == {'FINISHED'}
    assert f.DETAILS['person']['credit']['licence'] == 'CC0'
    ops().add_pack(filepath=d + '/person.obj'); assert L.details('person')['credit']['author'] == 'Me'
    # RAR goes through the system tool; a stand-in reads a tar here
    tools = os.path.join(d, 'bin'); os.makedirs(tools); real = shutil.which('tar')
    with open(tools + '/bsdtar', 'w') as x:
        x.write(f'#!/bin/sh\n[ "$1" = --version ] && echo bsdtar 3.5 && exit 0\nexec {real} "$@"\n')
    os.chmod(tools + '/bsdtar', 0o755); path = os.environ['PATH']
    try:
        os.environ['PATH'] = tools + os.pathsep + path
        with tarfile.open(d + '/Barn building.rar', 'w') as x: x.add(d + '/model.obj', 'a/model.obj')
        assert ops().add_pack(filepath=d + '/Barn building.rar') == {'FINISHED'}
        with tarfile.open(d + '/evil.rar', 'w') as x: x.add(d + '/model.obj', '../evil.obj')
        try: ops().add_pack(filepath=d + '/evil.rar'); assert False
        except RuntimeError as e: assert 'outside' in str(e) or 'RAR' in str(e), e
    finally: os.environ['PATH'] = path
    for p in list(L.packs()): S().pack = p; ops().remove_pack()


def test_real_faces():
    """Photographic skin, see-through hair and lashes, all pictures stored in the .blend."""
    import numpy as np
    f = fresh(); C = f.cast; folder = os.path.join(os.path.dirname(C.__file__), 'faces')
    assert os.path.isfile(os.path.join(os.path.dirname(C.__file__), 'CREDITS.md'))
    for key in ('NIA', 'MARCO', 'BIBI', 'KITO', 'AMINA'):
        body, rig = C.create(bpy.context, key)
        head = [p for p in body.data.polygons if p.material_index == 2]; assert len(head) > 1500, key
        height = max(v.co.z for v in body.data.vertices)
        assert min(body.data.vertices[i].co.z for p in head for i in p.vertices) > height * .72     # face and neck only
        uv = body.data.uv_layers['Face'].uv
        got = np.array([uv[i].vector for p in head for i in p.loop_indices]); assert got.min() >= 0 and got.max() <= 1 and np.ptp(got, 0).min() > .8
        for o in [body, *(c for c in rig.children if c.get(C.PART))]:
            assert len(o.data.vertices) and np.isfinite([c for v in o.data.vertices[:50] for c in v.co]).all()
            for s in o.material_slots:
                for n in s.material.node_tree.nodes:
                    if n.type == 'TEX_IMAGE': assert n.image.packed_file and n.image.size[0] >= 256, (key, o.name)
        kinds = {c[C.PART]: c for c in rig.children if c.get(C.PART)}
        assert {'eyes', 'lashes', 'brows', 'mouth'} <= set(kinds)
        eye = kinds['eyes']; mid = np.mean([v.co for v in eye.data.vertices], 0)
        for c in (kinds['lashes'], kinds['brows']):     # the pieces sit at the eyes
            assert np.linalg.norm(np.mean([v.co for v in c.data.vertices], 0) - mid) < height * .03, (key, c.name)
        basis = np.array([v.co for v in kinds['lashes'].data.vertices])
        shut = np.array([v.co for v in kinds['lashes'].data.shape_keys.key_blocks['Blink'].data])
        assert np.linalg.norm(shut - basis, axis=1).max() > height * .002       # lashes follow the lids
        for n in ('Smile', 'Mouth Open', 'Blink', 'Sad', 'Surprise'):
            d = np.array([v.co for v in body.data.shape_keys.key_blocks[n].data]) - np.array([v.co for v in body.data.vertices])
            assert .002 < np.linalg.norm(d, axis=1).max() < .06, (key, n)
    n = len(bpy.data.images); C.create(bpy.context, 'NIA'); assert len(bpy.data.images) == n    # pictures are shared


def test_create_a_person():
    """Sliders change every piece together, undo themselves exactly, and people can be saved."""
    import json, numpy as np
    f = fresh(); H = f.shaping; W = f.wardrobe
    co = lambda pts: np.array([p.co for p in pts])
    ids = [s['id'] for s in H.sliders()]; assert len(ids) >= 25
    for key in ('ZURI', 'JABARI', 'BIBI', 'TOBI', 'AMINA'):
        ops().add_character(person=key); r = S().character; assert H.supported(r)
        k, body, parts = H.members(r); every = [body, *(o for o, _ in parts)]
        assert len(every) == 1 + len(f.cast.meta()['cast'][key]['parts'])
        before = {o.name: co(o.data.vertices) for o in every}
        smile = co(body.data.shape_keys.key_blocks['Smile'].data) - before[body.name]
        bones = [b.head_local.copy() for b in r.data.bones]
        p = r.figden_pro_person
        for i in ids:
            for v in (1.0, -1.0):
                setattr(p, i, v); d = np.linalg.norm(co(body.data.vertices) - before[body.name], axis=1)
                assert .0008 < d.max() < .16, (key, i, v, d.max())
                assert np.isfinite(d).all()
            setattr(p, i, 0)
        for o in every: assert np.abs(co(o.data.vertices) - before[o.name]).max() < 2e-4, (key, o.name)     # nothing left behind
        # eyes stay behind their lids, and lashes at the eyes, whatever is done to the face
        eye = next(o for o, i in parts if i['kind'] == 'eyes'); lash = next(o for o, i in parts if i['kind'] == 'lashes')
        gap = lambda: np.median(np.min(np.linalg.norm(co(lash.data.vertices)[:, None] - co(eye.data.vertices)[None, ::5], axis=2), axis=1))
        g = gap(); p.eye_gap, p.eye_size, p.width = 1, 1, 1; assert abs(gap() - g) < .003, (key, g, gap())
        now = co(body.data.shape_keys.key_blocks['Smile'].data) - co(body.data.vertices)
        assert np.abs(now - smile).max() < 1e-4             # expressions keep working
        assert all((a - b.head_local).length < 1e-6 for a, b in zip(bones, r.data.bones))
        H.surprise(r, 4); worn = sorted((o[W.TAG], tuple(o['figden_color'])) for o in W.garments(r))
        assert ops().fit_again() == {'FINISHED'} and worn == sorted((o[W.TAG], tuple(o['figden_color'])) for o in W.garments(r))
    # clothes really follow the body
    ops().add_character(person='MARCO'); r = S().character
    def wide():         # how far the sweater reaches forward at the belly
        v = co(next(o for o in W.garments(r) if o[W.TAG] == 'MARBLE_SWEAT').data.vertices)
        return -v[(np.abs(v[:, 0]) < .08) & (v[:, 2] > .95) & (v[:, 2] < 1.2)][:, 1].min()
    a = wide(); r.figden_pro_person.belly = 1; ops().fit_again(); assert wide() > a + .02
    r.figden_pro_person.height = 1.1; assert abs(r.scale.z - 1.1) < 1e-5; ops().do_motion(motion='WALK')
    # colours
    p = r.figden_pro_person; p.hair = 'BLONDE'; p.skin = .5; p.eyes = 'eyes_green'
    H.reshape(r); eye = next(o for o, i in H.members(r)[2] if i['kind'] == 'eyes')
    assert any(n.type == 'TEX_IMAGE' and n.image['figden_face'] == 'eyes_green.webp' for n in eye.material_slots[0].material.node_tree.nodes)
    # save, add again, forget
    S().person_name = 'Asha'; assert ops().save_person() == {'FINISHED'}; saved = H.values(r)
    worn = [o[W.TAG] for o in W.garments(r)]
    assert 'Asha' in H.people() and json.load(open(H.book()))['Asha']['base'] == 'MARCO'
    assert ops().my_person(person='Asha') == {'FINISHED'}; n = S().character
    assert n != r and H.values(n) == saved and sorted(o[W.TAG] for o in W.garments(n)) == sorted(worn)
    assert np.abs(co(H.members(n)[1].data.vertices) - co(H.members(r)[1].data.vertices)).max() < 2e-4
    ops().forget_person(person='Asha'); assert 'Asha' not in H.people()
    ops().reset_person(); assert H.values(n)['height'] == 1 and not any(i in H.values(n) for i in ids)
    del r['figden_person']; S().character = r
    try: ops().surprise(); assert False
    except RuntimeError as e: assert 'FIGDEN characters' in str(e)


def test_motions_differ_and_can_be_found():
    """More than 250 motions, none a copy of another, and the file with them stays tiny."""
    import numpy as np
    f = fresh(); L = f.motions.LIBRARY
    def arm(a):
        a, b, w = a if isinstance(a, tuple) else (a, a, 0)
        one = lambda q: [*(v / 60 for v in (q.flex, q.out, q.turn, q.elbow)), *(np.array(q.to if q.to else (0, 0, 0)) * 2)]
        return np.array(one(a)) * (1 - w) + np.array(one(b)) * w
    rows = {}
    for k, m in L.items():
        rows[k] = np.concatenate([[*np.array(p.shift) * 3, *np.array(p.hips) / 30, *np.array(p.chest) / 30, *np.array(p.head) / 30,
                                   *(v for s in 'LR' for v in (p.foot[s].out * 3, p.foot[s].fwd * 3, p.foot[s].up * 3)), *arm(p.arm['L']), *arm(p.arm['R'])]
                                  for p in (m.func((i + .5) / 24, 1) for i in range(24))])
    keys, a = list(rows), np.array(list(rows.values()))
    for i, k in enumerate(keys):
        d = np.sqrt(((a - a[i]) ** 2).mean(1)); d[i] = 9
        assert d.min() > .02, (k, keys[d.argmin()], d.min())
    assert os.path.getsize(f.motions.__file__.replace('motions.py', 'moves_more.py')) < 100_000
    assert [q[0] for q in f.quick.parse('zombie walk, azonto, sweep the floor, high five')] == ['ZOMBIE_WALK', 'AZONTO', 'SWEEP_THE_FLOOR', 'HIGH_FIVE']


def test_customise_a_face():
    """Ready-made parts change only their own part; make-up shows, and goes away without a trace."""
    import numpy as np
    f = fresh(); H = f.shaping; ops().add_character(person='NIA'); r = S().character; p = r.figden_pro_person
    body = H.members(r)[1]; co = lambda: np.array([v.co for v in body.data.vertices]); first = co()
    ids = {s['tab']: {q['id'] for q in H.sliders() if q['tab'] == s['tab']} for s in H.sliders()}
    p.skin = .3
    for tab, parts in H.PARTS.items():
        shapes = []
        for name, values in parts.items():
            assert set(values) <= ids[tab], (tab, name)
            assert ops().face_part(tab=tab, part=name) == {'FINISHED'}
            shapes.append(co())
        for i, a in enumerate(shapes):
            assert np.isfinite(a).all()
            for b in shapes[:i]: assert np.abs(a - b).max() > .0004, (tab, list(parts)[i])
    assert abs(p.skin - .3) < 1e-6
    kept = {k: getattr(p, k) for k in ids['NOSE']}
    ops().face_part(tab='MOUTH', part='Wide')
    assert kept == {k: getattr(p, k) for k in ids['NOSE']}
    skin = next(s.material for s in body.material_slots if getattr(H.color_source(s.material), 'type', '') == 'TEX_IMAGE')
    end = lambda: H.base_input(skin).links[0].from_node.name
    assert end() == 'FIGDEN Scalp Color'
    for look in H.LOOKS:
        ops().face_part(tab='MAKEUP', part=look)
        assert (end() == 'FIGDEN Scalp Color') == (look == 'None'), look
    p.freckles = .5; p.lip_color = (.1, .2, .3)
    saved = H.values(r); ops().reset_person()
    assert p.freckles == 0 and end() == 'FIGDEN Scalp Color' and np.abs(co() - first).max() < 1e-5
    H.set_values(r, saved)
    assert abs(p.freckles - .5) < 1e-6 and abs(p.lip_color[1] - .2) < 1e-6
    ops().surprise(only='MAKEUP'); assert p.eyeliner + p.lipstick > 0
    p.eyes = 'CUSTOM'; p.eye_color = (.5, 0, .5)
    eye = next(o for o, i in H.members(r)[2] if i['kind'] == 'eyes').material_slots[0].material
    assert H.base_input(eye).links[0].from_node.name == 'FIGDEN Tint'
    p.eyes = 'eyes_blue'; assert H.base_input(eye).links[0].from_node.type == 'TEX_IMAGE'


def test_limbs():
    """Hands, feet, arms and legs in any size: skeleton, clothes, hair and motions follow, and it can all be undone."""
    import numpy as np
    f = fresh(); L = f.limbs; ops().add_character(person='ZURI'); r = S().character; p = r.figden_pro_person
    body = f.shaping.members(r)[1]; co = lambda o: np.array([v.co for v in o.data.vertices])
    meshes = [o for o in r.children if o.type == 'MESH']; first = {o.name: co(o) for o in meshes}
    bones = lambda: np.array([[*b.head_local, *b.tail_local] for b in r.data.bones]); start_ = bones()
    size = lambda n: r.data.bones[n].length
    a = {n: size(n) for n in ('index_02_l', 'lowerarm_r', 'calf_l', 'head', 'thumb_01_r')}
    ops().do_motion(motion='WALK')
    p.finger_length = 1; assert abs(size('index_02_l') / a['index_02_l'] - 1.75) < .01 and abs(size('thumb_01_r') / a['thumb_01_r'] - 1) < .01
    p.arm_length = 1; assert abs(size('lowerarm_r') / a['lowerarm_r'] - 1.35) < .01
    p.leg_length = 1; p.head_size = .5; p.claws = 1; p.foot_size = .7
    assert abs(size('calf_l') / a['calf_l'] - 1.35) < .01
    low = lambda c: c[:, 2].min()
    assert abs(low(co(body)) - low(first[body.name])) < .002                       # still stands on the floor
    assert co(body)[:, 2].max() > first[body.name][:, 2].max() + .1
    hair = next(o for o, i in f.shaping.members(r)[2] if i['kind'] == 'hair')
    assert co(hair)[:, 2].max() > co(body)[:, 2].max()                             # hair went up with the head
    eye = next(o for o, i in f.shaping.members(r)[2] if i['kind'] == 'eyes'); bpy.context.view_layer.update()
    dg = bpy.context.evaluated_depsgraph_get()
    seen = lambda o: np.array([o.evaluated_get(dg).matrix_world @ v.co for v in o.evaluated_get(dg).to_mesh().vertices]).mean(0)
    assert abs(seen(eye)[2] - at(r, bpy.context.scene.frame_current, 'head')[2]) < .25
    p.nose_length = .6; p.hair_style = 'NIA'; p.fullness = .3                       # faces and hair on top of it
    ops().fit_again(); assert r.animation_data.action['figden_motion'] == 'WALK'
    for g in f.wardrobe.garments(r): assert np.isfinite(co(g)).all()
    foot = [min(at(r, i, 'ball_l').z, at(r, i, 'ball_r').z) for i in range(1, 30)]
    rest = r.matrix_world @ r.data.bones['ball_l'].head_local
    assert max(foot) - rest.z < .03 and min(foot) > rest.z - .03, (min(foot), max(foot), rest.z)
    saved = f.shaping.values(r); p.hair_style = 'ORIGINAL'; ops().take_off(garment='')
    for shape in L.SHAPES: assert ops().face_part(tab='LIMBS', part=shape) == {'FINISHED'}
    ops().reset_person()
    assert np.abs(bones() - start_).max() < 1e-5
    for o in [o for o in r.children if o.name in first and len(o.data.vertices) == len(first[o.name])]:
        assert np.abs(co(o) - first[o.name]).max() < 2e-4, o.name
    f.shaping.set_values(r, saved); assert abs(p.finger_length - 1) < 1e-6 and abs(size('index_02_l') / a['index_02_l'] - 1.75) < .01
    import time
    t = time.perf_counter(); p.finger_thick = .4; assert time.perf_counter() - t < .6


def test_ages():
    """The same person from 2 to 95, in any order, with everything that hangs on the body, and back without a trace."""
    import numpy as np
    for who in ('MARCO', 'BIBI', 'KITO'):
        f = fresh(); H, G = f.shaping, f.ages; ops().add_character(person=who); r = S().character; p = r.figden_pro_person
        body = H.members(r)[1]; co = lambda o: np.array([v.co for v in o.data.vertices])
        first = {o.name: co(o) for o in r.children if o.get('figden_piece') or o.get('figden_body')}
        bones = lambda: np.array([[*b.head_local, *b.tail_local] for b in r.data.bones]); start_ = bones()
        keys = body.data.shape_keys.key_blocks; k0 = np.array([v.co for v in keys['Blink'].data])
        assert p.years == G.natural(who) and not G.chosen(r)
        ops().do_motion(motion='WALK')
        tall = {}
        for years in (3, 60, 15, 95, 8, 25, 2, 40):
            assert ops().set_age(years=years) == {'FINISHED'} and p.years == years
            c = co(body); tall[years] = np.ptp(c[:, 2]); assert np.isfinite(c).all() and abs(c[:, 2].min() - first[body.name][:, 2].min()) < .012, (who, years)
            head = r.data.bones['head']; assert head.head_local.z < c[:, 2].max() < head.head_local.z + .36
            assert abs(r.data.bones['calf_l'].tail_local.z - r.data.bones['foot_l'].head_local.z) < 1e-4
            for o, i in H.members(r)[2]:
                q = co(o); assert np.abs(q[:, 2].mean() - c[:, 2].max()) < .35, (who, years, i['name'])
            for g in f.wardrobe.garments(r): assert np.isfinite(co(g)).all()
            assert len(f.wardrobe.garments(r)) and r.animation_data.action['figden_motion'] == 'WALK'
        assert tall[2] < tall[8] < tall[15] < tall[25] and tall[95] < tall[25], tall
        ops().set_age(years=70); skin = next(s.material for s in body.material_slots if getattr(H.color_source(s.material), 'type', '') == 'TEX_IMAGE')
        assert skin.node_tree.nodes['FIGDEN Age Mix'].inputs[0].default_value > 0 and H.hair_of(r)[0][0] > .15
        p.nose_width = .5; p.arm_length = .6; p.hair_style = 'BUZZ' if who != 'BIBI' else 'NIA'; p.years = 30; ops().fit_again()
        saved = H.values(r); assert saved['years'] == 30
        ops().surprise(only=''); assert p.years == 30
        ops().reset_person(); assert not G.chosen(r)
        assert np.abs(bones() - start_).max() < 1e-5
        for o in [o for o in r.children if o.name in first and len(o.data.vertices) == len(first[o.name])]:
            assert np.abs(co(o) - first[o.name]).max() < 3e-4, (who, o.name)
        assert np.abs(np.array([v.co for v in keys['Blink'].data]) - k0).max() < 3e-4
        H.set_values(r, saved); assert p.years == 30
    f = fresh(); ops().add_character(person='JABARI'); r = S().character
    assert any(i['kind'] == 'beard' for _, i in f.shaping.members(r)[2])
    ops().set_age(years=10); assert not any(i['kind'] == 'beard' for _, i in f.shaping.members(r)[2])
    ops().set_age(years=40); assert any(i['kind'] == 'beard' for _, i in f.shaping.members(r)[2])


def test_first_minutes_of_a_buyer():
    """A new scene has a cube: it steps aside for the first character, but a cube somebody worked on never does."""
    f = fresh(); from types import SimpleNamespace as N
    def cube(size=2):
        bpy.ops.mesh.primitive_cube_add(size=size); o = bpy.context.object; o.name = 'Cube'; return o
    o = cube(); ops().add_character(person='NIA'); assert o.hide_get() and o.hide_render
    o.hide_set(False); ops().add_character(person='MARCO'); assert not o.hide_get()         # only for the first character
    for change in (lambda o: setattr(o, 'location', (1, 0, 0)), lambda o: o.modifiers.new('B', 'BEVEL'), lambda o: setattr(o, 'scale', (2, 1, 1))):
        f = fresh(); o = cube(); change(o); bpy.context.view_layer.update(); ops().add_character(person='NIA'); assert not o.hide_get()
    f = fresh(); o = cube(3); ops().random_person(); assert not o.hide_get()


def test_help_and_support():
    """The manual and licence travel with the add-on, and a fault gives a report without private paths."""
    import zipfile, glob
    f = fresh(); here = os.path.dirname(f.__file__)
    assert open(os.path.join(here, 'manual.pdf'), 'rb').read(5) == b'%PDF-'
    assert 'GNU GENERAL PUBLIC LICENSE' in open(os.path.join(here, 'LICENSE.txt')).read(300)
    assert 'doc_url' not in f.bl_info
    ops().add_character(person='NIA')
    old = f.motions.LIBRARY['WALK'].func
    f.motions.LIBRARY['WALK'].func = lambda u, A: 1 / 0
    try: ops().do_motion(motion='WALK'); raise AssertionError('error was swallowed')
    except RuntimeError as e: assert 'Copy Support Report' in str(e) and 'Traceback' not in str(e).split('\n')[0], e
    finally: f.motions.LIBRARY['WALK'].func = old
    text = f.support.report(bpy.context)
    assert 'ZeroDivisionError' in text and bpy.app.version_string in text and 'Character NIA' in text
    assert here not in text and os.path.expanduser('~') + '/' not in text, text


def test_arms_bend_like_arms():
    """A wave shows its palm, raised hands face forward, and no wrist twists on its own."""
    import math
    f = fresh(); ops().add_character(person='NIA'); r = S().character; sc = bpy.context.scene
    m, sk = f.rigmap.get_map(r), f.solver.Skeleton(r)
    def palm(s):        # where the palm looks, in body space: -y is forward
        tips = {n: r.pose.bones[n].head for n, k, _ in sk.fingers if k == s and '01' in n}
        index = next(v for n, v in tips.items() if 'index' in n)
        wrist = r.pose.bones[m[f'hand.{s}']].head
        last = max(tips.values(), key=lambda v: (v - index).length)
        n = (index - wrist).cross(last - wrist).normalized()
        return sk.inv @ (n if s == 'R' else -n)
    S().cycles = 1
    for key, sides in (('WAVE_HELLO', 'R'), ('RAISE_HAND', 'R'), ('HANDS_UP', 'LR'), ('STRETCH', 'LR')):
        ops().do_motion(motion=key); best = {}
        for i in range(1, sc.frame_end, 4):
            sc.frame_set(i)
            for s in sides:
                hand, elbow = (sk.inv @ r.pose.bones[m[f'{b}.{s}']].head for b in ('hand', 'forearm'))
                if (hand - elbow).normalized().z > .8: best.setdefault(s, []).append(palm(s).y)
        for s in sides: assert best[s] and max(best[s]) < -.5, (key, s, best.get(s))
    for a in (Arm := f.solver.Arm)(palm=80), Arm(palm=-80), Arm(palm=150):
        p = f.solver.Pose(); p.arm = {'L': a, 'R': a}; D, _ = sk.solve(p)
        for s in 'LR':
            turn = [(D[f'{b}.{s}'] @ sk.canon[f'{b}.{s}'].transposed()) for b in ('forearm', 'hand')]
            twist = math.degrees((turn[0].transposed() @ turn[1]).to_quaternion().angle)
            assert twist < 40, twist


def test_faces_without_end():
    """Numbers are people: always the same one, never two alike; pieces fit whoever wears them."""
    import numpy as np
    f = fresh(); H = f.shaping; W = f.wardrobe; C = f.cast; people = C.meta()['cast']
    co = lambda o: np.array([v.co for v in o.data.vertices])
    seen = {str(sorted((k, str(v)) for k, v in H.invent(key, n).items() if k != 'number')) for key in people for n in range(300)}
    assert len(seen) == 300 * len(people)
    assert H.invent('NIA', 77) == H.invent('NIA', 77) != H.invent('NIA', 78)
    for key in people:              # nothing silly
        for n in range(200):
            v = H.invent(key, n, 'ANY')
            if people[key]['age'] == 'child' or people[key]['sex'] == 'female': assert v['beard'] == 'NONE'
            for c, items in H.CHOICES.items(): assert v[c] in [i[0] for i in items], (c, v[c])
    assert all(H.invent('LENA', n, 'african')['african'] >= .55 for n in range(50))
    ops().add_character(person='NIA'); a = S().character; ops().add_character(person='NIA'); b = S().character
    H.surprise(a, 500); H.surprise(b, 9); H.surprise(b, 500)            # the way there does not matter
    x, y = H.members(a), H.members(b); assert np.abs(co(x[1]) - co(y[1])).max() < 3e-4
    assert sorted(i['name'] for _, i in x[2]) == sorted(i['name'] for _, i in y[2])
    H.surprise(b, 501); assert np.abs(co(x[1]) - co(H.members(b)[1])).max() > .004
    # every hairstyle, beard and frame on a very different head
    for key, slider in (('KITO', 1), ('LENA', -1)):
        ops().add_character(person=key); r = S().character; p = r.figden_pro_person; p.width = p.fullness = slider
        body = H.members(r)[1]; skin = co(body); top = skin[:, 2].max(); low = top - people[key]['head'] * top
        for prop, items in (('hair_style', H.HAIR_STYLES), ('beard', H.BEARDS), ('glasses', H.GLASSES)):
            slot = 'hair' if prop == 'hair_style' else prop
            for item in items:
                setattr(p, prop, item[0]); got = [o for o, i in H.members(r)[2] if C.slot_of(i) == slot]
                none = item[0] in ('BALD', 'BUZZ', 'NONE', 'STUBBLE') or item[0] == 'ORIGINAL' and not H.pieces(key, slot, 'ORIGINAL')
                assert bool(got) != none, (key, item[0])
                for o in got:
                    v = co(o); mid = np.median(v, 0); assert np.isfinite(v).all() and low - .25 < mid[2] < top + .12 and abs(mid[0]) < .05, (key, item[0], mid)
                    if slot != 'hair': assert np.median(np.min(np.linalg.norm(v[::97, None] - skin[None, ::3], axis=2), axis=1)) < .03
            setattr(p, prop, 'ORIGINAL')
        assert sum(o.name.startswith('Kito Hair') or o.name.startswith('Lena Hair') for o in r.children) == 1
    # a beard follows speech; a change under a hat stays under the hat
    ops().add_character(person='MARCO'); r = S().character; r.figden_pro_person.beard = 'JABARI'; r.figden_pro_person.photo = 'KENJI'
    beard = next(o for o, i in H.members(r)[2] if i['kind'] == 'beard'); assert beard in C.face_meshes(r)
    k = beard.data.shape_keys.key_blocks; assert max((k['Mouth Open'].data[i].co - k['Basis'].data[i].co).length for i in range(0, 45000, 50)) > .008
    ops().wear(style='CAP'); r.figden_pro_person.hair_style = 'Slick'
    hair = next(o for o, i in H.members(r)[2] if i['kind'] == 'hair'); assert any(m.name.startswith(W.COVER) for m in hair.modifiers)
    # heritage and one-tab changes
    p = r.figden_pro_person; before = co(H.members(r)[1]); p.european = 1; assert np.abs(co(H.members(r)[1]) - before).max() < 1e-4       # he already is
    p.african = 1; assert np.abs(co(H.members(r)[1]) - before).max() > .002; p.african = p.european = 0
    old = H.values(r); ops().surprise(only='NOSE'); new = H.values(r)
    nose = {s['id'] for s in H.sliders() if s['tab'] == 'NOSE'}; changed = {k for k in {*old, *new} if old.get(k) != new.get(k)}
    assert changed and changed <= nose | {'number'}, changed
    ops().surprise(only=''); n = r.figden_pro_person.number; v = H.values(r); assert n > 0
    ops().surprise(only=''); r.figden_pro_person.number = n; ops().use_number(); assert H.values(r) == v
    count = len([o for o in bpy.data.objects if o.get('figden_character')])
    for _ in range(3): assert ops().random_person() == {'FINISHED'} and W.garments(S().character)
    assert len([o for o in bpy.data.objects if o.get('figden_character')]) == count + 3
    ops().do_motion(motion='WALK')


def test_hands_stay_out_of_the_body():
    import numpy as np
    f = fresh(); C = f.contact; sc = bpy.context.scene
    ops().add_character(person='NIA'); r = S().character; m = f.rigmap.get_map(r)
    skel = f.solver.Skeleton(r); body = C.Body(skel, [o for o in f.rigging.child_meshes(r)])
    assert set(body.parts) == set(C.PARTS)
    for n, o in body.parts.values():        # the joint itself lies inside its own part
        assert (o > -.03).all() and np.allclose(np.linalg.norm(n, axis=1), 1, atol=1e-4)
    def deepest(key):
        worst = 0
        for fr in range(1, min(sc.frame_end, 90), 4):
            sc.frame_set(fr); bpy.context.view_layer.update()
            tips = [n for n, s, _ in skel.fingers if n.startswith('middle')]
            for b in tips:
                p = np.array(skel.inv @ r.pose.bones[b].tail)
                for part, (n, o) in body.parts.items():
                    pb = r.pose.bones[m[part]]
                    turn = skel.inv @ (pb.matrix.to_3x3().normalized() @ pb.bone.matrix_local.to_3x3().normalized().transposed()) @ skel.axes
                    q = np.array(turn.transposed()) @ (p - np.array(skel.inv @ pb.head))
                    worst = max(worst, -(n @ q - o).max())
        return worst * 1000
    for key in ('WALK', 'SAD', 'DISCO', 'THINK'):
        S().contact = False; ops().do_motion(motion=key); before = deepest(key)
        S().contact = True; ops().do_motion(motion=key); after = deepest(key)
        print('SINK', key, round(before), round(after)); assert before > 8 and after < 8, (key, before, after)
    S().scene = 'CUSTOM'; S().script = 'walk 2, wave'; assert ops().quick_animate() == {'FINISHED'}


def test_update_over_a_running_version():
    """Installing over an older version in the same session must not mix old and new parts."""
    import importlib, types
    f = fresh(); f.unregister()
    for name in ('motions', 'rigging'):     # an old version that lacks most of today's parts
        old = types.ModuleType(f'{f.__name__}.{name}'); sys.modules[old.__name__] = old; setattr(f, name, old)
    for name in ('rigmap', 'library', 'moves'):
        delattr(f, name); del sys.modules[f'{f.__name__}.{name}']
    importlib.reload(f); f.register()
    assert ops().add_character(person='ZURI') == {'FINISHED'}
    assert ops().do_motion(motion='AFRO_DANCE') == {'FINISHED'}


def test_panels_draw_in_every_state():
    def draw():
        for cls in f.CLASSES:
            if issubclass(cls, bpy.types.Panel):
                if not hasattr(cls, 'poll') or cls.poll(bpy.context):
                    cls.draw(type('P', (), {'layout': FakeLayout()})(), bpy.context)
    f = fresh(); draw()
    human(True); draw()
    f, ob, r = start(); draw()
    S().wear_what = 'ITEMS'; draw(); S().wear_what = 'OUTFITS'
    for g in f.styles.GROUPS:
        S().outfit_group = g[0]; draw()
    S().find = 'phone'; draw(); S().find = ''
    ops().edit_mapping(); draw()
    ops().add_ik(); draw()
    for key in f.motions.LIBRARY:
        pick(f, key); draw()
    ops().add_character(person='ZURI'); draw()
    for tab in ('FACE', 'EYES', 'NOSE', 'MOUTH', 'MORE', 'MIX', 'BODY', 'LOOK', 'MAKEUP', 'LIMBS'): S().person_tab = tab; draw()
    S().character.figden_pro_person.hair = 'CUSTOM'; ops().save_person(); draw(); S().character = r
    d = tempfile.mkdtemp(); human(True)[0].name = 'Me'
    bpy.ops.wm.obj_export(filepath=d + '/me.obj', export_selected_objects=True, apply_modifiers=True)
    ops().add_pack(filepath=d + '/me.obj'); draw(); assert S().pack == 'me'; S().character = r
    ops().sequence_add(); draw()
    ops().apply_motion(); draw()
    f, ob, r = bare_rig('game_engine'); S().outfit = 'CASUAL'; ops().wear_outfit(); draw()
    for g in f.styles.GROUPS: S().outfit_group = g[0]; assert ops().any_outfit() == {'FINISHED'}, g
    S().wear_what = 'ITEMS'
    for who in 'MW':
        for part in ('UPPER', 'LOWER', 'FULL', 'FEET', 'HEAD'): S().who, S().part = who, part; draw()
    S().scene = 'CUSTOM'; draw()
    every = {c.bl_idname for c in f.CLASSES if issubclass(c, bpy.types.Operator)}
    assert every == FakeLayout.seen, every - FakeLayout.seen
    import time
    t = time.perf_counter(); draw(); assert time.perf_counter() - t < .05


if __name__ == '__main__':
    bad = 0
    for name, fn in list(globals().items()):
        if name.startswith('test_') and (len(sys.argv) < 2 or sys.argv[1] in name):
            try:
                fn(); print('PASS', name, flush=True)
            except Exception:
                bad += 1; print('FAIL', name); traceback.print_exc()
    print(bpy.app.version_string, 'failures:', bad)
    sys.stdout.flush()
    os._exit(bool(bad))     # the bpy module can hang or crash while shutting down
