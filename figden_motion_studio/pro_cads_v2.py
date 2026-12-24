"""Experimental CADS V2 edge projection, not wired into production."""
import math
from fractions import Fraction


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
        if type(a) is not int or type(b) is not int or not (0 <= a < n and 0 <= b < n) or a == b:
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
            if not math.isfinite(length):
                raise ValueError("Nonfinite edge projection")
            # Near collapse the edge direction is ill-conditioned; let
            # oriented volume/contact constraints resolve the direction.
            if length == 0 or length / target <= 1e-12 or total == 0:
                continue
            for i, sign in ((a,1),(b,-1)):
                if mobility[i] == 0:
                    continue
                scale = sign * stiffness * (length-target) * (mobility[i]/total)
                for k in range(3):
                    delta[i][k] += scale*(d[k]/length)
                count[i] += 1
        for _, (ids, target) in sorted(volumes.items()):
            a, b, c, d = (current[i] for i in ids)
            u, v, w = ([p[k]-a[k] for k in range(3)] for p in (b,c,d))
            # Normalize geometry before forming quadratic gradients.
            span = max(math.hypot(*edge) for edge in (u, v, w))
            if not math.isfinite(span):
                raise ValueError("Nonfinite volume span")
            if span == 0 or not any(mobility[i] for i in ids):
                continue
            u, v, w = ([x/span for x in edge] for edge in (u, v, w))
            # Exact rational fallback avoids intermediate exponent loss in
            # extreme ratios. Keep the normal floating-point path fast.
            def cross(x, y):
                return tuple((x[(k+1)%3]*y[(k+2)%3]
                              - x[(k+2)%3]*y[(k+1)%3])/6 for k in range(3))
            gb, gc, gd = cross(v,w), cross(w,u), cross(u,v)
            ga = tuple(-gb[k]-gc[k]-gd[k] for k in range(3))
            gradients = (ga, gb, gc, gd)
            volume = sum(u[k]*gb[k] for k in range(3))
            normalized_target = target / span / span / span
            denom = sum(mobility[i]*sum(x*x for x in g)
                        for i,g in zip(ids, gradients))
            # Evaluate extreme cases in dimensional units using exact
            # representations of the input floats, not normalized edges.
            extreme = (not math.isfinite(normalized_target)
                       or abs(normalized_target) < 1e-150
                       or abs(normalized_target) > 1e150
                       or denom < 1e-150 or abs(volume) < 1e-150
                       or span < 1e-150 or span > 1e150)
            if extreme:
                a, b, c, d = (tuple(map(Fraction, current[i])) for i in ids)
                u, v, w = ([p[k]-a[k] for k in range(3)] for p in (b,c,d))
                gb, gc, gd = cross(v,w), cross(w,u), cross(u,v)
                ga = tuple(-gb[k]-gc[k]-gd[k] for k in range(3))
                gradients = (ga, gb, gc, gd)
                volume = sum(u[k]*gb[k] for k in range(3))
                denom = sum(Fraction(mobility[i])*sum(x*x for x in g)
                            for i,g in zip(ids, gradients))
                if not denom:
                    continue
                for i,g in zip(ids, gradients):
                    if mobility[i] == 0:
                        continue
                    scale = -Fraction(stiffness)*(volume-Fraction(target))*Fraction(mobility[i])/denom
                    try:
                        correction = tuple(float(scale*x) for x in g)
                    except OverflowError as exc:
                        raise ValueError("Nonfinite volume correction") from exc
                    for k in range(3):
                        delta[i][k] += correction[k]
                    count[i] += 1
                continue
            for i,g in zip(ids, gradients):
                if mobility[i] == 0:
                    continue
                scale = -stiffness*(volume-normalized_target)*mobility[i]/denom
                scale *= span
                if not math.isfinite(scale):
                    raise ValueError("Nonfinite volume correction")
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
            if not math.isfinite(distance):
                raise ValueError("Nonfinite displacement")
            factor = min(1.0, max_displacement/distance) if distance else 1.0
            current[i] = tuple(original[i][k]+factor*offset[k] for k in range(3))
            if not all(map(math.isfinite,current[i])):
                raise ValueError("Nonfinite projection")
    return current


def constraint_residuals(points, edges, rest_lengths, volume_constraints=(),
                         collision_planes=()):
    """Measure absolute residuals in caller units (volume in cubic units).

    Uses the same constraint validation as project, without moving vertices.
    Residuals are geometric observations, not convergence or acceptance flags.
    """
    points = [tuple(map(float, p)) for p in points]
    edges, rest_lengths = list(edges), list(rest_lengths)
    volume_constraints = [(tuple(ids), target) for ids, target in volume_constraints]
    collision_planes = [(i, tuple(normal), offset)
                        for i, normal, offset in collision_planes]
    project(points, edges, rest_lengths, [0.0]*len(points), iterations=1,
            max_displacement=0.0, volume_constraints=volume_constraints,
            collision_planes=collision_planes)
    edge_errors = []
    for (a, b), target in sorted(zip(edges, rest_lengths),
                                 key=lambda pair: tuple(sorted(pair[0]))):
        edge_errors.append(abs(math.dist(points[a], points[b])-target))
    volume_errors = []
    inverted = 0
    degenerate = 0
    for ids, target in sorted(volume_constraints, key=lambda item: sorted(item[0])):
        a, b, c, d = (points[i] for i in ids)
        u, v, w = ([p[k]-a[k] for k in range(3)] for p in (b,c,d))
        # Normalize by the longest edge: determinant is dimensionless.
        vertices = (a, b, c, d)
        span = max(math.dist(p, q) for j, p in enumerate(vertices)
                   for q in vertices[j+1:])
        if not math.isfinite(span):
            raise ValueError("Nonfinite tetrahedral span")
        determinant = 0.0
        if span == 0:
            degenerate += 1
        else:
            un, vn, wn = ([x/span for x in edge] for edge in (u, v, w))
            determinant = math.fsum(un[k]*(vn[(k+1)%3]*wn[(k+2)%3]
                              - vn[(k+2)%3]*wn[(k+1)%3]) for k in range(3))
            degenerate += int(abs(determinant) <= 1e-12)
        # Reconstruct cubic units without forming span**3. Orientation
        # remains meaningful even when dimensional volume underflows.
        mantissa, exponent = math.frexp(span)
        try:
            volume = math.ldexp(determinant * mantissa**3 / 6, 3*exponent)
        except OverflowError as exc:
            raise ValueError("Nonfinite volume residual") from exc
        volume_errors.append(abs(volume-target))
        inverted += int(determinant != 0 and (determinant < 0) != (target < 0))
    penetrations = []
    for i, normal, offset in sorted(collision_planes):
        gap = sum(x*y for x,y in zip(normal, points[i]))-offset
        if not math.isfinite(gap):
            raise ValueError("Nonfinite collision residual")
        penetrations.append(max(0.0, -gap))
    def summary(values):
        if not all(map(math.isfinite, values)):
            raise ValueError("Nonfinite constraint residual")
        return {"count": len(values), "maximum": max(values, default=0.0),
                "rms": math.hypot(*(x/math.sqrt(len(values)) for x in values)) if values else 0.0}
    return {"edge": summary(edge_errors), "volume": summary(volume_errors),
            "collision": summary(penetrations), "inverted_tetrahedra": inverted,
            "degenerate_tetrahedra": degenerate,
            "penetrating_contacts": sum(x > 0 for x in penetrations)}


def convergence_report(points, edges, rest_lengths, *, edge_tolerance,
                       volume_tolerance, collision_tolerance,
                       volume_constraints=(), collision_planes=()):
    """Assess final geometry against explicit absolute tolerances.

    Distances use caller units; volume uses cubic units. This is not a
    feasibility proof or a production acceptance decision.
    """
    tolerances = {"edge": edge_tolerance, "volume": volume_tolerance,
                  "collision": collision_tolerance}
    if any(not math.isfinite(t) or t < 0 for t in tolerances.values()):
        raise ValueError("Invalid convergence tolerance")
    report = constraint_residuals(points, edges, rest_lengths,
                                  volume_constraints, collision_planes)
    failures = [name for name, tolerance in tolerances.items()
                if report[name]["maximum"] > tolerance]
    for name in ("inverted_tetrahedra", "degenerate_tetrahedra"):
        if report[name]:
            failures.append(name)
    return {"residuals": report, "tolerances": tolerances,
            "failed_checks": failures, "within_tolerances": not failures}
