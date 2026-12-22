"""Experimental CADS V2 edge projection, not wired into production."""
import math


def project(points, edges, rest_lengths, mobility, iterations=12,
            stiffness=0.5, max_displacement=0.05, volume_constraints=(),
            collision_planes=()):
    """Deterministic Jacobi projection with pinned vertices and total travel cap.

    All coordinates and displacement limits must use the same space/units.
    Rest lengths are solver targets, not production acceptance references.
    Returns fresh coordinates; does not mutate the caller's mesh.
    """
    original = [tuple(map(float, p)) for p in points]
    n = len(original)
    if not n or any(len(p) != 3 or not all(map(math.isfinite, p)) for p in original):
        raise ValueError("Invalid geometry")
    if len(mobility) != n or any(not math.isfinite(w) or not 0 <= w <= 1 for w in mobility):
        raise ValueError("Invalid mobility")
    if len(edges) != len(rest_lengths) or (not edges and not volume_constraints and not collision_planes):
        raise ValueError("Invalid constraints")
    if not isinstance(iterations, int) or not 1 <= iterations <= 1000:
        raise ValueError("Invalid iteration count")
    if not math.isfinite(stiffness) or not 0 < stiffness <= 1:
        raise ValueError("Invalid stiffness")
    if not math.isfinite(max_displacement) or max_displacement < 0:
        raise ValueError("Invalid displacement limit")
    constraints = {}
    for (a,b), length in zip(edges, rest_lengths):
        if not (0 <= a < n and 0 <= b < n) or a == b:
            raise ValueError("Invalid edge")
        key = tuple(sorted((a,b)))
        if key in constraints or not math.isfinite(length) or length <= 0:
            raise ValueError("Invalid rest constraint")
        constraints[key] = length
    # Oriented tetrahedra: (four vertex indices, signed target volume).
    volumes = {}
    for indices, target in volume_constraints:
        ids = tuple(indices)
        if (len(ids) != 4 or len(set(ids)) != 4
                or any(type(i) is not int or not 0 <= i < n for i in ids)
                or not math.isfinite(target) or target == 0):
            raise ValueError("Invalid volume constraint")
        key = tuple(sorted(ids))
        if key in volumes:
            raise ValueError("Duplicate volume constraint")
        volumes[key] = (ids, target)
    # Unilateral point/plane contacts: (vertex, unit normal, offset).
    # Feasible half-space is dot(normal, point) >= offset.
    planes = set()
    for i, normal, offset in collision_planes:
        normal = tuple(map(float, normal))
        if (type(i) is not int or not 0 <= i < n or len(normal) != 3
                or not all(map(math.isfinite, normal))
                or not math.isclose(math.hypot(*normal), 1.0, rel_tol=1e-9)
                or not math.isfinite(offset)):
            raise ValueError("Invalid collision plane")
        key = (i, normal, float(offset))
        if key in planes:
            raise ValueError("Duplicate collision plane")
        planes.add(key)
    planes = sorted(planes)
    current = list(original)
    for _ in range(iterations):
        delta = [[0.0]*3 for _ in current]
        count = [0]*n
        for (a,b), target in sorted(constraints.items()):
            d = [current[b][k]-current[a][k] for k in range(3)]
            length = math.hypot(*d)
            total = mobility[a]+mobility[b]
            if length <= 1e-12 or total == 0:
                continue
            for i, sign in ((a,1),(b,-1)):
                if mobility[i] == 0:
                    continue
                scale = sign * stiffness * (length-target)/length * mobility[i]/total
                for k in range(3):
                    delta[i][k] += scale*d[k]
                count[i] += 1
        for _, (ids, target) in sorted(volumes.items()):
            a, b, c, d = (current[i] for i in ids)
            u, v, w = ([p[k]-a[k] for k in range(3)] for p in (b,c,d))
            def cross(x, y):
                return tuple((x[(k+1)%3]*y[(k+2)%3]
                              - x[(k+2)%3]*y[(k+1)%3])/6 for k in range(3))
            gb, gc, gd = cross(v,w), cross(w,u), cross(u,v)
            ga = tuple(-gb[k]-gc[k]-gd[k] for k in range(3))
            gradients = (ga, gb, gc, gd)
            volume = sum(u[k]*gb[k] for k in range(3))
            denom = sum(mobility[i]*sum(x*x for x in g)
                        for i,g in zip(ids, gradients))
            if not math.isfinite(denom) or not math.isfinite(volume):
                raise ValueError("Nonfinite volume projection")
            if denom <= 1e-30:
                continue
            for i,g in zip(ids, gradients):
                if mobility[i] == 0:
                    continue
                scale = -stiffness*(volume-target)*mobility[i]/denom
                for k in range(3):
                    delta[i][k] += scale*g[k]
                count[i] += 1
        for i, normal, offset in planes:
            if mobility[i] == 0:
                continue
            penetration = offset - sum(x*y for x,y in zip(normal, current[i]))
            if not math.isfinite(penetration):
                raise ValueError("Nonfinite collision projection")
            if penetration <= 0:
                continue
            # Single movable vertex: inverse mass cancels in PBD projection.
            for k in range(3):
                delta[i][k] += stiffness * penetration * normal[k]
            count[i] += 1
        for i in range(n):
            if not count[i]:
                continue
            offset = [current[i][k]+delta[i][k]/count[i]-original[i][k] for k in range(3)]
            distance = math.hypot(*offset)
            factor = min(1.0, max_displacement/distance) if distance else 1.0
            current[i] = tuple(original[i][k]+factor*offset[k] for k in range(3))
            if not all(map(math.isfinite,current[i])):
                raise ValueError("Nonfinite projection")
    return current
