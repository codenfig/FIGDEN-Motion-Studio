"""Large front and three-quarter portraits: python tests/faces.py out.png KEYS [FACE]"""
from render import *
import figden_motion_studio_pro.cast as C
out, keys = sys.argv[1:3]; face = sys.argv[3] if len(sys.argv) > 3 else 'NEUTRAL'
f = fresh(); sc = bpy.context.scene; S = sc.figden_pro_settings; S.physics = False
cam = setup(400, 400); sc.cycles.samples = 40; sc.cycles.max_bounces = 3; sc.cycles.use_denoising = False
sun = bpy.data.objects['sun']; sun.data.energy = 1.6; sun.data.angle = .6; sun.rotation_euler = (.75, .15, .35)
sc.world.node_tree.nodes['Background'].inputs[0].default_value = (.55, .57, .62, 1)
a, b = [], []
for k in (list(C.meta()['cast']) if keys == 'ALL' else keys.split(',')):
    S.dressed = len(sys.argv) > 4
    bpy.ops.figden_pro.add_character(person=k); r = S.character; r.location.x = 0
    if not S.dressed: bpy.ops.figden_pro.wear(style='TSHIRT')
    C.set_face(r, face); bpy.context.view_layer.update()
    m = f.rigging.detect_character(bpy.context, r)[0]; top = max(v.co.z for v in m.data.vertices); h = C.meta()['cast'][k]['head'] * top
    cam.data.ortho_scale = h * 1.65
    look(cam, (0, 0, top - h * .45), (0, -5, top - h * .40)); a.append(shot())
    look(cam, (0, 0, top - h * .45), (2.8, -4, top - h * .25)); b.append(shot())
    for o in list(r.children_recursive) + [r]: bpy.data.objects.remove(o)
W_ = 4; rows = []
for i in range(0, len(a), W_):
    for q in (a, b):
        row = q[i:i + W_]; rows.append(row + [np.zeros_like(a[0])] * (W_ - len(row)))
save(rows, out)
