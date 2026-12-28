"""Scene-local music video stage, cameras and lighting."""
import bpy
import math
from mathutils import Vector
from .stage import rig_for
from .audio import envelope
from .universal_rig import travel_bone
from .director_core import sections as music_sections, camera_schedule

TAG='figden_studio_owned'
STYLES={'STUDIO':((1,.92,.82),(.82,.9,1),(1,.95,.85)),
        'CONCERT':((.3,.5,1),(1,.15,.35),(.3,1,.65)),
        'CINEMATIC':((1,.65,.35),(.25,.45,1),(1,.8,.5))}
def cleanup(scene,col):
    for marker in list(scene.timeline_markers):
        if marker.name.startswith('FIGDEN Studio / ') and marker.camera and col.objects.get(marker.camera.name)==marker.camera:
            scene.timeline_markers.remove(marker)
    for obj in list(col.objects):
        if not obj.get(TAG): continue
        data=obj.data
        action=obj.animation_data.action if obj.animation_data else None
        da=data.animation_data.action if data and hasattr(data,'animation_data') and data.animation_data else None
        bpy.data.objects.remove(obj,do_unlink=True)
        if data and data.users==0:
            for group in (bpy.data.meshes,bpy.data.cameras,bpy.data.lights):
                if group.get(data.name)==data:
                    group.remove(data); break
        for a in (action,da):
            if a and a.users==0: bpy.data.actions.remove(a)
    bpy.data.collections.remove(col)
    for mat in list(bpy.data.materials):
        if mat.get(TAG) and mat.users==0: bpy.data.materials.remove(mat)

def owned(scene):
    return [c for c in scene.collection.children if c.get(TAG)]

def build(context):
    scene=context.scene
    s=scene.figden_settings
    rig=rig_for(context)
    if context.mode!='OBJECT': raise ValueError('Switch to Object Mode')
    if scene.frame_end<=scene.frame_start: raise ValueError('Invalid timeline')
    if any(c.users>1 or any(not o.get(TAG) or len(o.users_collection)>1 for o in c.objects) or len(c.children) for c in owned(scene)):
        raise ValueError('Generated collection contains shared or user objects; move them first')
    pts=[rig.matrix_world @ point for b in rig.data.bones for point in (b.head_local,b.tail_local)]
    if not pts: raise ValueError('Rig has no bones')
    ground=min(p.z for p in pts)
    h=max(p.z for p in pts)-ground
    if h<.05: raise ValueError('Invalid character height')
    center=Vector((rig.matrix_world.translation.x,rig.matrix_world.translation.y,ground))
    first,last=scene.frame_start,scene.frame_end
    fps=scene.render.fps/scene.render.fps_base
    audio=None
    if s.studio_reactive=='AUDIO' or (s.studio_switch and s.director_music_cuts):
        audio=envelope(bpy.path.abspath(s.audio_path))
    regions=music_sections(*audio) if audio and s.studio_switch and s.director_music_cuts else None
    old=owned(scene)
    oldcam=scene.camera
    col=bpy.data.collections.new('FIGDEN Music Video Studio')
    col[TAG]=True
    scene.collection.children.link(col)
    def obj(name,data=None):
        o=bpy.data.objects.new('FIGDEN Studio '+name,data)
        col.objects.link(o); o[TAG]=True
        return o
    def material(name,color):
        m=bpy.data.materials.new('FIGDEN Studio '+name)
        m[TAG]=True; m.diffuse_color=(*color,1); m.use_nodes=True
        m.node_tree.nodes.get('Principled BSDF').inputs['Base Color'].default_value=(*color,1)
        return m
    def box(name,location,size,mat):
        x,y,z=[v/2 for v in size]
        mesh=bpy.data.meshes.new(name)
        mesh.from_pydata([(-x,-y,-z),(x,-y,-z),(x,y,-z),(-x,y,-z),(-x,-y,z),(x,-y,z),(x,y,z),(-x,y,z)],[],[(3,2,1,0),(4,5,6,7),(0,1,5,4),(1,2,6,5),(2,3,7,6),(3,0,4,7)])
        mesh.update()
        o=obj(name,mesh); o.location=location; mesh.materials.append(mat)
        return o
    try:
        floor=material('Floor',tuple(s.studio_floor))
        back=material('Background',tuple(s.studio_background))
        box('Floor',center+Vector((0,0,-.12*h)),(14*h,14*h,.1*h),floor)
        box('Platform',center+Vector((0,0,-.035*h)),(s.studio_width*h,s.studio_width*h,.07*h),floor)
        box('Backdrop',center+Vector((0,3*h,2*h)),(14*h,.1*h,5*h),back)
        target=obj('Tracking Target')
        target.empty_display_size=.15*h
        target.location=(0,0,.55*h)
        con=target.constraints.new('COPY_LOCATION')
        con.target=rig
        root=travel_bone(rig)
        con.subtarget=root.name if root else ''
        con.use_offset=True
        # Root rest height varies by rig; offset relative to its rest head.
        if con.subtarget:
            target.location=center+Vector((0,0,.55*h))-(rig.matrix_world @ rig.data.bones[con.subtarget].head_local)
        else:
            target.location=center+Vector((0,0,.55*h))-rig.matrix_world.translation
        cameras=[]
        for name,offset,lens in [('Wide',(0,-4,.5),35),('Medium',(1,-2.7,.25),45),('Close',(.65,-1.6,.48),55)]:
            data=bpy.data.cameras.new(name); data.lens=lens; data.clip_end=1000
            cam=obj(name,data); cameras.append(cam)
            cam.location=center+Vector((0,0,.55*h))+Vector(offset)*h
            track=cam.constraints.new('TRACK_TO'); track.target=target; track.track_axis='TRACK_NEGATIVE_Z'; track.up_axis='UP_Y'
            if s.studio_follow:
                follow=cam.constraints.new('COPY_LOCATION'); follow.target=target; follow.use_offset=True
                cam.location=Vector(offset)*h
                # Location constraint precedes aim.
                cam.constraints.move(1,0)
            base=cam.location.copy()
            if s.studio_motion!='STATIC':
                for i in range(9):
                    t=i/8; frame=first+(last-first)*t
                    cam.location=base
                    if s.studio_motion=='ORBIT':
                        a=(t-.5)*1.2; cam.location.x=base.x*math.cos(a)-base.y*math.sin(a); cam.location.y=base.x*math.sin(a)+base.y*math.cos(a)
                        if not s.studio_follow:
                            pivot=center+Vector((0,0,.55*h)); v=base-pivot
                            cam.location=pivot+Vector((v.x*math.cos(a)-v.y*math.sin(a),v.x*math.sin(a)+v.y*math.cos(a),v.z))
                    elif s.studio_motion=='DOLLY': cam.location.y+=h*.5*t
                    elif s.studio_motion=='PAN': cam.location.x+=h*(t-.5)
                    elif s.studio_motion=='ZOOM':
                        data.lens=lens*(1+.3*t); data.keyframe_insert(data_path='lens',frame=frame)
                    cam.keyframe_insert(data_path='location',frame=frame)
        colors=STYLES[s.studio_style]
        for i,(name,offset,power) in enumerate([('Key',(2,-3,3),900),('Fill',(-2,-2,2),450),('Rim',(0,2,3),750)]):
            data=bpy.data.lights.new(name,'AREA'); data.color=colors[i]; data.energy=power*h*h/3*s.studio_power; data.shape='DISK'; data.size=2*h
            light=obj(name,data); light.location=center+Vector(offset)*h
            light.rotation_euler=(center+Vector((0,0,.6*h))-light.location).to_track_quat('-Z','Y').to_euler()
            if s.studio_reactive!='OFF':
                base=data.energy
                step=max(1,round(fps*60/s.bpm/2)) if s.studio_reactive=='BEAT' else max(1,round(fps/10))
                if (last-first)/step>20000: raise ValueError('Reactive lighting sample limit exceeded')
                peak=max(audio[0]) if audio else 1
                for frame in range(first,last+1,step):
                    if audio and s.studio_reactive=='AUDIO':
                        values,dt=audio; k=int((frame-first)/fps/dt); v=values[k]/max(peak,1e-9) if k<len(values) else 0
                    else:
                        beat=(frame-first)/fps*s.bpm/60; v=(1+math.cos(2*math.pi*beat))/2
                    data.energy=base*(.55+.45*v); data.keyframe_insert(data_path='energy',frame=frame)
        if s.studio_fog:
            m=material('Atmosphere',(0,0,0))
            nodes=m.node_tree.nodes; nodes.clear()
            out=nodes.new('ShaderNodeOutputMaterial'); vol=nodes.new('ShaderNodeVolumePrincipled')
            vol.inputs['Density'].default_value=.025/h
            m.node_tree.links.new(vol.outputs['Volume'],out.inputs['Volume'])
            box('Atmosphere',center+Vector((0,0,2*h)),(12*h,12*h,4*h),m)
        scene.camera=cameras[0]
        if s.studio_switch:
            if regions:
                plan=camera_schedule(regions,(last-first+1)/fps,s.studio_shot_seconds,s.director_camera_bias)
                cuts={min(last,first+round(t*fps)):camera for t,camera in plan}
            else:
                step=max(1,round(s.studio_shot_seconds*fps))
                if (last-first)/step>1000: raise ValueError('Camera cut limit exceeded')
                cuts={frame:i%3 for i,frame in enumerate(range(first,last+1,step))}
            for i,(frame,index) in enumerate(sorted(cuts.items())):
                marker=scene.timeline_markers.new('FIGDEN Studio / '+str(i+1),frame=frame); marker.camera=cameras[index]
        for c in old: cleanup(scene,c)
        scene.frame_set(scene.frame_current)
        return col
    except Exception:
        cleanup(scene,col); scene.camera=oldcam
        raise

def quality(context):
    scene=context.scene; s=scene.figden_settings
    scene.render.engine='BLENDER_EEVEE_NEXT'
    scene.render.resolution_x,scene.render.resolution_y=(1920,1080) if s.video_layout=='LANDSCAPE' else (1080,1920)
    scene.render.resolution_percentage={'DRAFT':50,'STANDARD':75,'CINEMATIC':100}[s.studio_quality]
    if hasattr(scene,'eevee') and hasattr(scene.eevee,'taa_render_samples'):
        scene.eevee.taa_render_samples={'DRAFT':16,'STANDARD':32,'CINEMATIC':64}[s.studio_quality]
    if s.studio_intel:
        for screen in bpy.data.screens:
            for area in screen.areas:
                if area.type=='VIEW_3D':
                    area.spaces.active.shading.type='SOLID'
        scene.sync_mode='AUDIO_SYNC' if scene.sequence_editor and any(x.type=='SOUND' and not x.mute for x in scene.sequence_editor.strips) else 'FRAME_DROP'

class FIGDEN_OT_studio_build(bpy.types.Operator):
    bl_idname='figden.studio_build'
    bl_label='Build Music Video Studio'
    bl_options={'REGISTER','UNDO'}
    def execute(self,context):
        try:
            col=build(context); quality(context)
            self.report({'INFO'},f'Created studio with {len(col.objects)} objects')
            return {'FINISHED'}
        except Exception as exc:
            self.report({'ERROR'},str(exc)); return {'CANCELLED'}

class FIGDEN_OT_studio_quality(bpy.types.Operator):
    bl_idname='figden.studio_quality'
    bl_label='Apply Render and Preview Quality'
    bl_options={'REGISTER','UNDO'}
    def execute(self,context):
        try: quality(context); return {'FINISHED'}
        except Exception as exc:
            self.report({'ERROR'},str(exc)); return {'CANCELLED'}

class FIGDEN_OT_studio_clear(bpy.types.Operator):
    bl_idname='figden.studio_clear'
    bl_label='Remove Generated Studio'
    bl_options={'REGISTER','UNDO'}
    def execute(self,context):
        scene=context.scene
        for col in owned(scene):
            if col.users>1 or len(col.children) or any(not o.get(TAG) or len(o.users_collection)>1 for o in col.objects):
                self.report({'ERROR'},'Move shared or user objects out of studio first'); return {'CANCELLED'}
        for col in owned(scene): cleanup(scene,col)
        return {'FINISHED'}

class FIGDEN_PT_studio(bpy.types.Panel):
    bl_label='Integrated Stage and Lighting Studio'
    bl_idname='FIGDEN_PT_studio'
    bl_space_type='VIEW_3D'
    bl_region_type='UI'
    bl_category='FIGDEN'
    def draw(self,context):
        s=context.scene.figden_settings
        for p in ('studio_style','studio_width','studio_floor','studio_background','studio_power','studio_follow','studio_motion','studio_switch','studio_shot_seconds','studio_reactive','studio_fog','studio_quality','studio_intel'):
            self.layout.prop(s,p)
        if s.studio_reactive=='AUDIO': self.layout.prop(s,'audio_path')
        if s.studio_reactive=='BEAT': self.layout.prop(s,'bpm')
        self.layout.operator('figden.studio_build')
        self.layout.operator('figden.studio_quality')
        self.layout.operator('figden.render_setup')
        self.layout.operator('figden.studio_clear')

CLASSES=(FIGDEN_OT_studio_build,FIGDEN_OT_studio_quality,FIGDEN_OT_studio_clear,FIGDEN_PT_studio)

