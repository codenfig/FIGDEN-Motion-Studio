"""Render the wardrobe pictures: python tests/thumbnails.py [first:last]"""
from render import *
a, b = map(int, (sys.argv[1] if len(sys.argv) > 1 else '0:999').split(':'))
only = sys.argv[2].split(',') if len(sys.argv) > 2 else None
folder = os.path.join(os.path.dirname(__file__), '..', 'figden_motion_studio_pro', 'thumbnails')
os.makedirs(folder, exist_ok=True)
from figden_motion_studio_pro import styles
for sex in ('male', 'female'):
    f = fresh(); ob, c = human(True, sex); rig = mpfb_rig('standard/rig.default', ob, c, 'weights.default')
    cam = setup(128, 128); sc = bpy.context.scene
    bpy.data.objects.remove(next(o for o in bpy.data.objects if o.type == 'MESH' and o.name.startswith('Plane')))
    sc.render.film_transparent = True; sc.cycles.samples = 24; sc.cycles.use_denoising = True; sc.render.image_settings.color_mode = 'RGBA'
    sc.world.node_tree.nodes['Background'].inputs[0].default_value = (.75, .78, .85, 1)
    W = f.wardrobe; body = W.Body(bpy.context, ob, rig); ob.hide_render = True
    for i, (k, s) in enumerate(styles.STYLES.items()):
        if not a <= i < b or (only and k not in only) or (sex == 'male') != ('M' in s.who): continue
        W.wear(bpy.context, body, k, physics=False)
        o = W.garments(rig)[0]; pts = [o.matrix_world @ v.co for v in o.data.vertices]
        if s.kind == 'SHOES': pts = [p for p in pts if p.x > 0]
        lo, hi = [Vector(g(p[j] for p in pts) for j in range(3)) for g in (min, max)]
        mid = (lo + hi) / 2; cam.data.ortho_scale = max(hi.z - lo.z, (hi.x - lo.x) * 1.02, .22) * 1.12
        look(cam, mid, mid + Vector((1.3, -5, .8)))
        sc.render.filepath = os.path.join(folder, k + '.png'); bpy.ops.render.render(write_still=True)
        W.take_off(rig, o)
