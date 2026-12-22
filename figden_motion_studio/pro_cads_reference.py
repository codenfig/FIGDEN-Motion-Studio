"""CADS reference audit helpers; no Blender dependency or asset redistribution.

Production metrics use the original calibrated lengths, not the projection
solver's independently sampled rest lengths. Edge order is immaterial.
"""
import math


def edge_lengths(points, edges):
    if not points or not edges:
        raise ValueError("Empty geometry")
    if any(len(p) != 3 or not all(math.isfinite(x) for x in p) for p in points):
        raise ValueError("Invalid coordinates")
    result = {}
    for a, b in edges:
        if not (0 <= a < len(points) and 0 <= b < len(points)) or a == b:
            raise ValueError("Invalid edge")
        key = tuple(sorted((a, b)))
        if key in result:
            raise ValueError("Duplicate edge")
        result[key] = math.dist(points[a], points[b])
    return result


def metrics(actual, reference):
    if actual.keys() != reference.keys():
        raise ValueError("Topology mismatch")
    if any(not math.isfinite(x) or x < 0 for d in (actual, reference) for x in d.values()):
        raise ValueError("Invalid edge length")
    ratios = [actual[k] / v for k, v in reference.items() if v > 1e-5]
    if not ratios:
        raise ValueError("No valid reference edges")
    return dict(min_stretch=min(ratios), max_stretch=max(ratios),
                edges_below_025=sum(x < .25 for x in ratios),
                edges_above_3=sum(x >= 3 for x in ratios))


def reconcile(points, edges, base, evaluated, production_lengths):
    """Return separate metrics, never silently substitute a reference.

    production_lengths must correspond to the supplied ordered edges.
    Float64 metrics are diagnostic; Blender float32 boundary counts need
    independent runtime verification against the original worker.
    """
    if len(production_lengths) != len(edges):
        raise ValueError("Reference length count mismatch")
    actual = edge_lengths(points, edges)
    production = {tuple(sorted(e)): v for e, v in zip(edges, production_lengths)}
    return {"base": metrics(actual, edge_lengths(base, edges)),
            "evaluated_rest": metrics(actual, edge_lengths(evaluated, edges)),
            "production": metrics(actual, production)}
