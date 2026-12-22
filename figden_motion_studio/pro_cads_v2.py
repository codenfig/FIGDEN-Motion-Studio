"""Experimental CADS V2 edge projection, not wired into production."""
import math


def project(points, edges, rest_lengths, mobility, iterations=12,
            stiffness=0.5, max_displacement=0.05):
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
    if len(edges) != len(rest_lengths) or not edges:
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
