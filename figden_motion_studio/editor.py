"""Native list editor for reusable motion capture arrangements."""
import bpy
import json
import math
import os
from .advanced import rig_for
from .mocap import clips_for

class FIGDEN_Clip(bpy.types.PropertyGroup):
    action: bpy.props.PointerProperty(type=bpy.types.Action)
    seconds: bpy.props.FloatProperty(name='Duration seconds',default=8,min=.1,max=120)
    speed: bpy.props.FloatProperty(name='Speed multiplier',default=1,min=.25,max=4)
    source_start: bpy.props.FloatProperty(name='Source start offset (frames)',default=0,min=0)
    source_end: bpy.props.FloatProperty(name='Source end offset (0 = end)',default=0,min=0)
    blend: bpy.props.FloatProperty(name='Incoming crossfade seconds',default=.5,min=0,max=5)

def rows(s):
    return [dict(action=c.action.name if c.action else '',seconds=c.seconds,speed=c.speed,blend=c.blend,source_start=c.source_start,source_end=c.source_end) for c in s.editor_clips]

def replace_rows(s,data):
    s.editor_clips.clear()
    for row in data:
        c=s.editor_clips.add()
        c.action=bpy.data.actions.get(row['action'])
        c.seconds=row['seconds']
        c.speed=row['speed']
        c.blend=row['blend']
        c.source_start=row.get('source_start',0)
        c.source_end=row.get('source_end',0)
    s.editor_index=0

def validated(context,data):
    if not isinstance(data,list) or not 1<=len(data)<=1000:
        raise ValueError('Expected 1 to 1000 clips')
    rig=rig_for(context)
    for row in data:
        if not isinstance(row,dict) or not {'action','seconds','speed','blend'}<=set(row)<= {'action','seconds','speed','blend','source_start','source_end'} or not isinstance(row['action'],str):
            raise ValueError('Invalid clip record')
        for key,lo,hi in [('seconds',.1,120),('speed',.25,4),('blend',0,5)]:
            v=row[key]
            if type(v) not in (int,float) or not math.isfinite(v) or not lo<=v<=hi:
                raise ValueError('Invalid '+key)
        _,_,lo,hi=clips_for(rig,[row['action']])[0]
        for key in ('source_start','source_end'):
            v=row.get(key,0)
            if type(v) not in (int,float) or not math.isfinite(v) or not 0<=v<=hi-lo:
                raise ValueError('Invalid '+key+' for '+row['action'])
        if (row.get('source_end',0) or hi-lo)-row.get('source_start',0)<1:
            raise ValueError('Source trim must span at least one frame')
    return data

class FIGDEN_UL_clips(bpy.types.UIList):
    def draw_item(self,context,layout,data,item,icon,active_data,active_propname,index):
        row=layout.row()
        row.label(text=item.action.name if item.action else 'Choose Action',icon='ACTION')
        row.label(text=f'{item.seconds/item.speed:.2f}s')

class FIGDEN_OT_clip_edit(bpy.types.Operator):
    bl_idname='figden.clip_edit'
    bl_label='Edit Choreography List'
    bl_options={'REGISTER','UNDO'}
    operation:bpy.props.EnumProperty(items=[(x,x.title(),'') for x in ('ADD','REMOVE','DUPLICATE','UP','DOWN','DISCOVER')])
    def execute(self,context):
        s=context.scene.figden_settings
        c=s.editor_clips
        i=s.editor_index
        op=self.operation
        try:
            if op=='DISCOVER':
                rig=rig_for(context)
                names=[]
                for a in bpy.data.actions:
                    try: clips_for(rig,[a.name])
                    except ValueError: continue
                    if not any(item.action==a for item in c): names.append(a.name)
                if not names: raise ValueError('No new compatible bone Actions; existing clips are retained')
                if len(c)+len(names)>1000: raise ValueError('Clip limit exceeded')
                for name in names:
                    item=c.add()
                    item.action=bpy.data.actions[name]
                    item.action.use_fake_user=True
                s.editor_index=len(c)-1
            elif op=='ADD':
                if len(c)>=1000: raise ValueError('Clip limit exceeded')
                item=c.add()
                item.action=bpy.data.actions.get(s.motion)
                s.editor_index=len(c)-1
            elif not 0<=i<len(c):
                raise ValueError('Select a clip')
            elif op=='REMOVE':
                c.remove(i)
                s.editor_index=max(0,min(i,len(c)-1))
            elif op=='DUPLICATE':
                if len(c)>=1000: raise ValueError('Clip limit exceeded')
                a,sec,spd,blend=c[i].action,c[i].seconds,c[i].speed,c[i].blend
                lo,hi=c[i].source_start,c[i].source_end
                item=c.add()
                item.action=a
                item.seconds=sec
                item.speed=spd
                item.blend=blend
                item.source_start=lo
                item.source_end=hi
                c.move(len(c)-1,i+1)
                s.editor_index=i+1
            elif op in ('UP','DOWN'):
                j=i+(-1 if op=='UP' else 1)
                if 0<=j<len(c):
                    c.move(i,j)
                    s.editor_index=j
            return {'FINISHED'}
        except Exception as exc:
            self.report({'ERROR'},str(exc))
            return {'CANCELLED'}

class FIGDEN_OT_clip_file(bpy.types.Operator):
    bl_idname='figden.clip_file'
    bl_label='Choreography JSON'
    filepath:bpy.props.StringProperty(subtype='FILE_PATH')
    save:bpy.props.BoolProperty(default=True)
    def invoke(self,context,event):
        context.window_manager.fileselect_add(self)
        return {'RUNNING_MODAL'}
    def execute(self,context):
        s=context.scene.figden_settings
        try:
            path=bpy.path.abspath(self.filepath)
            if self.save:
                data=validated(context,rows(s))
                with open(bpy.path.ensure_ext(path,'.json'),'x',encoding='utf8') as f:
                    json.dump({'schema':2,'clips':data},f,indent=2)
            else:
                if os.path.getsize(path)>2000000: raise ValueError('JSON too large')
                with open(path,encoding='utf8') as f: data=json.load(f)
                if not isinstance(data,dict) or data.get('schema') not in (1,2): raise ValueError('Unsupported schema')
                replace_rows(s,validated(context,data.get('clips')))
            return {'FINISHED'}
        except Exception as exc:
            self.report({'ERROR'},str(exc))
            return {'CANCELLED'}

def schedule(context):
    s=context.scene.figden_settings
    data=validated(context,rows(s))
    fps=context.scene.render.fps/context.scene.render.fps_base
    cursor=1.
    plan=[]
    for row in data:
        length=row['seconds']/row['speed']*fps
        if length<2: raise ValueError('Each clip must span at least two frames')
        overlap=min(row['blend']*fps,length*.4,(plan[-1][2]-plan[-1][1])*.4) if plan else 0
        start=cursor-overlap
        end=start+length
        plan.append((row['action'],start,end,overlap))
        cursor=end
    return plan

class FIGDEN_OT_clip_jump(bpy.types.Operator):
    bl_idname='figden.clip_jump'
    bl_label='Jump to Selected Clip'
    def execute(self,context):
        try:
            plan=schedule(context)
            i=context.scene.figden_settings.editor_index
            if not 0<=i<len(plan): raise ValueError('Select a clip')
            frame=plan[i][1]
            context.scene.frame_set(math.floor(frame),subframe=frame%1)
            return {'FINISHED'}
        except Exception as exc:
            self.report({'ERROR'},str(exc))
            return {'CANCELLED'}

class FIGDEN_PT_editor(bpy.types.Panel):
    bl_label='Visual Choreography Editor'
    bl_idname='FIGDEN_PT_editor'
    bl_space_type='VIEW_3D'
    bl_region_type='UI'
    bl_category='FIGDEN'
    def draw(self,context):
        s=context.scene.figden_settings
        self.layout.template_list('FIGDEN_UL_clips','',s,'editor_clips',s,'editor_index',rows=5)
        row=self.layout.row(align=True)
        for op,icon in [('ADD','ADD'),('REMOVE','REMOVE'),('DUPLICATE','DUPLICATE'),('UP','TRIA_UP'),('DOWN','TRIA_DOWN')]:
            row.operator('figden.clip_edit',text='',icon=icon).operation=op
        self.layout.operator('figden.clip_edit',text='Append Compatible Actions').operation='DISCOVER'
        if 0<=s.editor_index<len(s.editor_clips):
            c=s.editor_clips[s.editor_index]
            for p in ('action','seconds','speed','source_start','source_end','blend'): self.layout.prop(c,p)
        self.layout.operator('figden.clip_jump')
        self.layout.prop(s,'editor_repeat')
        self.layout.prop(s,'dance_music')
        if s.dance_music:
            self.layout.prop(s,'audio_path')
            self.layout.prop(s,'dance_volume')
        self.layout.operator('figden.editor_generate')
        row=self.layout.row(align=True)
        row.operator('figden.clip_file',text='Save JSON').save=True
        row.operator('figden.clip_file',text='Load JSON').save=False

class FIGDEN_OT_editor_generate(bpy.types.Operator):
    bl_idname='figden.editor_generate'
    bl_label='Generate Edited Choreography'
    bl_options={'REGISTER','UNDO'}
    def execute(self,context):
        try:
            schedule(context)
            return bpy.ops.figden.mocap_sequence(use_editor=True)
        except Exception as exc:
            self.report({'ERROR'},str(exc))
            return {'CANCELLED'}

CLASSES=(FIGDEN_UL_clips,FIGDEN_OT_clip_edit,FIGDEN_OT_clip_file,FIGDEN_OT_clip_jump,FIGDEN_OT_editor_generate,FIGDEN_PT_editor)
