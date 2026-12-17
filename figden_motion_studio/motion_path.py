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
        spline.use_cyclic_u = True
        obj = bpy.data.objects.new(data.name,data)
        context.collection.objects.link(obj)
        s.navigation_curve = obj
        return {'FINISHED'}

class FIGDEN_OT_bake_walk_path(bpy.types.Operator):
    bl_idname = 'figden.bake_walk_path'
    bl_label = 'Bake Path Travel'
    bl_options = {'REGISTER','UNDO'}
    def execute(self,context):
        scene = context.scene
        s = scene.figden_settings
        carrier = None
        rig = find_armature(s.character or context.active_object)
        old_world = None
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
            old_world = rig.matrix_world.copy()
            carrier = bpy.data.objects.new('FIGDEN Navigation Carrier',None)
            context.collection.objects.link(carrier)
            carrier['figden_navigation'] = True
            rig.parent = carrier
            rig.matrix_world = old_world
            origin = old_world.translation.copy()
            previous = None
            for i in range(count+1):
                pos,tan = path.sample(min(length,i*speed/fps))
                tangent = Vector(tan)
                yaw = math.atan2(-tangent.x,tangent.y)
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
            self.report({'INFO'},'Path travel baked; repeat the in-place walk separately')
            return {'FINISHED'}
        except Exception as exc:
            if carrier:
                rig.parent = None
                rig.matrix_world = old_world
                bpy.data.objects.remove(carrier,do_unlink=True)
            self.report({'ERROR'},str(exc))
            return {'CANCELLED'}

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
        col.operator('figden.create_walk_path')
        for prop in ('navigation_curve','navigation_speed','navigation_loops','navigation_turn'):
            col.prop(s,prop)
        col.label(text='Assign an in-place walk first')
        col.operator('figden.bake_walk_path')

CLASSES = (FIGDEN_OT_create_walk_path,FIGDEN_OT_bake_walk_path,FIGDEN_PT_navigation)
