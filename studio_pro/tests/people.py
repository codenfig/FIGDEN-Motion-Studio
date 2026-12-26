"""Line-up of the cartoon cast: python tests/people.py out.png [face|full] KEYS"""
from render import *
import figden_motion_studio_pro.cast as C
out, mode, keys = sys.argv[1:4]
f = fresh(); S = bpy.context.scene.figden_pro_settings
keys = list(C.meta()['cast']) if keys == 'ALL' else keys.split(',')
cam = setup(300, 300 if mode == 'face' else 430); sc = bpy.context.scene; sc.cycles.samples = 24; sc.cycles.max_bounces = 3
row = []
for k in keys:
    body, rig = C.create(bpy.context, k); rig.location.x = 0; bpy.context.view_layer.update()
    info = C.meta()['cast'][k]
    if mode != 'face' or len(sys.argv) > 4 or True:
        b = f.wardrobe.Body(bpy.context, body, rig)
        for g in info['outfit']: f.wardrobe.wear(bpy.context, b, g, physics=False)
        b.free()
    f.motions.apply_motion(rig, 'IDLE', 30); sc.frame_set(10)
    top = max((body.matrix_world @ v.co).z for v in body.data.vertices); h = info['head'] * top
    if len(sys.argv) > 4: C.set_face(rig, sys.argv[4])
    if mode == 'face': cam.data.ortho_scale = h * 1.75; look(cam, (0, 0, top - h * .5), (1.3, -5, top - h * .3))
    else: cam.data.ortho_scale = 2.35; look(cam, (0, 0, .95), (1.6, -5, 1.4))
    row.append(shot())
    for o in list(rig.children_recursive) + [rig]: bpy.data.objects.remove(o)
W_ = 6
while len(row) % W_ and len(row) > W_: row.append(np.zeros_like(row[0]))
if out == 'thumbs': sys.exit()
save([row[i:i + W_] for i in range(0, len(row), W_)], out)
