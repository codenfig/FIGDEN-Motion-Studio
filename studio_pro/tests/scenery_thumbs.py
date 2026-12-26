"""Pictures for the Scenery panel."""
from render import *
import figden_motion_studio_pro.scenery as Z
folder = os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'figden_motion_studio_pro', 'thumbnails')
for k in Z.ITEMS:
    f = fresh(); sc = bpy.context.scene; cam = setup(160, 160); sc.cycles.samples = 64
    for o in [o for o in bpy.data.objects if o.type == 'MESH']: bpy.data.objects.remove(o)
    sc.render.film_transparent = True; sc.render.image_settings.color_mode = 'RGBA'
    o = Z.add(bpy.context, k); o.location = (0, 0, 0); bpy.context.view_layer.update()
    c = [Vector(v) for v in o.bound_box]; lo = [min(v[i] for v in c) for i in range(3)]; hi = [max(v[i] for v in c) for i in range(3)]
    s = max(hi[i] - lo[i] for i in range(3)); m = [(lo[i] + hi[i]) / 2 for i in range(3)]
    look(cam, m, (m[0] + s * .5, m[1] - s * 1.6, m[2] + s * .45)); cam.data.ortho_scale = s * 1.12; cam.data.clip_end = 200
    sc.render.filepath = os.path.join(folder, f'SCENE_{k}.png'); bpy.ops.render.render(write_still=True)
os._exit(0)
