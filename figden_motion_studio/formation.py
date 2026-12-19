"""Static group formations and approximate body-center proximity review."""
import math
import bpy
from mathutils import Vector
from .universal_rig import resolve,require
from .mocap import clips_for

def selected_rigs(context):
    rigs=sorted((o for o in context.selected_objects if o.type=='ARMATURE'),key=lambda o:o.name)
    if not 2<=len(rigs)<=12: raise ValueError('Select 2–12 armatures in Object Mode')
    if any(r.mode!='OBJECT' for r in rigs): raise ValueError('Use Object Mode')
    return rigs

def rest_extent(rig):
    pts=[rig.matrix_world@p for b in rig.data.bones if b.use_deform for p in (b.head_local,b.tail_local)]
    if not pts: raise ValueError('Missing deform bones on '+rig.name)
    height=max(p.z for p in pts)-min(p.z for p in pts)
    if height<.01: raise ValueError('Invalid character height')
    return height,max(max(p[i] for p in pts)-min(p[i] for p in pts) for i in (0,1))

def layout_offsets(count,style,spacing):
    if style=='LINE': points=[(i,0) for i in range(count)]
    elif style=='V': points=[(0,0)]+[((-1 if i%2 else 1)*((i+1)//2),((i+1)//2)) for i in range(1,count)]
    elif style=='GRID':
        cols=math.ceil(math.sqrt(count))
        points=[(i%cols,i//cols) for i in range(count)]
    elif style=='CIRCLE':
        radius=1/(2*math.sin(math.pi/count))
        points=[(radius*math.cos(2*math.pi*i/count),radius*math.sin(2*math.pi*i/count)) for i in range(count)]
    else: raise ValueError('Invalid formation')
    cx=sum(x for x,y in points)/count; cy=sum(y for x,y in points)/count
    return [Vector(((x-cx)*spacing,(y-cy)*spacing,0)) for x,y in points]

def arrange(context,rigs,style,gap):
    # Move only independent rigs and descendants; don't silently separate bound geometry.
    for rig in rigs:
        ad=rig.animation_data
        if rig.parent or rig.constraints or any(rig.lock_location[:2]) or (ad and (ad.drivers or ad.use_tweak_mode or any(not t.mute for t in ad.nla_tracks))):
            raise ValueError('Use independent unlocked rigs without object constraints, drivers or active NLA: '+rig.name)
        if ad and ad.action: clips_for(rig,[ad.action.name])
        for obj in context.scene.objects:
            if obj.type!='MESH' or not any(m.type=='ARMATURE' and m.object==rig for m in obj.modifiers): continue
            ancestor=obj.parent
            while ancestor and ancestor!=rig: ancestor=ancestor.parent
            if ancestor!=rig: raise ValueError('Parent bound mesh to its rig before arranging: '+obj.name)
    extents=[rest_extent(r) for r in rigs]
    spacing=max(max(w,h*gap) for h,w in extents)
    # Use mapped pelvis center rather than object origin; preserves original Z and orientation.
    centers=[]
    for rig in rigs:
        m=resolve(rig); require(m,('root',))
        centers.append(rig.matrix_world@rig.data.bones[m['root']].head_local)
    center=sum(centers,Vector((0,0,0)))/len(rigs)
    old=[r.location.copy() for r in rigs]
    try:
        for r,p,offset in zip(rigs,centers,layout_offsets(len(rigs),style,spacing)):
            delta=center+offset-p; delta.z=0
            r.location+=delta
        context.view_layer.update()
    except Exception:
        for r,loc in zip(rigs,old): r.location=loc
        context.view_layer.update(); raise
    return spacing

def proximity(context,rigs,ratio):
    scene=context.scene
    start,end=scene.frame_start,scene.frame_end
    if end<start: raise ValueError('Invalid timeline')
    step=max(1,math.ceil((end-start)/299))
    frames=sorted({start,end,*range(start,end+1,step)})
    roles=[]
    for r in rigs:
        m=resolve(r); require(m,('root',)); roles.append(m['root'])
    sizes=[rest_extent(r)[0] for r in rigs]
    old=scene.frame_current,scene.frame_subframe
    minimum=math.inf; flagged=set(); flagged_samples=0
    try:
        for f in frames:
            scene.frame_set(f)
            graph=context.evaluated_depsgraph_get()
            positions=[]
            for rig,bone in zip(rigs,roles):
                e=rig.evaluated_get(graph); positions.append(e.matrix_world@e.pose.bones[bone].head)
            near=False
            for i,a in enumerate(positions):
                for j in range(i+1,len(rigs)):
                    d=math.hypot(a.x-positions[j].x,a.y-positions[j].y)
                    minimum=min(minimum,d)
                    if d<ratio*(sizes[i]+sizes[j])/2:
                        flagged.add((rigs[i].name,rigs[j].name)); near=True
            flagged_samples+=int(near)
    finally:
        scene.frame_set(old[0],subframe=old[1])
    return minimum,flagged,flagged_samples,len(frames)

class FIGDEN_OT_group_formation(bpy.types.Operator):
    bl_idname='figden.group_formation'
    bl_label='Arrange Group Formation'
    bl_options={'REGISTER','UNDO'}
    def execute(self,context):
        from . import _legacy_anatomical_guard
        if _legacy_anatomical_guard(context,self):
            return {'CANCELLED'}
        try:
            s=context.scene.figden_settings
            spacing=arrange(context,selected_rigs(context),s.formation_style,s.formation_gap)
            self.report({'INFO'},f'Formation arranged; nominal spacing {spacing:.2f} scene units')
            return {'FINISHED'}
        except Exception as exc:
            self.report({'ERROR'},str(exc)); return {'CANCELLED'}

class FIGDEN_OT_group_proximity(bpy.types.Operator):
    bl_idname='figden.group_proximity'
    bl_label='Review Group Spacing'
    def execute(self,context):
        try:
            s=context.scene.figden_settings
            d,pairs,flagged,total=proximity(context,selected_rigs(context),s.formation_proximity)
            s.formation_report=f'Min hip spacing: {d:.2f}; {len(pairs)} close pair(s), {flagged}/{total} sampled frames'
            self.report({'WARNING'} if pairs else {'INFO'},s.formation_report)
            return {'FINISHED'}
        except Exception as exc:
            self.report({'ERROR'},str(exc)); return {'CANCELLED'}

class FIGDEN_PT_formation(bpy.types.Panel):
    bl_label='Group Formations & Spacing'
    bl_idname='FIGDEN_PT_formation'
    bl_space_type='VIEW_3D'
    bl_region_type='UI'
    bl_category='FIGDEN'
    bl_options={'DEFAULT_CLOSED'}
    def draw(self,context):
        s=context.scene.figden_settings; l=self.layout
        l.prop(s,'formation_style'); l.prop(s,'formation_gap')
        l.operator('figden.group_formation')
        l.prop(s,'formation_proximity'); l.operator('figden.group_proximity')
        if s.formation_report: l.label(text=s.formation_report)
        l.label(text='Hip proximity estimate, not mesh collision detection')

CLASSES=(FIGDEN_OT_group_formation,FIGDEN_OT_group_proximity,FIGDEN_PT_formation)
