from render import *
out,rng=sys.argv[1:3]
f=fresh();S=bpy.context.scene.figden_easy_settings;ob,c=human(True,'male');S.character=mpfb_rig('standard/rig.default',ob,c,'weights.default')
cam=setup(130,175);look(cam,(0,0,.95),(2.4,-5,1.7));cam.data.ortho_scale=2.3;rows=[]
import inspect
keys=[k for k,m in f.motions.LIBRARY.items() if 'moves' in inspect.getsourcefile(m.func)];a,b=map(int,rng.split(':'))
print('MOVES',len(keys),len(f.motions.LIBRARY),list(enumerate(keys))[a:b]);row=[]
for k in keys[a:b]:
    f.motions.apply_motion(S.character,k,30,travel=False);e=S.character.animation_data.action.frame_range[1];row=[]
    for i in range(5): bpy.context.scene.frame_set(round(1+e*(i+.5)/5));row.append(shot())
    rows.append(row)
half=(len(rows)+1)//2
while len(rows)<2*half: rows.append([np.zeros_like(rows[0][0])]*5)
save([rows[i]+rows[i+half] for i in range(half)],out)
