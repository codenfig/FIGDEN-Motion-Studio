"""Shared MediaPipe landmark-to-local-rotation solver."""
import math
from mathutils import Vector, Matrix
from .universal_rig import resolve,require,require_fk

MAP={'upperarm01.L':(11,13),'lowerarm01.L':(13,15),
     'upperarm01.R':(12,14),'lowerarm01.R':(14,16),
     'upperleg01.L':(23,25),'lowerleg01.L':(25,27),
     'upperleg01.R':(24,26),'lowerleg01.R':(26,28),
     'foot.L':(27,31),'foot.R':(28,32)}

class PoseSolver:
    def __init__(self,rig):
        mapping=resolve(rig)
        require(mapping,tuple(MAP)+('root','spine05','head'))
        bones={n:rig.pose.bones[mapping[n]] for n in MAP}
        torso=[n for n in ('root','spine05','spine03','spine01','head') if n in mapping]
        bones.update({n:rig.pose.bones[mapping[n]] for n in torso})
        require_fk(rig,bones.values())
        # Process ancestors before descendants, including rigs with intervening bones.
        def depth(n):
            p=bones[n].parent
            d=0
            while p: d+=1; p=p.parent
            return d
        roles=sorted(bones,key=depth)
        if any(b.rotation_mode=='AXIS_ANGLE' for b in bones.values()):
            raise ValueError('Use Euler or quaternion rotation modes')
        self.bones=bones
        self.torso=torso
        self.roles=roles
        self.previous={}
    def solve(self,pts):
        if not pts or len(pts)!=33: return {}
        result={}
        def point(i):
            x,y,z,v=pts[i]
            if v<.55 or not all(math.isfinite(a) for a in (x,y,z,v)): return None
            return Vector((x,z,-y))
        desired={}
        for n in self.roles:
            if n in self.torso:
                l,r,hl,hr=[point(i) for i in (11,12,23,24)]
                if any(v is None for v in (l,r,hl,hr)): continue
                p=(hl+hr)*.5
                q=(l+r)*.5
                if n=='head':
                    ears=[point(i) for i in (7,8)]
                    if any(v is None for v in ears): continue
                    p=q
                    q=(ears[0]+ears[1])*.5
            else:
                a,b=MAP[n]
                p,q=point(a),point(b)
            if p is None or q is None or (q-p).length<.00001: continue
            bone=self.bones[n]
            rest=bone.bone.matrix_local.to_quaternion()
            direction=rest @ Vector((0,1,0))
            world=direction.rotation_difference((q-p).normalized()) @ rest
            if n in self.torso:
                # Anatomical frame: right-to-left axis and torso up.
                side=(hl-hr) if n=='root' else (l-r)
                if n=='head': side=ears[0]-ears[1]
                up=(q-p).normalized()
                side=side-up*side.dot(up)
                if side.length>1e-5:
                    side.normalize()
                    forward=up.cross(side).normalized()
                    basis=Matrix((side,forward,up)).transposed()
                    # Rest convention: character left +X, forward -Y, up +Z.
                    reference=Matrix(((1,0,0),(0,1,0),(0,0,1)))
                    world=(basis @ reference.transposed()).to_quaternion() @ rest
            parent=bone.parent
            parent_pose=parent.bone.matrix_local.to_quaternion() if parent else None
            while parent:
                if parent.name in desired:
                    parent_pose=desired[parent.name] @ parent.bone.matrix_local.to_quaternion().inverted() @ bone.parent.bone.matrix_local.to_quaternion()
                    break
                parent=parent.parent
            local=rest.inverted() @ world if not bone.parent else rest.inverted() @ bone.parent.bone.matrix_local.to_quaternion() @ parent_pose.inverted() @ world
            if n in self.previous: local=self.previous[n].slerp(local,.45)
            self.previous[n]=local
            desired[bone.name]=(parent_pose @ bone.parent.bone.matrix_local.to_quaternion().inverted() @ rest @ local) if bone.parent else rest @ local
            result[n]=local
        return result
