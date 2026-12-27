"""Every style on a male and female body: python tests/catalogue.py out.png KEY[,KEY] [MOTION] [frame]"""
from render import *
import traceback
if __name__ == '__main__':
    out, keys, motion, frame = sys.argv[1], sys.argv[2], sys.argv[3], int(sys.argv[4])
    sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
    from figden_motion_studio_pro import styles
    keys = [s for p in styles.PARTS for s in styles.STYLES if styles.STYLES[s].part == p[0]] if keys == 'ALL' else keys.split(',')
    if len(sys.argv) > 5: a, b = map(int, sys.argv[5].split(':')); keys = keys[a:b]
    shots = []
    for sex in (sys.argv[6].split('+') if len(sys.argv) > 6 else ('male', 'female')):
        mine = [k for k in keys if (('M' if sex == 'male' else 'W') in styles.STYLES[k].who if k in styles.STYLES else ('M' if sex == 'male' else 'W') in styles.OUTFITS[k][1])
                and not (k in styles.STYLES and sex == 'female' and 'M' in styles.STYLES[k].who)]
        if not mine: continue
        f = fresh(); S = bpy.context.scene.figden_pro_settings
        ob, c = human(True, sex); rig = S.character = mpfb_rig('standard/rig.default', ob, c, 'weights.default')
        S.category = f.motions.LIBRARY[motion].category; S.motion = motion; S.cycles = 2; bpy.ops.figden_pro.apply_motion()
        cam = setup(200, 330); look(cam, (0, 0, .9), (2.4, -5, 1.6))
        bpy.context.scene.cycles.samples = 10
        skin = bpy.data.materials.new('skin'); skin.use_nodes = True
        skin.node_tree.nodes['Principled BSDF'].inputs[0].default_value = (.30, .15, .085, 1); ob.data.materials.append(skin)
        W = f.wardrobe
        for k in mine:
            for o in W.garments(rig): W.take_off(rig, o)
            bpy.context.scene.frame_set(1)
            b = W.Body(bpy.context, ob, rig)
            try:
                for g in (styles.OUTFITS[k][2] if k in styles.OUTFITS else [k]): W.wear(bpy.context, b, g)
            except Exception: print('FAILED', k); traceback.print_exc()
            b.free()
            for i in range(1, frame + 1): bpy.context.scene.frame_set(i)
            shots.append(shot()); print('OK', len(shots), sex, k)
    while len(shots) % 10: shots.append(np.zeros_like(shots[0]))
    save([shots[i:i + 10] for i in range(0, len(shots), 10)], out)
