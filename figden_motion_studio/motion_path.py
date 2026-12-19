"""Experimental path travel for an existing in-place walking action."""
import math
import bpy
from mathutils import Vector
from mathutils.geometry import interpolate_bezier
from .path_navigation import NavigationPath
from .rigging import find_armature

def sample_curve(obj):
    if obj.type != 'CURVE' or len(obj.data.splines) != 1:
        raise ValueError('Select a curve with exactly one spline')
    s = obj.data.splines[0]
    if s.type != 'BEZIER':
        raise ValueError('Use a Bezier spline')
    points = list(s.bezier_points)
    pairs = list(zip(points, points[1:]))
    if s.use_cyclic_u:
        pairs.append((points[-1], points[0]))
    coords = []
    for a,b in pairs:
        coords.extend(obj.matrix_world @ p for p in interpolate_bezier(a.co,a.handle_right,b.handle_left,b.co,65))
    return NavigationPath(coords, s.use_cyclic_u)

class FIGDEN_OT_create_walk_path(bpy.types.Operator):
    bl_idname = 'figden.create_walk_path'
    bl_label = 'Create Walking Path'
    bl_options = {'REGISTER','UNDO'}
    open_path: bpy.props.BoolProperty(default=False)
    def execute(self, context):
        s = context.scene.figden_settings
        data = bpy.data.curves.new('FIGDEN Walking Path','CURVE')
        data.dimensions = '3D'
        spline = data.splines.new('BEZIER')
        spline.bezier_points.add(3)
        radius = 10 / (2*math.pi*context.scene.unit_settings.scale_length)
        for i,p in enumerate(spline.bezier_points):
            a = i*math.pi/2
            p.co = (radius*math.cos(a),radius*math.sin(a),0)
            p.handle_left_type = p.handle_right_type = 'AUTO'
        spline.use_cyclic_u = not self.open_path
        obj = bpy.data.objects.new(data.name,data)
        context.collection.objects.link(obj)
        s.navigation_curve = obj
        if self.open_path:
            rig = find_armature(s.character or context.active_object)
            if rig:
                obj.location = rig.matrix_world.translation - spline.bezier_points[0].co
        return {'FINISHED'}

class FIGDEN_OT_bake_walk_path(bpy.types.Operator):
    bl_idname = 'figden.bake_walk_path'
    bl_label = 'Bake Path Travel'
    bl_options = {'REGISTER','UNDO'}
    facing: bpy.props.EnumProperty(items=[('AUTO','Automatic','Estimate from foot bones'),('PY','+Y',''),('NY','-Y',''),('PX','+X',''),('NX','-X','')],default='PY')
    stride_m: bpy.props.FloatProperty(name='Distance per walk cycle (m)',default=1.4,min=.1,max=5)
    repeat_walk: bpy.props.BoolProperty(name='Synchronize walk cycle',default=True)
    terrain: bpy.props.BoolProperty(name='Follow terrain',default=True)
    obstacle: bpy.props.BoolProperty(name='Stop before obstacle',default=True)
    auto_stride: bpy.props.BoolProperty(name='Estimate stride from leg length',default=True)
    avoid_characters: bpy.props.BoolProperty(name='Avoid other characters at bake pose',default=True)
    detour: bpy.props.BoolProperty(name='Try local obstacle detour',default=True)
    auto_lock: bpy.props.BoolProperty(name='Apply calibrated foot locks after bake',default=False)
    clearance: bpy.props.FloatProperty(name='Obstacle clearance (m)',default=.35,min=.05,max=2)
    def invoke(self,context,event):
        return context.window_manager.invoke_props_dialog(self)
    def execute(self,context):
        from . import _legacy_anatomical_guard
        if _legacy_anatomical_guard(context,self):
            return {'CANCELLED'}
        scene = context.scene
        s = scene.figden_settings
        carrier = None
        rig = find_armature(s.character or context.active_object)
        old_world = None
        track = None
        source = None
        slot = None
        try:
            if not rig or rig.parent or rig.constraints:
                raise ValueError('Select an unparented armature without object constraints')
            if not s.navigation_curve:
                raise ValueError('Create or select a path first')
            ad = rig.animation_data
            if not ad or not ad.action:
                raise ValueError('Assign an in-place walking Action first')
            if ad.drivers or any(not t.mute for t in ad.nla_tracks):
                raise ValueError('Use a single Action without drivers or active NLA tracks')
            from bpy_extras.anim_utils import action_get_channelbag_for_slot
            bag = action_get_channelbag_for_slot(ad.action,ad.action_slot)
            if not bag or any(f.data_path in {'location','rotation_euler','rotation_quaternion','rotation_axis_angle','scale'} for f in bag.fcurves):
                raise ValueError('Object transform animation is unsupported; use in-place walking')
            path = sample_curve(s.navigation_curve)
            fps = scene.render.fps / scene.render.fps_base
            speed = s.navigation_speed / scene.unit_settings.scale_length
            length = path.length * (s.navigation_loops if path.closed else 1)
            count = math.ceil(length / speed * fps)
            if not 1 <= count <= 10000:
                raise ValueError('Path must span 1–10000 frame intervals')
            start = scene.frame_start
            unit = scene.unit_settings.scale_length
            deps = context.evaluated_depsgraph_get()
            # Only explicitly tagged scene meshes participate in navigation queries.
            grounds = [o for o in scene.objects if o.type=='MESH' and o.get('figden_nav_ground')]
            obstacles = [o for o in scene.objects if o.type=='MESH' and o.get('figden_nav_obstacle')]
            def hit(obj, origin, direction, distance):
                e = obj.evaluated_get(deps)
                inv = e.matrix_world.inverted()
                local_dir = inv.to_3x3() @ direction
                scale = local_dir.length
                if scale < 1e-9:
                    return None
                ok,loc,normal,index = e.ray_cast(inv @ origin,local_dir.normalized(),distance=distance*scale)
                return e.matrix_world @ loc if ok else None
            def clear_segment(a,b):
                delta = b-a
                if delta.length < 1e-8:
                    return True
                direction = delta.normalized()
                side = Vector((-direction.y,direction.x,0))
                if side.length > 1e-8:
                    side.normalize()
                return not any(hit(o,a+Vector((0,0,h/unit))+side*w/unit,direction,delta.length+self.clearance/unit) is not None
                    for o in obstacles for h in (.25,.8,1.4) for w in (-self.clearance,0,self.clearance))
            if self.avoid_characters:
                other_rigs = [o for o in scene.objects if o.type=='ARMATURE' and o!=rig]
                for obj in scene.objects:
                    if obj.type=='MESH' and any(m.type=='ARMATURE' and m.object in other_rigs for m in obj.modifiers):
                        if obj not in obstacles:
                            obstacles.append(obj)
            samples = []
            i = -1
            while i < count:
                i += 1
                pos,tan = path.sample(min(length,i*speed/fps))
                pos,tan = Vector(pos),Vector(tan)
                if self.terrain:
                    hits = [hit(o,pos+Vector((0,0,5/unit)),Vector((0,0,-1)),10/unit) for o in grounds]
                    heights = [h.z for h in hits if h is not None]
                    if heights:
                        pos.z = max(heights)
                if self.obstacle:
                    forward = Vector((tan.x,tan.y,0))
                    if forward.length > 1e-8:
                        forward.normalize()
                        side = Vector((-forward.y,forward.x,0))
                        blocked = any(hit(o,pos+Vector((0,0,h/unit))+side*w/unit,forward,self.clearance/unit+speed/fps) is not None
                            for o in obstacles for h in (.25,.8,1.4) for w in (-self.clearance,0,self.clearance))
                        if blocked:
                            if not self.detour or not samples:
                                break
                            # Try bounded lateral waypoints, then reconnect ahead.
                            anchor = samples[-1][0]
                            route = None
                            for width in (2,4,8):
                                for sign in (-1,1):
                                    offset = side*sign*width*self.clearance/unit
                                    resume = min(count,i+math.ceil(width*self.clearance/unit*2/speed*fps))
                                    ahead,_ = path.sample(min(length,resume*speed/fps))
                                    target = Vector(ahead)
                                    candidate = [anchor,anchor+offset,target+offset,target]
                                    if all(clear_segment(a,b) for a,b in zip(candidate,candidate[1:])):
                                        route = NavigationPath(candidate)
                                        break
                                if route:
                                    break
                            if route:
                                # Resume original path at the checked reconnect sample.
                                steps = math.ceil(route.length/speed*fps)
                                if len(samples)+steps <= 10001:
                                    for j in range(1,steps+1):
                                        p,t = route.sample(min(route.length,j*speed/fps))
                                        samples.append((Vector(p),Vector(t)))
                                    i = resume
                                    continue
                            break
                samples.append((pos,tan))
                if len(samples) >= 10001:
                    break
            if len(samples)<2:
                raise ValueError('Path blocked at start')
            count = len(samples)-1
            if self.repeat_walk:
                source,slot = ad.action,ad.action_slot
                lo,hi = source.frame_range
                if hi-lo < 1:
                    raise ValueError('Walking Action needs a complete cycle')
                stride = self.stride_m
                if self.auto_stride:
                    from .universal_rig import resolve
                    mapping = resolve(rig)
                    lengths = []
                    for side in ('L','R'):
                        bones = [rig.data.bones.get(mapping.get(role+'.'+side,'')) for role in ('upperleg01','lowerleg01')]
                        if all(bones):
                            lengths.append(sum((rig.matrix_world.to_3x3() @ (b.tail_local-b.head_local)).length for b in bones)*unit)
                    if lengths:
                        stride = max(.1,min(5,1.6*sum(lengths)/len(lengths)))
                cycle_frames = stride / s.navigation_speed * fps
                track = ad.nla_tracks.new()
                track.name = 'FIGDEN Path Walk'
                ad.action = None
                strip = track.strips.new('Synchronized Walk',start,source)
                strip.action_slot = slot
                strip.scale = cycle_frames/(hi-lo)
                strip.repeat = max(1.0,count/cycle_frames)
                strip.frame_end = start+count
                strip.extrapolation = 'NOTHING'
            old_world = rig.matrix_world.copy()
            carrier = bpy.data.objects.new('FIGDEN Navigation Carrier',None)
            context.collection.objects.link(carrier)
            carrier['figden_navigation'] = True
            rig.parent = carrier
            rig.matrix_world = old_world
            origin = old_world.translation.copy()
            carrier['figden_original_matrix'] = [v for row in old_world for v in row]
            facing = self.facing
            if facing == 'AUTO':
                from .universal_rig import resolve
                mapping = resolve(rig)
                directions = []
                for side in ('L','R'):
                    b = rig.data.bones.get(mapping.get('foot.'+side,''))
                    if b:
                        directions.append(old_world.to_3x3() @ (b.tail_local-b.head_local))
                d = sum(directions,Vector((0,0,0)))
                facing = ('PX' if d.x>0 else 'NX') if abs(d.x)>abs(d.y) else ('NY' if d.y<0 else 'PY')
            offset = {'PY':0,'NY':math.pi,'PX':math.pi/2,'NX':-math.pi/2}[facing]
            previous = None
            for i,(pos,tan) in enumerate(samples):
                tangent = Vector(tan)
                yaw = math.atan2(-tangent.x,tangent.y) + offset
                if previous is not None:
                    yaw = previous + (yaw-previous+math.pi)%(2*math.pi)-math.pi
                previous = yaw
                carrier.rotation_euler.z = yaw if s.navigation_turn else 0
                carrier.location = Vector(pos) - carrier.rotation_euler.to_matrix() @ origin
                carrier.keyframe_insert(data_path='location',frame=start+i)
                carrier.keyframe_insert(data_path='rotation_euler',frame=start+i)
            bag = action_get_channelbag_for_slot(carrier.animation_data.action,carrier.animation_data.action_slot)
            for f in bag.fcurves:
                for k in f.keyframe_points:
                    k.interpolation = 'LINEAR'
            scene.frame_end = max(scene.frame_end,start+count)
            scene.frame_set(scene.frame_current)
            if self.auto_lock:
                old_end = scene.frame_end
                try:
                    scene.frame_end = start+count
                    result = bpy.ops.figden.dynamic_foot_lock()
                    if 'FINISHED' not in result:
                        self.report({'WARNING'},'Travel baked but calibrated foot locking failed')
                except Exception as exc:
                    self.report({'WARNING'},'Travel baked; foot locking failed: '+str(exc))
                finally:
                    scene.frame_end = old_end
            self.report({'INFO'},'Path travel baked; inspect stride and obstacle clearance')
            return {'FINISHED'}
        except Exception as exc:
            if track is not None:
                ad.nla_tracks.remove(track)
                ad.action = source
                ad.action_slot = slot
            if carrier:
                rig.parent = None
                rig.matrix_world = old_world
                bpy.data.objects.remove(carrier,do_unlink=True)
            self.report({'ERROR'},str(exc))
            return {'CANCELLED'}

class FIGDEN_OT_tag_navigation_mesh(bpy.types.Operator):
    bl_idname = 'figden.tag_navigation_mesh'
    bl_label = 'Set Navigation Mesh Role'
    bl_options = {'REGISTER','UNDO'}
    role: bpy.props.EnumProperty(items=[('GROUND','Ground','Terrain surface'),('OBSTACLE','Obstacle','Blocking mesh'),('CLEAR','Clear','Remove navigation roles')])
    def execute(self,context):
        meshes = [o for o in context.selected_objects if o.type=='MESH']
        if not meshes:
            self.report({'ERROR'},'Select at least one mesh')
            return {'CANCELLED'}
        for obj in meshes:
            for key in ('figden_nav_ground','figden_nav_obstacle'):
                if key in obj:
                    del obj[key]
            if self.role != 'CLEAR':
                obj['figden_nav_'+self.role.lower()] = True
        return {'FINISHED'}


class FIGDEN_OT_follow_path_simple(bpy.types.Operator):
    bl_idname = 'figden.follow_path_simple'
    bl_label = 'Make Character Follow Path'
    bl_options = {'REGISTER','UNDO'}
    def execute(self,context):
        from . import _legacy_anatomical_guard
        if _legacy_anatomical_guard(context,self):
            return {'CANCELLED'}
        s=context.scene.figden_settings
        rig=find_armature(s.character or context.active_object)
        if not rig or rig.parent or not s.navigation_curve:
            self.report({'ERROR'},'Select an unparented character and create a path first')
            return {'CANCELLED'}
        ad=rig.animation_data_create()
        old,slot=ad.action,ad.action_slot
        timeline=(context.scene.frame_start,context.scene.frame_end,context.scene.frame_current)
        try:
            if not old:
                from .procedural import generate_motion
                generate_motion(context.scene,rig,'WALK',duration=1,intensity=.7,loop=False)
            result=bpy.ops.figden.bake_walk_path('EXEC_DEFAULT',facing='AUTO',obstacle=False,auto_stride=True,auto_lock=True)
            if 'FINISHED' not in result:
                raise ValueError('Path bake failed')
            context.scene.frame_set(context.scene.frame_start)
            return {'FINISHED'}
        except Exception as exc:
            ad.action=old
            if old and slot: ad.action_slot=slot
            context.scene.frame_start,context.scene.frame_end=timeline[:2]
            context.scene.frame_set(timeline[2])
            self.report({'ERROR'},str(exc))
            return {'CANCELLED'}

class FIGDEN_OT_edit_walk_path(bpy.types.Operator):
    bl_idname='figden.edit_walk_path'
    bl_label='Edit Path'
    def execute(self,context):
        s=context.scene.figden_settings
        obj=s.navigation_curve
        if not obj or context.mode!='OBJECT':
            return {'CANCELLED'}
        rig=find_armature(s.character or context.active_object)
        if rig: s.character=rig
        bpy.ops.object.select_all(action='DESELECT')
        obj.select_set(True)
        context.view_layer.objects.active=obj
        bpy.ops.object.mode_set(mode='EDIT')
        return {'FINISHED'}

class FIGDEN_OT_remove_walk_travel(bpy.types.Operator):
    bl_idname='figden.remove_walk_travel'
    bl_label='Remove Path Travel'
    bl_options={'REGISTER','UNDO'}
    def execute(self,context):
        from . import _legacy_anatomical_guard
        if _legacy_anatomical_guard(context,self):
            return {'CANCELLED'}
        from mathutils import Matrix
        rig=find_armature(context.scene.figden_settings.character or context.active_object)
        carrier=rig.parent if rig else None
        if not carrier or not carrier.get('figden_navigation') or len(carrier.children)!=1:
            self.report({'ERROR'},'Select a character with FIGDEN path travel')
            return {'CANCELLED'}
        if any(c.type=='IK' and 'FIGDEN' in c.name.upper() for b in rig.pose.bones for c in b.constraints):
            self.report({'ERROR'},'Remove FIGDEN foot locks or IK before removing travel')
            return {'CANCELLED'}
        ad=rig.animation_data
        tracks=[t for t in ad.nla_tracks if t.name=='FIGDEN Path Walk'] if ad else []
        for t in tracks:
            if len(t.strips)!=1 or ad.action:
                self.report({'ERROR'},'Unexpected NLA edits; remove travel manually')
                return {'CANCELLED'}
        for t in tracks:
            action,slot=t.strips[0].action,t.strips[0].action_slot
            ad.nla_tracks.remove(t)
            ad.action=action
            ad.action_slot=slot
        values=carrier.get('figden_original_matrix')
        world=Matrix([values[i:i+4] for i in range(0,16,4)]) if values else rig.matrix_world.copy()
        rig.parent=None
        rig.matrix_world=world
        bpy.data.objects.remove(carrier,do_unlink=True)
        return {'FINISHED'}

class FIGDEN_PT_navigation(bpy.types.Panel):
    bl_label = 'Motion Path & Navigation'
    bl_idname = 'FIGDEN_PT_navigation'
    bl_space_type = 'VIEW_3D'
    bl_region_type = 'UI'
    bl_category = 'FIGDEN'
    bl_options = {'DEFAULT_CLOSED'}
    def draw(self,context):
        s = context.scene.figden_settings
        col = self.layout.column(align=True)
        col.operator('figden.create_walk_path',text='Create Path').open_path=True
        col.operator('figden.edit_walk_path')
        for prop in ('navigation_curve','navigation_speed','navigation_loops','navigation_turn'):
            col.prop(s,prop)
        col.operator('figden.follow_path_simple')
        col.operator('screen.animation_play',text='Preview / Pause')
        col.operator('figden.remove_walk_travel')
        col.label(text='Advanced: existing Action')
        col.operator('figden.bake_walk_path')
        col.operator('figden.dynamic_foot_lock',text='Apply Calibrated Foot Locks')
        col.label(text='Selected mesh roles')
        col.operator('figden.tag_navigation_mesh',text='Mark Ground').role='GROUND'
        col.operator('figden.tag_navigation_mesh',text='Mark Obstacle').role='OBSTACLE'
        col.operator('figden.tag_navigation_mesh',text='Clear Navigation Role').role='CLEAR'

CLASSES = (FIGDEN_OT_create_walk_path,FIGDEN_OT_bake_walk_path,FIGDEN_OT_tag_navigation_mesh,FIGDEN_OT_follow_path_simple,FIGDEN_OT_edit_walk_path,FIGDEN_OT_remove_walk_travel,FIGDEN_PT_navigation)
