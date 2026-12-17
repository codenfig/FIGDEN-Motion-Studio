"""Experimental phase-conditioned neural motion synthesis (NumPy CPU)."""
import bpy
import math
import json
import os
import re
import uuid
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


MAX_MODEL_BYTES=4_000_000
MODEL_PATTERN=r'[0-9a-f]{32}\.model\.json'

def rig_basis(rig,paths):
    result={}
    for path,_ in paths:
        if not path.startswith('pose.bones[') or path.rsplit('.',1)[-1] not in ('rotation_euler','rotation_quaternion'):
            raise ValueError('Invalid model rotation path')
        bone=rig.path_resolve(path.rsplit('.',1)[0])
        if bone.path_from_id(path.rsplit('.',1)[-1])!=path: raise ValueError('Noncanonical rotation path')
        if (bone.rotation_mode=='QUATERNION')!=path.endswith('rotation_quaternion') or bone.rotation_mode=='AXIS_ANGLE':
            raise ValueError('Incompatible rotation mode')
        chain=[]
        while bone:
            chain.append([bone.name,bone.rotation_mode,[round(float(v),5) for row in bone.bone.matrix_local for v in row]])
            bone=bone.parent
        result[path]=chain
    return result

def fit_model(rig,s):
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
    return {'schema':1,'kind':'figden_phase_model','name':s.neural_model_name.strip() or 'Dance Style',
            'seed':s.neural_seed,'paths':[list(p) for p in paths],'basis':rig_basis(rig,paths),
            'weights':[a.tolist() for a in (w,b,v,c)],'mean':mean.tolist(),'scale':scale.tolist(),
            'minimum':y.min(axis=0).tolist(),'maximum':y.max(axis=0).tolist(),
            'references':{p:a.tolist() for p,a in quaternion_reference.items()}}

def validate_model(model):
    if model.get('schema')!=1 or model.get('kind')!='figden_phase_model':
        raise ValueError('Not a FIGDEN phase model')
    paths=model['paths']
    if not isinstance(paths,list) or not 1<=len(paths)<=240: raise ValueError('Invalid channel count')
    if any(not isinstance(p,list) or len(p)!=2 or not isinstance(p[0],str) or len(p[0])>512 or
           not p[0].startswith('pose.bones[') or p[0].rsplit('.',1)[-1] not in ('rotation_euler','rotation_quaternion')
           or type(p[1]) is not int for p in paths): raise ValueError('Invalid channels')
    paths=[tuple(p) for p in paths]
    if paths!=sorted(set(paths)): raise ValueError('Unordered or duplicate channels')
    groups=rotation_groups(paths)
    if not isinstance(model['name'],str) or len(model['name'])>128 or type(model['seed']) is not int or not 0<=model['seed']<=1000000:
        raise ValueError('Invalid model metadata')
    n=len(paths)
    def numeric(value,shape):
        a=np.asarray(value,dtype=float)
        if a.shape!=shape or not np.isfinite(a).all() or np.max(np.abs(a))>1e6:
            raise ValueError('Invalid model dimensions or numerical values')
        return a
    if len(model['weights'])!=4: raise ValueError('Invalid weights')
    weights=[numeric(a,shape) for a,shape in zip(model['weights'],[(5,32),(32,),(32,n),(n,)])]
    mean,scale,minimum,maximum=[numeric(model[k],(n,)) for k in ('mean','scale','minimum','maximum')]
    if np.any(scale<.00001) or np.any(minimum>maximum): raise ValueError('Invalid normalization')
    references={}
    if set(model['references'])!={p for p in groups if p.endswith('rotation_quaternion')}: raise ValueError('Invalid quaternion references')
    for p,v in model['references'].items():
        references[p]=numeric(v,(4,))
        if abs(np.linalg.norm(references[p])-1)>.001: raise ValueError('Invalid reference quaternion')
    if set(model['basis'])!=set(groups): raise ValueError('Invalid rig profile')
    for chain in model['basis'].values():
        if not isinstance(chain,list) or not 1<=len(chain)<=128: raise ValueError('Invalid rig ancestry')
        for row in chain:
            if not isinstance(row,list) or len(row)!=3 or not all(isinstance(v,str) and len(v)<=512 for v in row[:2]):
                raise ValueError('Invalid rest basis')
            numeric(row[2],(16,))
    return paths,groups,weights,mean,scale,minimum,maximum,references

def decode_model(data):
    if len(data)>MAX_MODEL_BYTES: raise ValueError('Model exceeds size limit')
    model=json.loads(data)
    validate_model(model)
    return model

def model_entries():
    from .library import directory
    result=[]
    for p in sorted(directory().glob('*.model.json')):
        if not re.fullmatch(MODEL_PATTERN,p.name): continue
        try:
            if p.stat().st_size>MAX_MODEL_BYTES: continue
            model=decode_model(p.read_bytes())
            result.append((p.name,model['name']))
        except (OSError,ValueError,KeyError,TypeError): continue
    return result

def save_model(root,model):
    validate_model(model)
    data=json.dumps(model,allow_nan=False,separators=(',',':')).encode()
    if len(data)>MAX_MODEL_BYTES: raise ValueError('Model exceeds size limit')
    name=uuid.uuid4().hex+'.model.json'
    temp=root/(name+'.tmp')
    try:
        with temp.open('xb') as out: out.write(data)
        os.replace(temp,root/name)
    finally:
        if temp.exists(): temp.unlink()
    return name

def load_model(root,name):
    if not re.fullmatch(MODEL_PATTERN,name): raise ValueError('Invalid model ID')
    p=root/name
    if p.stat().st_size>MAX_MODEL_BYTES: raise ValueError('Model exceeds size limit')
    return decode_model(p.read_bytes())

def synthesize(context,rig,s,model):
    paths,groups,weights,mean,scale,minimum,maximum,references=validate_model(model)
    if rig_basis(rig,paths)!=model['basis']: raise ValueError('Model requires the original compatible rest rig and rotation modes')
    from .universal_rig import require_fk
    require_fk(rig,[rig.path_resolve(p.rsplit('.',1)[0]) for p in groups])
    w,b,v,c=weights
    fps=context.scene.render.fps/context.scene.render.fps_base
    frames=max(2,min(1440,round(s.duration*fps)))
    phase=np.linspace(0,1,frames)
    output=(np.tanh(features(phase,s.neural_blend)@w+b)@v+c)*scale+mean
    output=np.clip(output,minimum,maximum)
    if not np.isfinite(output).all(): raise ValueError('Nonfinite synthesis')
    for path,indices in groups.items():
        if path.endswith('rotation_quaternion'):
            output[:,indices]=normalize_quaternions(output[:,indices],references[path])
    tracks={p:{i+1:float(value) for i,value in enumerate(output[:,j])} for j,p in enumerate(paths)}
    action=curves_action(rig,'FIGDEN Neural / '+model['name'],tracks,'OBJECT')
    action['figden_neural_blend']=s.neural_blend
    action['figden_neural_seed']=model['seed']
    s.motion=action.name
    return action

class FIGDEN_OT_neural_synthesis(bpy.types.Operator):
    bl_idname='figden.neural_synthesis'
    bl_label='Experimental Neural Dance Synthesis'
    def execute(self,context):
        try:
            s=context.scene.figden_settings; rig=rig_for(context)
            synthesize(context,rig,s,fit_model(rig,s))
            self.report({'INFO'},'Generated experimental Action; review and save manually')
            return {'FINISHED'}
        except Exception as exc:
            self.report({'ERROR'},str(exc)); return {'CANCELLED'}

class FIGDEN_OT_train_style_model(bpy.types.Operator):
    bl_idname='figden.train_style_model'
    bl_label='Train & Save Style Model'
    def execute(self,context):
        try:
            from .library import directory
            s=context.scene.figden_settings
            model=fit_model(rig_for(context),s)
            s.neural_model_id=save_model(directory(),model)
            self.report({'INFO'},'Saved local model weights; no training clips or video stored in model')
            return {'FINISHED'}
        except Exception as exc:
            self.report({'ERROR'},str(exc)); return {'CANCELLED'}

class FIGDEN_OT_generate_style_model(bpy.types.Operator):
    bl_idname='figden.generate_style_model'
    bl_label='Generate from Saved Model'
    model_id:bpy.props.StringProperty()
    def execute(self,context):
        try:
            from .library import directory
            s=context.scene.figden_settings
            name=self.model_id or s.neural_model_id
            synthesize(context,rig_for(context),s,load_model(directory(),name))
            s.neural_model_id=name
            self.report({'INFO'},'Generated Action from persistent model; review before use')
            return {'FINISHED'}
        except Exception as exc:
            self.report({'ERROR'},str(exc)); return {'CANCELLED'}

class FIGDEN_PT_style_models(bpy.types.Panel):
    bl_label='Saved Neural Style Models'
    bl_idname='FIGDEN_PT_style_models'
    bl_space_type='VIEW_3D'
    bl_region_type='UI'
    bl_category='FIGDEN'
    bl_options={'DEFAULT_CLOSED'}
    def draw(self,context):
        s=context.scene.figden_settings; l=self.layout
        l.prop(s,'neural_model_name')
        l.prop(s,'neural_seed')
        l.operator('figden.train_style_model',icon='FILE_TICK')
        l.prop(s,'neural_blend'); l.prop(s,'duration')
        # Avoid reading model weights on every redraw; explicit ID or small filename list.
        l.prop(s,'neural_model_id')
        l.operator('figden.generate_style_model')
        l.operator('figden.choose_style_model',icon='FILE_FOLDER')
        l.separator()
        l.prop(s,'neural_cycle_beats'); l.prop(s,'neural_performance_prompt')
        l.prop(s,'dance_variety'); l.prop(s,'dance_seed'); l.prop(s,'intensity')
        l.prop(s,'dance_music')
        if s.dance_music:
            l.prop(s,'audio_path'); l.prop(s,'beat_analyze_audio')
        l.prop(s,'bpm')
        l.operator('figden.neural_performance',icon='PLAY')

class FIGDEN_OT_choose_style_model(bpy.types.Operator):
    bl_idname='figden.choose_style_model'
    bl_label='Choose Saved Style Model'
    filepath:bpy.props.StringProperty(subtype='FILE_PATH')
    filter_glob:bpy.props.StringProperty(default='*.model.json',options={'HIDDEN'})
    def invoke(self,context,event):
        from .library import directory
        self.filepath=str(directory())+os.sep
        context.window_manager.fileselect_add(self)
        return {'RUNNING_MODAL'}
    def execute(self,context):
        try:
            from pathlib import Path
            from .library import directory
            p=Path(bpy.path.abspath(self.filepath))
            if p.parent.resolve()!=directory().resolve(): raise ValueError('Choose a model within the FIGDEN Motion Library')
            model=load_model(directory(),p.name)
            context.scene.figden_settings.neural_model_id=p.name
            self.report({'INFO'},'Selected '+model['name'])
            return {'FINISHED'}
        except Exception as exc:
            self.report({'ERROR'},str(exc)); return {'CANCELLED'}

CLASSES=(FIGDEN_OT_neural_synthesis,FIGDEN_OT_train_style_model,FIGDEN_OT_generate_style_model,FIGDEN_OT_choose_style_model,FIGDEN_PT_style_models)
