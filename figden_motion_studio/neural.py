"""Experimental phase-conditioned neural motion synthesis (NumPy CPU)."""
import bpy
import math
import numpy as np
from .advanced import rig_for
from .mocap import clips_for
from .facial import curves_action
from bpy_extras.anim_utils import action_get_channelbag_for_slot

def train(x,y,seed=42,steps=600):
    rng=np.random.default_rng(seed)
    w=rng.normal(0,.3,(x.shape[1],32))
    b=np.zeros(32)
    v=rng.normal(0,.1,(32,y.shape[1]))
    c=np.zeros(y.shape[1])
    for _ in range(steps):
        h=np.tanh(x@w+b)
        error=(h@v+c-y)/len(x)
        dh=(error@v.T)*(1-h*h)
        w-=.03*x.T@dh
        b-=.03*dh.sum(axis=0)
        v-=.03*h.T@error
        c-=.03*error.sum(axis=0)
    return w,b,v,c

def features(phase,style):
    return np.column_stack([np.sin(phase*2*np.pi),np.cos(phase*2*np.pi),np.sin(phase*4*np.pi),np.cos(phase*4*np.pi),np.full(len(phase),style)])

def normalize_quaternions(values,reference=None):
    """Normalize each WXYZ sample and preserve a consistent quaternion hemisphere."""
    q=np.array(values,dtype=float,copy=True)
    if q.ndim!=2 or q.shape[1]!=4 or not np.isfinite(q).all():
        raise ValueError('Invalid quaternion samples')
    previous=np.array(reference,dtype=float) if reference is not None else None
    for i in range(len(q)):
        norm=np.linalg.norm(q[i])
        if norm<1e-8:
            q[i]=previous if previous is not None else [1.,0.,0.,0.]
        else:
            q[i]/=norm
        if previous is not None and np.dot(q[i],previous)<0: q[i]*=-1
        previous=q[i].copy()
    return q

def rotation_groups(paths):
    groups={}
    for i,(path,axis) in enumerate(paths):
        groups.setdefault(path,[]).append((axis,i))
    result={}
    for path,items in groups.items():
        n=4 if path.endswith('rotation_quaternion') else 3
        if [axis for axis,_ in items]!=list(range(n)):
            raise ValueError('Examples must contain complete rotation vectors: '+path)
        result[path]=[i for _,i in items]
    return result

class FIGDEN_OT_neural_synthesis(bpy.types.Operator):
    bl_idname='figden.neural_synthesis'
    bl_label='Experimental Neural Dance Synthesis'
    def execute(self,context):
        try:
            s=context.scene.figden_settings
            rig=rig_for(context)
            names=list(dict.fromkeys(c.action.name for c in s.editor_clips if c.action))
            if not 2<=len(names)<=20: raise ValueError('Add 2 to 20 compatible example Actions to Clip Editor')
            samples=[]
            paths=None
            groups=None
            quaternion_reference={}
            for action,slot,lo,hi in clips_for(rig,names):
                bag=action_get_channelbag_for_slot(action,slot)
                curves={(f.data_path,f.array_index):f for f in bag.fcurves if f.data_path.endswith(('rotation_euler','rotation_quaternion'))}
                if paths is None:
                    paths=sorted(curves)
                    groups=rotation_groups(paths)
                if not paths or set(paths)!=set(curves): raise ValueError('Examples must share identical Euler/quaternion rotation channels')
                if len(paths)>240: raise ValueError('Too many channels')
                data=np.array([[curves[p].evaluate(t) for p in paths] for t in np.linspace(lo,hi,64)])
                for path,indices in groups.items():
                    if path.endswith('rotation_quaternion'):
                        data[:,indices]=normalize_quaternions(data[:,indices],quaternion_reference.get(path))
                        quaternion_reference.setdefault(path,data[0,indices].copy())
                    else:
                        data[:,indices]=np.unwrap(data[:,indices],axis=0)
                        if samples:
                            data[:,indices]-=2*np.pi*np.round((data[0,indices]-samples[0][0,indices])/(2*np.pi))
                samples.append(data)
            phase=np.linspace(0,1,64)
            x=np.concatenate([features(phase,i/(len(samples)-1)) for i in range(len(samples))])
            y=np.concatenate(samples)
            mean=y.mean(axis=0)
            scale=np.maximum(y.std(axis=0),.05)
            w,b,v,c=train(x,(y-mean)/scale,seed=s.neural_seed)
            fps=context.scene.render.fps/context.scene.render.fps_base
            frames=max(2,min(1440,round(s.duration*fps)))
            phase=np.linspace(0,1,frames)
            output=(np.tanh(features(phase,s.neural_blend)@w+b)@v+c)*scale+mean
            output=np.clip(output,y.min(axis=0),y.max(axis=0))
            if not np.isfinite(output).all(): raise ValueError('Nonfinite synthesis')
            for path,indices in groups.items():
                if path.endswith('rotation_quaternion'):
                    output[:,indices]=normalize_quaternions(output[:,indices],quaternion_reference[path])
            tracks={p:{i+1:float(value) for i,value in enumerate(output[:,j])} for j,p in enumerate(paths)}
            action=curves_action(rig,'FIGDEN Neural Dance Experiment',tracks,'OBJECT')
            action['figden_neural_blend']=s.neural_blend
            action['figden_neural_seed']=s.neural_seed
            s.motion=action.name
            self.report({'INFO'},'Generated experimental Action; review and save manually')
            return {'FINISHED'}
        except Exception as exc:
            self.report({'ERROR'},str(exc))
            return {'CANCELLED'}

CLASSES=(FIGDEN_OT_neural_synthesis,)

