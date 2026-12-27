"""Portraits for the Characters panel, and a test sheet of expressions, hats and dancing."""
from render import *
import figden_motion_studio_pro.cast as C
mode = sys.argv[1]
f = fresh(); sc = bpy.context.scene; S = sc.figden_pro_settings; W = f.wardrobe
cam = setup(160, 160) if mode == 'thumbs' else setup(300, 330)
sc.cycles.samples = 64 if mode == 'thumbs' else 20; sc.cycles.max_bounces = 3; sc.cycles.transparent_max_bounces = 16; sc.cycles.use_denoising = True
folder = os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'figden_motion_studio_pro', 'thumbnails')
if mode == 'thumbs':
    bpy.data.objects.remove(next(o for o in bpy.data.objects if o.name.startswith('Plane')))
    sc.render.film_transparent = True; sc.render.image_settings.color_mode = 'RGBA'
    sc.world.node_tree.nodes['Background'].inputs[0].default_value = (.7, .72, .8, 1)
    for k, info in C.meta()['cast'].items():
        S.physics = False; bpy.ops.figden_pro.add_character(person=k); r = S.character; r.location.x = 0
        f.motions.apply_motion(r, 'IDLE', 30); C.set_face(r, 'HAPPY'); sc.frame_set(5)
        b = f.rigging.detect_character(bpy.context, r)[0]; top = max(v.co.z for v in b.data.vertices); h = info['head'] * top
        cam.data.ortho_scale = h * 1.72; look(cam, (0, 0, top - h * .50), (1.1, -5, top - h * .2))
        sc.render.filepath = os.path.join(folder, f'CAST_{k}.png'); bpy.ops.render.render(write_still=True)
        for o in list(r.children_recursive) + [r]: bpy.data.objects.remove(o)
else:
    row = []
    def go(k, wear=(), face=None, motion='IDLE', frame=8, close=True):
        S.physics = not close; bpy.ops.figden_pro.add_character(person=k); r = S.character; r.location.x = 0; bpy.context.view_layer.update()
        for w in wear: bpy.ops.figden_pro.wear(style=w)
        S.click = 'PLAY'; bpy.ops.figden_pro.do_motion(motion=motion)
        if face: C.set_face(r, face)
        for i in range(1, frame + 1): sc.frame_set(i)
        b = f.rigging.detect_character(bpy.context, r)[0]; top = max(v.co.z for v in b.data.vertices); h = C.meta()['cast'][k]['head'] * top
        if close: cam.data.ortho_scale = h * 1.9; look(cam, (0, 0, top - h * .45), (1.1, -5, top - h * .2))
        else: cam.data.ortho_scale = top * 1.35; look(cam, (0, 0, top * .52), (1.6, -5, 1.4))
        row.append(shot())
        for o in list(r.children_recursive) + [r]: bpy.data.objects.remove(o)
    for who in ('ZURI', 'TOBI', 'MARCO', 'IMANI', 'AMINA'): go(who, face='SLEEPY')
    go('LENA', ['CAP'], 'HAPPY')
    go('TOBI', ['BUCKET_HAT'], 'LAUGH'); go('MARCO', ['TOP_HAT'], 'HAPPY')
    go('NIA', (), 'LAUGH', 'AFRO_DANCE', 24, False); go('ZURI', (), 'HAPPY', 'TWIST', 26, False)
    go('BABU', (), 'HAPPY', 'WAVE_HELLO', 40, False); go('IMANI', ['PUFFER_JACKET'], 'LAUGH', 'CELEBRATE', 16, False)
    save([row[:6], row[6:]], sys.argv[2])
