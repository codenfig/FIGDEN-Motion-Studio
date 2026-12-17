"""Sample evaluated deforming-mesh intersections between selected characters."""
import bpy
import math
from collections import Counter
from mathutils import Vector
from mathutils.bvhtree import BVHTree
from .formation import selected_rigs
from .director import report_text

MAX_MESHES=48
MAX_TRIANGLES=100000
MAX_SCENE_TRIANGLES=400000

def mesh_owners(context,rigs):
    buckets={r:[] for r in rigs}
    for obj in context.scene.objects:
        if obj.type!='MESH' or obj.name not in context.view_layer.objects or obj.hide_get() or obj.hide_viewport: continue
        targets={m.object for m in obj.modifiers if m.type=='ARMATURE' and m.show_viewport and m.object}
        ancestor=obj.parent
        while ancestor:
            if ancestor.type=='ARMATURE':
                targets.add(ancestor); break
            ancestor=ancestor.parent
        matches=targets.intersection(rigs)
        if len(matches)>1 or (matches and len(targets)>1): raise ValueError('Ambiguous character ownership: '+obj.name)
        if matches: buckets[next(iter(matches))].append(obj)
    missing=[r.name for r,objs in buckets.items() if not objs]
    if missing: raise ValueError('No visible parented or armature-bound meshes on '+', '.join(missing))
    if sum(len(x) for x in buckets.values())>MAX_MESHES: raise ValueError('Too many meshes; hide accessories or simplify review')
    return buckets

class MeshGeometry:
    def __init__(self,obj,graph):
        evaluated=obj.evaluated_get(graph)
        mesh=evaluated.to_mesh()
        try:
            if not mesh: raise ValueError('Cannot evaluate mesh '+obj.name)
            mesh.calc_loop_triangles()
            count=len(mesh.loop_triangles)
            if not 1<=count<=MAX_TRIANGLES: raise ValueError('Unsupported triangle count on '+obj.name)
            self.vertices=[evaluated.matrix_world@v.co for v in mesh.vertices]
            self.triangles=[tuple(t.vertices) for t in mesh.loop_triangles]
            if not self.vertices or not all(math.isfinite(v) for p in self.vertices for v in p): raise ValueError('Invalid world-space vertices on '+obj.name)
            self.minimum=tuple(min(v[i] for v in self.vertices) for i in range(3))
            self.maximum=tuple(max(v[i] for v in self.vertices) for i in range(3))
            self.bvh=None; self.closed=None
        finally:
            evaluated.to_mesh_clear()
    def tree(self):
        if self.bvh is None:
            self.bvh=BVHTree.FromPolygons(self.vertices,self.triangles,all_triangles=True)
        return self.bvh
    def watertight(self):
        if self.closed is None:
            edges=Counter(tuple(sorted((p[i],p[(i+1)%3]))) for p in self.triangles for i in range(3))
            self.closed=bool(edges) and all(v==2 for v in edges.values())
        return self.closed
    def bounds_contain(self,p):
        return all(self.minimum[i]<p[i]<self.maximum[i] for i in range(3))
    def inside(self,p):
        # Bounded odd/even ray test on closed triangulated shells. Multiple directions avoid most edge ties.
        if not self.bounds_contain(p) or not self.watertight(): return False
        tree=self.tree()
        extent=Vector(self.maximum)-Vector(self.minimum)
        length=max(extent.length,1e-6)
        eps=max(1e-7,length*1e-6)
        votes=0
        for raw in ((1.,.371,.137),(.173,1.,.413),(.293,.127,1.)):
            direction=Vector(raw).normalized()
            origin=p.copy(); hits=0
            for _ in range(128):
                hit,_,_,distance=tree.ray_cast(origin,direction,length*2)
                if hit is None: break
                hits+=1; origin=hit+eps*direction
            else: continue
            votes+=hits%2
        return votes>=2

def collision(a,b):
    if any(a.maximum[i]<b.minimum[i] or b.maximum[i]<a.minimum[i] for i in range(3)): return None
    # BVH overlapping triangles; report existence, not an arbitrary physical severity.
    if a.tree().overlap(b.tree()): return 'SURFACE'
    # Sample up to eight representative vertices in each direction for possible containment.
    for shell,other in ((a,b),(b,a)):
        if not shell.watertight(): continue
        n=len(other.vertices)
        for i in sorted({round((n-1)*j/7) for j in range(8)}):
            if shell.inside(other.vertices[i]): return 'CONTAINMENT'
    return None

def review_meshes(context,rigs):
    scene=context.scene; s=scene.figden_settings
    owners=mesh_owners(context,rigs)
    start,end=scene.frame_start,scene.frame_end
    if end<start: raise ValueError('Invalid review range')
    step=max(s.mesh_collision_step,math.ceil((end-start)/119))
    frames=sorted({start,end,*range(start,end+1,step)})
    old=(scene.frame_current,scene.frame_subframe)
    frames_flagged=set(); rig_pairs={}; mesh_pairs={}; type_counts=Counter()
    total_triangles=0
    try:
        for frame in frames:
            scene.frame_set(frame); graph=context.evaluated_depsgraph_get()
            geometry={}; total=0
            for rig,objs in owners.items():
                for obj in objs:
                    g=MeshGeometry(obj,graph); total+=len(g.triangles)
                    if total>MAX_SCENE_TRIANGLES: raise ValueError('Evaluated triangle review budget exceeded; hide meshes or simplify')
                    geometry[obj]=g
            total_triangles=max(total_triangles,total)
            for i,r in enumerate(rigs):
                for other in rigs[i+1:]:
                    for a in owners[r]:
                        for b in owners[other]:
                            hit=collision(geometry[a],geometry[b])
                            if hit:
                                frames_flagged.add(frame); type_counts[hit]+=1
                                rig_pairs.setdefault((r.name,other.name),set()).add(frame)
                                mesh_pairs.setdefault((a.name,b.name,hit),set()).add(frame)
    finally:
        scene.frame_set(old[0],subframe=old[1])
    return {'samples':len(frames),'step':step,'flagged':len(frames_flagged),'rig_pairs':rig_pairs,
            'mesh_pairs':mesh_pairs,'counts':dict(type_counts),'triangles':total_triangles}

class FIGDEN_OT_mesh_collision_review(bpy.types.Operator):
    bl_idname='figden.mesh_collision_review'
    bl_label='Review Evaluated Mesh Collisions'
    def execute(self,context):
        try:
            r=review_meshes(context,selected_rigs(context))
            lines=['FIGDEN CHARACTER MESH REVIEW — sampled world-space evaluated geometry',
                f"Frames flagged: {r['flagged']}/{r['samples']}; sample step {r['step']} frames",
                f"Peak evaluated triangles: {r['triangles']}; character pairs: {len(r['rig_pairs'])}",
                f"Surface overlap observations: {r['counts'].get('SURFACE',0)}; possible containment observations: {r['counts'].get('CONTAINMENT',0)}",
                '']
            for (a,b,kind),frames in sorted(r['mesh_pairs'].items()):
                lines.append(f'{a} / {b} [{kind}]: {len(frames)} samples; frames '+', '.join(map(str,sorted(frames))))
            lines+=['','Diagnostic only: no mesh or Action was changed. Not continuous physics, self-collision, contact force, or exhaustive containment.']
            name=report_text(context.scene,'Mesh Collision Review',lines)
            context.scene.figden_settings.mesh_collision_summary=f"{r['flagged']}/{r['samples']} frames flagged; {len(r['rig_pairs'])} character pairs"
            self.report({'WARNING'} if r['flagged'] else {'INFO'},context.scene.figden_settings.mesh_collision_summary+'; see '+name)
            return {'FINISHED'}
        except Exception as exc:
            self.report({'ERROR'},str(exc)); return {'CANCELLED'}

CLASSES=(FIGDEN_OT_mesh_collision_review,)
