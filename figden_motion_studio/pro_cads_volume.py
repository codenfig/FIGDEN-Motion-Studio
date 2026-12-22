"""Independent joint-volume diagnostics for closed, oriented triangle patches."""
import math
from collections import defaultdict


def signed_volume(points, triangles):
    if not points or not triangles:
        raise ValueError("Empty patch")
    if any(len(p) != 3 or not all(math.isfinite(x) for x in p) for p in points):
        raise ValueError("Invalid coordinates")
    edges = defaultdict(list)
    faces = set()
    terms = []
    origin = points[0]
    for a,b,c in triangles:
        if len({a,b,c}) != 3 or not all(isinstance(i,int) and 0 <= i < len(points) for i in (a,b,c)):
            raise ValueError("Invalid triangle")
        face = tuple(sorted((a,b,c)))
        if face in faces:
            raise ValueError("Duplicate triangle")
        faces.add(face)
        for i,j in ((a,b),(b,c),(c,a)):
            edges[tuple(sorted((i,j)))].append(i < j)
        u,v,w = ([x-y for x,y in zip(points[i],origin)] for i in (a,b,c))
        terms.append((u[0]*(v[1]*w[2]-v[2]*w[1])+u[1]*(v[2]*w[0]-v[0]*w[2])+u[2]*(v[0]*w[1]-v[1]*w[0]))/6)
    if any(len(d)!=2 or d[0]==d[1] for d in edges.values()):
        raise ValueError("Patch must be closed and consistently oriented")
    volume = math.fsum(terms)
    if not math.isfinite(volume):
        raise ValueError("Nonfinite volume")
    return volume


def compare_volume(reference, evaluated, triangles, epsilon=1e-12):
    if len(reference)!=len(evaluated) or not math.isfinite(epsilon) or epsilon<=0:
        raise ValueError("Invalid comparison")
    rest = signed_volume(reference, triangles)
    current = signed_volume(evaluated, triangles)
    if abs(rest)<=epsilon:
        raise ValueError("Degenerate reference volume")
    return {"reference_volume": abs(rest), "evaluated_volume": abs(current),
            "volume_ratio": abs(current/rest), "orientation_reversed": current*rest<0,
            "collapsed": abs(current)<=epsilon}
