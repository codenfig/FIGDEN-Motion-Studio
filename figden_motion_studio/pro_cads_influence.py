"""Experimental diagnostic attribution; not a deformation solver."""
import math
from collections import defaultdict


def normalized_weights(weights):
    if any(not isinstance(k, str) or not k or not math.isfinite(v) or v < 0
           for k, v in weights.items()):
        raise ValueError("Invalid influence")
    total = math.fsum(weights.values())
    if not math.isfinite(total):
        raise ValueError("Invalid total influence")
    return {k: v / total for k, v in sorted(weights.items()) if v > 0} if total else {"__unweighted__": 1.0}


def attribute_edges(ratios, influences):
    """Allocate each edge's absolute strain to endpoint groups equally.

    Inputs use persistent base vertex IDs, and only deform-bone weights.
    Results are descriptive attribution, not proof of causal joint defects.
    """
    groups = defaultdict(lambda: dict(edge_mass=0., strain_mass=0., compression_mass=0., stretch_mass=0.))
    seen = set()
    for (a, b), ratio in sorted(ratios.items()):
        edge = tuple(sorted((a, b)))
        if a == b or edge in seen or not math.isfinite(ratio) or ratio < 0:
            raise ValueError("Invalid edge ratio")
        seen.add(edge)
        for vertex in (a, b):
            if vertex not in influences:
                raise ValueError("Missing vertex identity")
            for group, weight in normalized_weights(influences[vertex]).items():
                mass = weight * .5
                row = groups[group]
                row["edge_mass"] += mass
                row["strain_mass"] += mass * abs(ratio - 1)
                row["compression_mass"] += mass * (ratio < .25)
                row["stretch_mass"] += mass * (ratio >= 3)
    return dict(sorted(groups.items()))
