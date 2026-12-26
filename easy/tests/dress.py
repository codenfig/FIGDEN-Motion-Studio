"""Clothing contact sheet: python tests/dress.py out.png rig garment+garment MOTION [frames] [cloth]"""
from render import *
import time
if __name__ == '__main__':
    out, kind, sets, key = sys.argv[1:5]
    rows = []
    for outfit in sets.split(','):
        f = fresh(); S = bpy.context.scene.figden_easy_settings
        ob, c = human(True)
        if kind == 'auto': bpy.ops.figden_easy.create_rig(); rig = S.character
        else: rig = S.character = mpfb_rig('standard/rig.' + kind, ob, c, 'weights.' + kind)
        m = f.motions.LIBRARY[key]; S.category = m.category; S.motion = key; S.cycles = 2
        bpy.ops.figden_easy.apply_motion()
        t = time.time()
        b = f.wardrobe.Body(bpy.context, ob, rig)
        for g in outfit.split('+'):
            o = f.wardrobe.make(bpy.context, b, g)
            print(g, len(o.data.vertices), round(time.time() - t, 2), 's'); t = time.time()
        b.free()
        setup(240, 340); row = []
        skin = bpy.data.materials.new('skin'); skin.use_nodes = True
        skin.node_tree.nodes['Principled BSDF'].inputs[0].default_value = (.32, .16, .09, 1); ob.data.materials.append(skin)
        want = [1, 12, 24, 36, 48]
        t = time.time()
        for i in range(1, want[-1] + 1):
            bpy.context.scene.frame_set(i)
            if i in want: row.append(shot())
        print('sim', round(time.time() - t, 2)); rows.append(row)
    save(rows, out)
