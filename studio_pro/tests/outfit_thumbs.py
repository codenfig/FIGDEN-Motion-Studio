"""Pictures of the complete outfits, worn by the cast: python tests/outfit_thumbs.py [first:last] [KEY,KEY]"""
from render import *
a, b = map(int, (sys.argv[1] if len(sys.argv) > 1 else '0:999').split(':'))
only = sys.argv[2].split(',') if len(sys.argv) > 2 else None
folder = os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'figden_motion_studio_pro', 'thumbnails')
f = fresh(); sc = bpy.context.scene; S = sc.figden_pro_settings
cam = setup(168, 168); sc.cycles.samples = 24; sc.cycles.max_bounces = 3; sc.cycles.transparent_max_bounces = 16; sc.cycles.use_denoising = True
bpy.data.objects.remove(next(o for o in bpy.data.objects if o.name.startswith('Plane')))
sc.render.film_transparent = True; sc.render.image_settings.color_mode = 'RGBA'
sc.world.node_tree.nodes['Background'].inputs[0].default_value = (.7, .72, .8, 1)
jobs = [(k, w) for k, o in f.styles.OUTFITS.items() for w in o[1]]
CAST = {'M': ('MARCO', 'JABARI', 'KENJI'), 'W': ('LENA', 'ZURI', 'NIA')}
count = {'M': 0, 'W': 0}
S.physics = S.dressed = False
for i, (k, w) in enumerate(jobs):
    african = f.styles.OUTFITS[k][3] == 'AFRICAN'
    who = CAST[w][count[w] % 3] if not african else {'M': 'JABARI', 'W': ('ZURI', 'NIA')[count[w] % 2]}[w]
    count[w] += 1
    if not a <= i < b or (only and k not in only): continue
    bpy.ops.figden_pro.add_character(person=who); r = S.character; r.location.x = 0
    f.motions.apply_motion(r, 'MODEL_POSE' if w == 'W' and 'SKIRT' not in k else 'IDLE', 30); f.cast.set_face(r, 'HAPPY')
    bpy.ops.figden_pro.wear_outfit(outfit=k); sc.frame_set(5)
    body = next(o for o in r.children if o.get('figden_body')); top = max(v.co.z for v in body.data.vertices) * r.scale.z
    cam.data.ortho_scale = top * 1.16; look(cam, (0, 0, top * .53), (1.4, -5, top * .53 + .7))
    sc.render.filepath = os.path.join(folder, f'OUTFIT_{k}_{w}.png'); bpy.ops.render.render(write_still=True)
    for o in list(r.children_recursive) + [r]: bpy.data.objects.remove(o)
