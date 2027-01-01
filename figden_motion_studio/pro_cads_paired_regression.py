"""Stage 5 offline paired-cache diagnostics; never a production acceptance gate."""
import math
from fractions import Fraction

from .pro_cads_cache_validation import validate_cache
from .pro_cads_displacement import displacement_metrics


def _det(points, cell):
    a, b, c, d = [tuple(Fraction(x) for x in points[i]) for i in cell]
    u, v, w = [tuple(x-y for x,y in zip(p,a)) for p in (b,c,d)]
    return (u[0]*(v[1]*w[2]-v[2]*w[1])
            -u[1]*(v[0]*w[2]-v[2]*w[0])
            +u[2]*(v[0]*w[1]-v[1]*w[0]))


def compare_caches(baseline, candidate, reference, vertex_ids, tetrahedra,
                   *, first_frame, coordinate_space, minimum_volume_ratio):
    """Compare signed volume relative to rest; explicit diagnostic threshold.

    Exact determinants avoid intermediate overflow and orientation underflow.
    Metadata is not solver provenance. No acceptance decision is returned.
    """
    if not math.isfinite(minimum_volume_ratio) or not 0 < minimum_volume_ratio < 1:
        raise ValueError("minimum volume ratio must be between zero and one")
    ids = tuple(vertex_ids)
    cells = tuple(tuple(c) for c in tetrahedra)
    baseline, candidate = tuple(baseline), tuple(candidate)
    digest = validate_cache(baseline, ids, cells, first_frame=first_frame,
                            coordinate_space=coordinate_space)
    validate_cache(candidate, ids, cells, first_frame=first_frame,
                   coordinate_space=coordinate_space)
    if len(reference) != len(ids) or any(
        len(p) != 3 or any(type(x) not in (int,float) or not math.isfinite(x)
                           for x in p) for p in reference):
        raise ValueError("invalid reference positions")
    rest = [_det(reference, c) for c in cells]
    if not all(rest):
        raise ValueError("degenerate reference tetrahedron")

    def metrics(points):
        ratios = [_det(points,c)/v for c,v in zip(cells,rest)]
        errors = [float(abs(q-1)) for q in ratios]
        if not all(map(math.isfinite, errors)):
            raise ValueError("unrepresentable volume error")
        return {"inverted_cells": [i for i,q in enumerate(ratios) if q < 0],
                "degenerate_cells": [i for i,q in enumerate(ratios)
                                     if abs(q) <= minimum_volume_ratio],
                "maximum_relative_signed_volume_error": max(errors)}

    rows = []
    for a,b in zip(baseline,candidate):
        rows.append({"frame": a["frame"],
                     "displacement": displacement_metrics(a["positions"],b["positions"]),
                     "baseline": metrics(a["positions"]),
                     "candidate": metrics(b["positions"])})
    return {"schema_version": 1, "qualification": "diagnostic_only",
            "topology_sha256": digest, "coordinate_space": coordinate_space,
            "minimum_volume_ratio": minimum_volume_ratio, "frames": rows}
