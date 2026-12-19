"""Local, user-owned reusable retargeted motion assets."""
import bpy
import json
import os
import uuid
from pathlib import Path
from .advanced import rig_for
from .mocap import clips_for
from .portable_motion import profile, matches_profile, convert

def directory():
    root=Path.home()/'Documents'/'FIGDEN'/'MotionLibrary'/'assets'
    root.mkdir(parents=True,exist_ok=True)
    return root

class FIGDEN_OT_library_save(bpy.types.Operator):
    bl_idname='figden.library_save'
    bl_label='Learn / Save Selected Motion'
    def execute(self,context):
        target=None
        try:
            s=context.scene.figden_settings
            rig=rig_for(context)
            name=s.motion or (rig.animation_data.action.name if rig.animation_data and rig.animation_data.action else '')
            action,slot,lo,hi=clips_for(rig,[name])[0]
            root=directory()
            key=uuid.uuid4().hex
            target=root/(key+'.blend')
            fps=context.scene.render.fps/context.scene.render.fps_base
            bpy.data.libraries.write(str(target),{action},fake_user=True,compress=True)
            from bpy_extras.anim_utils import action_get_channelbag_for_slot
            import math
            bag=action_get_channelbag_for_slot(action,slot)
            rates=[]
            for curve in bag.fcurves:
                if 'rotation_' not in curve.data_path: continue
                keys=curve.keyframe_points
                for a,b in zip(keys,keys[1:]):
                    delta=b.co.x-a.co.x
                    if delta>0: rates.append(abs(b.co.y-a.co.y)*fps/delta)
            energy=min(1,sum(rates)/max(1,len(rates))/3)
            meta={'energy':energy,'schema':1,'name':action.name,'asset':target.name,'frames':hi-lo,'fps':fps,'seconds':(hi-lo)/fps,'category':s.library_category,'bpm':s.library_bpm}
            meta['rig_profile']=profile(rig,action,slot)
            temp=root/(key+'.tmp')
            temp.write_text(json.dumps(meta,indent=2),encoding='utf-8')
            os.replace(temp,root/(key+'.json'))
            self.report({'INFO'},'Permanently saved '+action.name)
            return {'FINISHED'}
        except Exception as exc:
            if target and target.exists(): target.unlink()
            self.report({'ERROR'},str(exc))
            return {'CANCELLED'}

def entries():
    result=[]
    for path in sorted(directory().glob('*.json')):
        if path.name.endswith('.model.json'): continue
        try:
            data=json.loads(path.read_text(encoding='utf-8'))
            if data['schema']==1 and data['asset']==path.stem+'.blend' and (path.parent/data['asset']).is_file():
                result.append(data)
        except (OSError,ValueError,KeyError,TypeError):
            continue
    return result

class FIGDEN_OT_library_load(bpy.types.Operator):
    bl_idname='figden.library_load'
    bl_label='Load Saved Motion'
    asset:bpy.props.StringProperty()
    def execute(self,context):
        from . import _legacy_anatomical_guard
        if _legacy_anatomical_guard(context,self):
            return {'CANCELLED'}
        loaded=[]
        try:
            rig=rig_for(context)
            meta=next((x for x in entries() if x['asset']==self.asset),None)
            if not meta: raise ValueError('Motion asset not found')
            with bpy.data.libraries.load(str(directory()/meta['asset']),link=False) as (src,dst):
                if meta['name'] not in src.actions: raise ValueError('Missing stored action')
                dst.actions=[meta['name']]
            loaded=[a for a in dst.actions if a]
            if len(loaded)!=1: raise ValueError('Could not load action')
            action=loaded[0]
            descriptor=meta.get('rig_profile')
            if descriptor and not matches_profile(rig,descriptor):
                converted=convert(rig,action,descriptor)
                loaded.append(converted)
                clips_for(rig,[converted.name])
                loaded.remove(action)
                bpy.data.actions.remove(action)
                action=converted
            clips_for(rig,[action.name])
            action.use_fake_user=True
            context.scene.figden_settings.motion=action.name
            self.report({'INFO'},'Loaded '+action.name+'; use Apply Action or Clip Editor')
            return {'FINISHED'}
        except Exception as exc:
            for a in loaded: bpy.data.actions.remove(a)
            self.report({'ERROR'},str(exc))
            return {'CANCELLED'}

class FIGDEN_OT_rate_motion(bpy.types.Operator):
    bl_idname='figden.rate_motion'
    bl_label='Rate Learned Motion'
    asset:bpy.props.StringProperty()
    rating:bpy.props.IntProperty(min=-1,max=1)
    def execute(self,context):
        try:
            meta=next(m for m in entries() if m['asset']==self.asset)
            meta['preference']=max(-10,min(10,int(meta.get('preference',0))+self.rating))
            path=directory()/(Path(self.asset).stem+'.json')
            temp=path.with_suffix('.tmp')
            temp.write_text(json.dumps(meta,indent=2),encoding='utf-8')
            os.replace(temp,path)
            return {'FINISHED'}
        except Exception as exc:
            self.report({'ERROR'},str(exc))
            return {'CANCELLED'}

class FIGDEN_PT_library(bpy.types.Panel):
    bl_label='Persistent Motion Library'
    bl_idname='FIGDEN_PT_library'
    bl_space_type='VIEW_3D'
    bl_region_type='UI'
    bl_category='FIGDEN'
    def draw(self,context):
        s=context.scene.figden_settings
        layout=self.layout
        layout.prop(s,'motion')
        layout.prop(s,'library_category')
        layout.prop(s,'library_bpm')
        layout.operator('figden.classify_motion')
        layout.operator('figden.library_save',icon='FILE_TICK')
        layout.operator('figden.batch_fbx')
        layout.prop(s,'video_python')
        layout.operator('figden.video_direct',icon='FILE_MOVIE')
        layout.operator('figden.video_batch',icon='FILE_FOLDER')
        layout.operator('figden.video_learn',icon='IMPORT')
        layout.prop(s,'audio_path')
        layout.operator('figden.library_choreography',icon='ACTION')
        layout.operator('figden.correct_learned_feet')
        layout.prop(s,'neural_blend')
        layout.prop(s,'neural_seed')
        layout.operator('figden.neural_synthesis')
        row=layout.row(align=True)
        row.operator('figden.library_archive',text='Backup').save=True
        row.operator('figden.library_archive',text='Restore').save=False
        layout.prop(s,'library_search')
        try:
            assets=entries()
            layout.label(text=f'{len(assets)} saved motions')
            for item in assets:
                if s.library_search.lower() not in (item['name']+' '+item['category']).lower(): continue
                box=layout.box()
                box.label(text=item['name'])
                box.label(text=f"{item['category']} | {item['seconds']:.1f}s | {item['bpm']:.0f} BPM")
                box.operator('figden.library_load',icon='IMPORT').asset=item['asset']
                row=box.row(align=True)
                for rating,label in [(1,'Prefer'),(-1,'Less often')]:
                    op=row.operator('figden.rate_motion',text=label)
                    op.asset=item['asset']; op.rating=rating
                box.label(text=f"Preference: {item.get('preference',0)}")
        except Exception as exc:
            layout.label(text=str(exc),icon='ERROR')

CLASSES=(FIGDEN_OT_library_save,FIGDEN_OT_library_load,FIGDEN_OT_rate_motion,FIGDEN_PT_library)


