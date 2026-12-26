"""Contact sheet renderer: python tests/render.py out.png rig motion[,motion...]"""
import sys, math
from fixtures import *
import numpy as np


def look(cam, at, frm):
    cam.location = frm
    cam.rotation_euler = (Vector(at) - Vector(frm)).to_track_quat('-Z', 'Y').to_euler()


def setup(w=200, h=260):
    sc = bpy.context.scene
    try: sc.render.engine = 'CYCLES'
    except TypeError: pass
    sc.cycles.samples, sc.cycles.use_denoising, sc.cycles.device = 6, False, 'CPU'
    sc.cycles.max_bounces = 1
    sc.render.resolution_x, sc.render.resolution_y = w, h
    sc.view_settings.view_transform = 'Standard'
    cam = bpy.data.objects.new('cam', bpy.data.cameras.new('cam')); sc.collection.objects.link(cam)
    cam.data.type = 'ORTHO'; cam.data.ortho_scale = 2.2
    look(cam, (0, 0, .92), (3.2, -5, 1.9)); sc.camera = cam
    sun = bpy.data.objects.new('sun', bpy.data.lights.new('sun', 'SUN')); sc.collection.objects.link(sun)
    sun.data.energy = 2.2; sun.rotation_euler = (.7, .1, .6)
    w = bpy.data.worlds.new('w'); sc.world = w; w.use_nodes = True
    w.node_tree.nodes['Background'].inputs[0].default_value = (.25, .28, .34, 1)
    bpy.ops.mesh.primitive_plane_add(size=80)
    mat = bpy.data.materials.new('floor'); mat.diffuse_color = (.1, .1, .1, 1); mat.use_nodes = True
    mat.node_tree.nodes['Principled BSDF'].inputs[0].default_value = (.12, .13, .16, 1)
    bpy.context.object.data.materials.append(mat)
    return cam


def shot(path=f'/tmp/shot{os.getpid()}.png'):
    sc = bpy.context.scene
    sc.render.filepath = path; bpy.ops.render.render(write_still=True)
    im = bpy.data.images.load(path, check_existing=False)
    a = np.empty(im.size[0] * im.size[1] * 4, np.float32); im.pixels.foreach_get(a)
    a = a.reshape(im.size[1], im.size[0], 4)[::-1].copy(); bpy.data.images.remove(im)
    return a


def save(rows, out):
    a = np.vstack([np.hstack(r) for r in rows])[::-1]
    im = bpy.data.images.new('o', a.shape[1], a.shape[0]); im.pixels.foreach_set(a.astype(np.float32).ravel())
    im.filepath_raw = out; im.file_format = 'PNG'; im.save()


if __name__ == '__main__':
    out, kind, names = sys.argv[1:4]
    f = fresh(); S = bpy.context.scene.figden_easy_settings
    ob, c = human(on_floor=True)
    if kind == 'auto':
        bpy.ops.figden_easy.create_rig()
    else:
        S.character = mpfb_rig('standard/rig.' + kind, ob, c, 'weights.' + kind)
    setup()
    rows = []
    keys = list(f.motions.LIBRARY) if names == 'ALL' else names.split(',')
    for k in keys:
        m = f.motions.LIBRARY[k]
        S.category = m.category; S.motion = k; S.cycles = 1
        bpy.ops.figden_easy.apply_motion()
        e = bpy.context.scene.frame_end; row = []
        for i in range(6):
            bpy.context.scene.frame_set(round(1 + (e - 1) * i / (6 if m.loop else 5)))
            row.append(shot())
        rows.append(row)
    save(rows, out)
