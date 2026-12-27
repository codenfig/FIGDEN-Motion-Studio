# SPDX-License-Identifier: GPL-3.0-or-later
"""Auto-rigging: fits a skeleton to the mesh's own proportions and binds it."""
import bpy
import numpy as np
from mathutils import Matrix, Vector


def object_mode(context):
    if context.object and context.object.mode != 'OBJECT':
        bpy.ops.object.mode_set(mode='OBJECT')


def select_only(context, objects, active):
    object_mode(context)
    bpy.ops.object.select_all(action='DESELECT')
    for o in objects:
        o.select_set(True)
    context.view_layer.objects.active = active


def find_armature(obj):
    if obj is None:
        return None
    if obj.type == 'ARMATURE':
        return obj
    if obj.type != 'MESH':
        return None
    if obj.parent and obj.parent.type == 'ARMATURE':
        return obj.parent
    return obj.find_armature()


def child_meshes(rig):
    """Every mesh deformed by, or parented to, this rig."""
    return [o for o in bpy.data.objects if o.type == 'MESH' and find_armature(o) == rig]


def detect_character(context, selected=None):
    """(mesh, rig) for the active or given object; either can be None."""
    obj = selected or context.active_object
    if obj is None or obj.get('figden_prop'):      # a house or a tree is nobody
        return None, None
    if obj.type == 'ARMATURE':
        meshes = [m for m in child_meshes(obj) if not m.get('figden_garment')
                  and not m.get('figden_prop') and not m.get('figden_proxy') and not m.get('figden_part')]
        # The body is normally the heaviest mesh; clothes and hair are lighter.
        return max(meshes, key=lambda m: len(m.data.vertices), default=None), obj
    if obj.type == 'MESH':
        rig = find_armature(obj)
        # A shirt or some hair was clicked: use the character it belongs to.
        if (obj.get('figden_garment') or obj.get('figden_part')) and rig:
            return detect_character(context, rig)
        return obj, rig
    return None, None


def visible_points(context, mesh):
    """World-space points spread evenly over the surface, after modifiers.

    Hidden MPFB helper geometry is ignored, and low-poly models with few corners are
    measured as reliably as detailed ones.
    """
    ev = mesh.evaluated_get(context.evaluated_depsgraph_get())
    me = ev.to_mesh()
    try:
        co = np.empty(len(me.vertices) * 3, dtype=np.float32)
        me.vertices.foreach_get('co', co)
        me.calc_loop_triangles()
        tris = np.empty(len(me.loop_triangles) * 3, dtype=np.int32)
        me.loop_triangles.foreach_get('vertices', tris)
    finally:
        ev.to_mesh_clear()
    co = co.reshape(-1, 3).astype(np.float64)
    if len(tris):
        a, b, c = (co[tris.reshape(-1, 3)[:, i]] for i in range(3))
        area = np.linalg.norm(np.cross(b - a, c - a), axis=1)
        if area.sum() > 0:
            rng = np.random.default_rng(1)      # fixed seed: the same mesh gives the same rig
            pick = rng.choice(len(area), 40000, p=area / area.sum())
            u, v = rng.random((2, 40000, 1))
            flip = (u + v) > 1
            u, v = np.where(flip, 1 - u, u), np.where(flip, 1 - v, v)
            co = np.vstack([co, a[pick] + (b[pick] - a[pick]) * u + (c[pick] - a[pick]) * v])
    m = np.array(mesh.matrix_world)
    return co @ m[:3, :3].T + m[:3, 3]


def fit_joints(points):
    """Estimate joint positions of an upright character facing -Y.

    Returns {joint: (outward, y, z)} measured from the centre line, plus centre x.
    Where the mesh gives no clear answer, average human proportions are used.
    """
    lo, hi = points.min(0), points.max(0)
    height = hi[2] - lo[2]
    if height < 1e-4:
        raise ValueError('The mesh has no height. An upright (Z-up) character is needed')
    z = (points[:, 2] - lo[2]) / height
    top = points[z > .9]
    cx = (top[:, 0].min() + top[:, 0].max()) / 2 if len(top) > 3 else (lo[0] + hi[0]) / 2
    ax = np.abs(points[:, 0] - cx) / height
    y = points[:, 1] / height

    def mid(mask, values, default):
        v = values[mask]
        return (v.min() + v.max()) / 2 if len(v) > 5 else default

    centre_y = mid(ax < .08, y, (lo[1] + hi[1]) / 2 / height)

    def spine_y(level):
        return mid((np.abs(z - level) < .025) & (ax < .05), y, centre_y)

    # Torso half width: the first clear gap between body and arm, if there is one.
    row = np.sort(ax[(z > .60) & (z < .68)])
    half = .13
    if len(row) > 10:
        gaps = np.nonzero(np.diff(row) > .018)[0]
        gaps = [g for g in gaps if row[g] > .06]
        half = row[gaps[0]] if len(gaps) else row[-1]
        half = float(np.clip(half, .07, .16))

    j = {}
    shoulder_x = min(.112, half * .95 + .012)
    arm = (ax > half + .015) & (z > .3)
    reach = ax[arm].max() if arm.sum() > 20 else 0
    fitted = reach > .25
    if fitted:      # T-pose or A-pose: follow the centre line of the arm
        # Trace from the hand inwards, so that hips, skirts and jackets never get mixed in.
        edges = np.linspace(half + .015, reach, 17)
        tip = arm & (ax > reach - .03)
        last, line = float(np.median(z[tip])), []
        for a, b in list(zip(edges, edges[1:]))[::-1]:
            pick = arm & (ax >= a) & (ax <= b) & (np.abs(z - last) < .075 + (b - a))
            if pick.sum() > 5:
                low, high = np.percentile(z[pick], [4, 96])
                last = (low + high) / 2
                line.append(((a + b) / 2, mid(pick, y, centre_y), last))
        line = np.array(line[::-1])
        fitted = len(line) >= 5
    if fitted:
        inner = line[:max(4, len(line) // 2)]
        slope = np.polyfit(inner[:, 0], inner[:, 2], 1)
        sz = float(np.clip(np.polyval(slope, shoulder_x), .795, .84))
        path = np.vstack([[shoulder_x, inner[0, 1], sz], line[line[:, 0] > shoulder_x + .02]])
        run = np.concatenate([[0], np.cumsum(np.linalg.norm(np.diff(path, axis=0), axis=1))])

        def along(t):
            return tuple(np.interp(t * run[-1], run, path[:, i]) for i in range(3))

        j['upper_arm'] = tuple(path[0])
        e = along(.43)
        j['forearm'] = (e[0], e[1] + .004, e[2])    # slight bend tells IK which way to fold
        j['hand'], j['hand_end'] = along(.77), along(.98)
    else:
        out = max(half, .12)
        j['upper_arm'] = (shoulder_x, centre_y, .81)
        j['forearm'] = (out + .015, centre_y + .004, .635)
        j['hand'] = (out + .03, centre_y - .01, .49)
        j['hand_end'] = (out + .035, centre_y - .015, .40)
    j['shoulder'] = (.018, j['upper_arm'][1], j['upper_arm'][2] + .005)

    def leg(level, default_x):
        pick = (np.abs(z - level) < .02) & (ax < half * 1.35)
        # Only trust the slice if the legs are really separate there.
        if pick.sum() > 10 and ax[pick].min() > .004:
            return mid(pick, ax, default_x), mid(pick, y, centre_y)
        return default_x, centre_y

    kx, ky = leg(.285, .052)
    fx, fy = leg(.075, .052)
    j['thigh'] = (float(np.clip(kx, .045, .065)), spine_y(.52), .515)
    j['shin'] = (kx, ky - .004, .285)
    j['foot'] = (fx, fy, .045)
    sole = (z < .045) & (ax < half * 1.6)
    toe_y = y[sole].min() if sole.sum() > 5 else fy - .12
    if fy - toe_y < .05:
        toe_y = fy - .12
    j['toe'] = (fx + .004, fy + (toe_y - fy) * .68, .012)
    j['toe_end'] = (fx + .006, fy + (toe_y - fy) * .97, .012)
    for name, level in (('pelvis', .53), ('spine', .60), ('chest', .70), ('neck', .835),
                        ('head', .875), ('head_end', .995)):
        j[name] = (0, spine_y(min(level, .97)), level)
    return ({k: (v[0] * height, v[1] * height, v[2] * height + lo[2]) for k, v in j.items()},
            cx, height, lo[2])


SPINE = (('pelvis', 'root', 'spine'), ('spine', 'pelvis', 'chest'), ('chest', 'spine', 'neck'),
         ('neck', 'chest', 'head'), ('head', 'neck', 'head_end'))
LIMB = (('shoulder', 'chest', 'upper_arm'), ('upper_arm', 'shoulder', 'forearm'),
        ('forearm', 'upper_arm', 'hand'), ('hand', 'forearm', 'hand_end'),
        ('thigh', 'pelvis', 'shin'), ('shin', 'thigh', 'foot'), ('foot', 'shin', 'toe'),
        ('toe', 'foot', 'toe_end'))


def create_basic_rig(context, mesh):
    """Create a 22-bone skeleton fitted to the mesh. Does not bind it."""
    if mesh.type != 'MESH' or not mesh.data.vertices:
        raise ValueError('Select a non-empty mesh')
    object_mode(context)
    points = visible_points(context, mesh)
    if not len(points):
        raise ValueError('The mesh has no visible geometry')
    joints, cx, height, floor = fit_joints(points)
    cy = joints['pelvis'][1]
    data = bpy.data.armatures.new(mesh.name + '_FIGDEN_Bones')
    rig = bpy.data.objects.new(mesh.name + '_FIGDEN_Rig', data)
    (mesh.users_collection[0] if mesh.users_collection
     else context.collection).objects.link(rig)
    rig.matrix_world = Matrix.Translation((cx, cy, floor))
    rig.show_in_front = True
    data.display_type = 'STICK'
    select_only(context, [rig], rig)
    bpy.ops.object.mode_set(mode='EDIT')
    try:
        eb = data.edit_bones

        def point(joint, sign=1):
            x, y, z = joints[joint]
            return Vector((x * sign, y - cy, z - floor))

        root = eb.new('root')
        root.head, root.tail = (0, 0, 0), (0, height * .12, 0)
        root.use_deform = False
        for name, parent, end in SPINE:
            b = eb.new(name)
            b.head, b.tail = point(name), point(end)
            b.parent = eb[parent]
        # A character facing -Y has its LEFT side on +X.
        for side, sign in (('L', 1), ('R', -1)):
            for name, parent, end in LIMB:
                b = eb.new(f'{name}.{side}')
                b.head, b.tail = point(name, sign), point(end, sign)
                b.parent = eb.get(f'{parent}.{side}') or eb[parent]
                b.align_roll((0, -1, 0) if name not in ('foot', 'toe') else (0, 0, 1))
    finally:
        bpy.ops.object.mode_set(mode='OBJECT')
    return rig


def unweighted(mesh, names):
    groups = {g.index for g in mesh.vertex_groups if g.name in names}
    return [v.index for v in mesh.data.vertices
            if not any(g.group in groups and g.weight > 1e-4 for g in v.groups)]


def distance_weights(mesh, rig, indices):
    """Fallback skinning: weight vertices by distance to the nearest bones."""
    to_rig = np.array(rig.matrix_world.inverted() @ mesh.matrix_world)
    co = np.array([mesh.data.vertices[i].co for i in indices], dtype=np.float64)
    co = co @ to_rig[:3, :3].T + to_rig[:3, 3]
    bones = [b for b in rig.data.bones if b.use_deform]
    dist = []
    for b in bones:
        a, d = np.array(b.head_local), np.array(b.tail_local - b.head_local)
        t = np.clip((co - a) @ d / max(d @ d, 1e-12), 0, 1)
        dist.append(np.linalg.norm(co - a - t[:, None] * d, axis=1))
    dist = np.maximum(np.array(dist).T, 1e-6)
    near = np.argsort(dist, axis=1)[:, :3]
    w = 1 / np.take_along_axis(dist, near, 1) ** 4
    w /= w.sum(1, keepdims=True)
    groups = [mesh.vertex_groups.get(b.name) or mesh.vertex_groups.new(name=b.name)
              for b in bones]
    for row, i in enumerate(indices):
        for k in range(near.shape[1]):
            if w[row, k] > .02:
                groups[near[row, k]].add([i], float(w[row, k]), 'REPLACE')


def visible_copy(context, mesh, keep_id=False):
    """New mesh with only Mask modifiers and shape keys applied, in the rest pose.

    Returns (mesh data, original vertex index of every vertex). FIGDEN's own masks (skin
    hidden under clothes) are ignored, so dressing twice always starts from the full body.
    """
    hide = [m for m in mesh.modifiers if m.show_viewport
            and (m.type != 'MASK' or m.name.startswith('FIGDEN'))]
    old = mesh.data.attributes.get('figden_id')
    if old:
        mesh.data.attributes.remove(old)
    ids = mesh.data.attributes.new('figden_id', 'INT', 'POINT')
    ids.data.foreach_set('value', np.arange(len(mesh.data.vertices), dtype=np.int32))
    try:
        for m in hide:
            m.show_viewport = False
        mesh.data.update_tag()
        context.view_layer.update()
        depsgraph = context.evaluated_depsgraph_get()
        data = bpy.data.meshes.new_from_object(mesh.evaluated_get(depsgraph), depsgraph=depsgraph)
    finally:
        for m in hide:
            m.show_viewport = True
        mesh.data.attributes.remove(mesh.data.attributes['figden_id'])
    original = np.empty(len(data.vertices), dtype=np.int32)
    data.attributes['figden_id'].data.foreach_get('value', original)
    if not keep_id:
        data.attributes.remove(data.attributes['figden_id'])
    return data, original


def auto_weights(context, mesh, rig):
    """Blender's automatic weights, ignoring geometry hidden by Mask modifiers.

    MPFB bodies carry hidden helper geometry that makes automatic weights fail, so the
    visible part is weighted on a temporary copy and the result is copied back.
    """
    masks = [m for m in mesh.modifiers if m.type == 'MASK' and m.show_viewport]
    if not masks:
        select_only(context, [mesh, rig], rig)
        bpy.ops.object.parent_set(type='ARMATURE_AUTO', keep_transform=True)
        return
    temp = None
    data, original = visible_copy(context, mesh)
    try:
        temp = bpy.data.objects.new('FIGDEN temp', data)
        context.scene.collection.objects.link(temp)
        temp.matrix_world = mesh.matrix_world.copy()
        select_only(context, [temp, rig], rig)
        bpy.ops.object.parent_set(type='ARMATURE_AUTO', keep_transform=True)
        names = {g.index: g.name for g in temp.vertex_groups if g.name in rig.data.bones}
        target = {i: mesh.vertex_groups.get(n) or mesh.vertex_groups.new(name=n)
                  for i, n in names.items()}
        for v in data.vertices:
            for g in v.groups:
                if g.group in target and g.weight > 1e-4:
                    target[g.group].add([int(original[v.index])], g.weight, 'REPLACE')
    finally:
        if temp:
            bpy.data.objects.remove(temp)
        bpy.data.meshes.remove(data)
    select_only(context, [mesh, rig], rig)
    bpy.ops.object.parent_set(type='ARMATURE', keep_transform=True)


def visible_indices(context, mesh, indices):
    """Drop vertices that a Mask modifier hides (nobody needs a warning about those)."""
    hidden = set()
    for m in mesh.modifiers:
        group = mesh.vertex_groups.get(m.vertex_group) if m.type == 'MASK' else None
        if group and m.show_viewport:
            for i in indices:
                member = any(g.group == group.index and g.weight > m.threshold
                             for g in mesh.data.vertices[i].groups)
                if member == m.invert_vertex_group:
                    hidden.add(i)
    return [i for i in indices if i not in hidden]


def attach_meshes(context, rig, meshes):
    """Bind meshes with automatic weights. Returns (meshes bound, vertices repaired)."""
    object_mode(context)
    names = {b.name for b in rig.data.bones if b.use_deform}
    bound = repaired = 0
    # Bind in the rest pose, whatever pose or animation is currently showing.
    pose_position, rig.data.pose_position = rig.data.pose_position, 'REST'
    context.view_layer.update()
    try:
        for mesh in meshes:
            if mesh.type != 'MESH' or not mesh.data.vertices:
                continue
            skinned = any(m.type == 'ARMATURE' and m.object == rig for m in mesh.modifiers)
            if skinned and any(g.name in names for g in mesh.vertex_groups):
                continue
            if skinned:
                for m in [m for m in mesh.modifiers if m.type == 'ARMATURE' and m.object == rig]:
                    mesh.modifiers.remove(m)
            auto_weights(context, mesh, rig)
            loose = unweighted(mesh, names)
            if loose:
                distance_weights(mesh, rig, loose)
                repaired += len(visible_indices(context, mesh, loose))
            bound += 1
    finally:
        rig.data.pose_position = pose_position
    select_only(context, [rig], rig)
    return bound, repaired
