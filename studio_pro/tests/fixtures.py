"""Test characters. MPFB rigs are read from a local mpfb2 checkout (env MPFB_DATA)."""
import gzip, json, os, sys, tempfile
import bpy
from mathutils import Vector
os.environ.setdefault('FIGDEN_LIBRARY', tempfile.mkdtemp())     # never touch the user's own
DATA = os.environ.get('MPFB_DATA', '')
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))


def fresh():
    import figden_motion_studio_pro as f
    bpy.ops.wm.read_factory_settings(use_empty=True)
    if not hasattr(bpy.types.Scene, 'figden_pro_settings'):
        f.register()
    return f


def human(on_floor=False, sex=None):
    """MPFB base mesh at 1.7 m with helper geometry masked, exactly as MPFB leaves it."""
    vs, fs, groups, g = [], [], {}, ''
    for line in open(f'{DATA}/3dobjs/base.obj'):
        p = line.split()
        if not p:
            continue
        if p[0] == 'v':
            x, y, z = map(float, p[1:4])
            vs.append((x * .1, -z * .1, y * .1))
        elif p[0] == 'g':
            g = p[1]
        elif p[0] == 'f':
            f = [int(q.split('/')[0]) - 1 for q in p[1:]]
            fs.append(f)
            groups.setdefault(g, set()).update(f)
    for name in ((f'universal-{sex}-young-averagemuscle-averageweight', f'african-{sex}-young')
                 if sex else ()):
        for line in gzip.open(f'{DATA}/targets/macrodetails/{name}.target.gz', 'rt'):
            p = line.split()
            if len(p) == 4 and p[0].isdigit():
                x, y, z = (float(q) * .1 for q in p[1:])
                a = vs[int(p[0])]
                vs[int(p[0])] = (a[0] + x, a[1] - z, a[2] + y)
    if on_floor:
        low = min(vs[i][2] for i in groups['body'])
        vs = [(x, y, z - low) for x, y, z in vs]
    me = bpy.data.meshes.new('Human')
    me.from_pydata(vs, [], fs)
    ob = bpy.data.objects.new('Human', me)
    bpy.context.scene.collection.objects.link(ob)
    vg = ob.vertex_groups.new(name='body')
    vg.add(list(groups['body']), 1, 'REPLACE')
    m = ob.modifiers.new('Hide helpers', 'MASK')
    m.vertex_group = 'body'
    for p in me.polygons:
        p.use_smooth = True
    cubes = {k: sum((Vector(vs[i]) for i in v), Vector()) / len(v)
             for k, v in groups.items() if k.startswith('joint')}
    bpy.context.view_layer.objects.active = ob
    ob.select_set(True)
    bpy.context.view_layer.update()
    return ob, cubes


def mpfb_rig(name, ob, cubes, weights=None):
    d = json.load(open(f'{DATA}/rigs/{name}.json'))
    d = d.get('bones', d)
    vs = ob.data.vertices

    def where(e):
        st = e['strategy']
        if st == 'CUBE' and e['cube_name'] in cubes:
            v = cubes[e['cube_name']].copy()
        elif st == 'VERTEX':
            v = vs[e['vertex_index']].co.copy()
        elif st == 'MEAN' and e['vertex_indices']:
            v = sum((vs[i].co for i in e['vertex_indices']), Vector()) / len(e['vertex_indices'])
        elif st == 'XYZ':
            v = Vector([vs[i].co[k] for k, i in enumerate(e['vertex_indices'][:3])])
        else:
            v = Vector(e['default_position'])
        return v + Vector(e.get('offset', (0, 0, 0)))

    arm = bpy.data.armatures.new(name)
    rig = bpy.data.objects.new(name.split('.')[-1], arm)
    bpy.context.scene.collection.objects.link(rig)
    bpy.ops.object.select_all(action='DESELECT')
    bpy.context.view_layer.objects.active = rig
    bpy.ops.object.mode_set(mode='EDIT')
    for n, b in d.items():
        e = arm.edit_bones.new(n)
        e.head, e.tail, e.roll = where(b['head']), where(b['tail']), b.get('roll', 0)
    for n, b in d.items():
        if b.get('parent'):
            arm.edit_bones[n].parent = arm.edit_bones[b['parent']]
            arm.edit_bones[n].use_connect = b.get('use_connect', False)
    bpy.ops.object.mode_set(mode='OBJECT')
    if weights:
        w = json.load(open(f'{DATA}/rigs/standard/{weights}.json'))['weights']
        for n, rows in w.items():
            vg = ob.vertex_groups.new(name=n)
            for i, x in rows:
                vg.add([i], x, 'REPLACE')
        ob.modifiers.new('Armature', 'ARMATURE').object = rig
        ob.parent = rig
    bpy.context.view_layer.update()
    return rig
