"""Preparatory cache identity checks; not production qualification."""
import hashlib
import json
import math


def topology_fingerprint(vertex_ids, tetrahedra):
    ids = tuple(vertex_ids)
    if not ids or any(type(v) is not str or not v for v in ids):
        raise ValueError("nonempty string vertex identities required")
    if len(set(ids)) != len(ids):
        raise ValueError("duplicate vertex identity")
    cells = []
    seen = set()
    for cell in tetrahedra:
        cell = tuple(cell)
        if (len(cell) != 4 or any(type(i) is not int or not 0 <= i < len(ids)
                                 for i in cell) or len(set(cell)) != 4):
            raise ValueError("invalid tetrahedron")
        key = tuple(sorted(cell))
        if key in seen:
            raise ValueError("duplicate tetrahedron")
        seen.add(key)
        cells.append(cell)
    if not cells:
        raise ValueError("tetrahedral topology required")
    payload = json.dumps([ids, cells], ensure_ascii=True, separators=(",", ":"))
    return hashlib.sha256(payload.encode("ascii")).hexdigest()


def validate_cache(frames, vertex_ids, tetrahedra, *, first_frame, coordinate_space):
    """Validate ordered frame records, returning identity fingerprint only.

    Each record contains frame, vertex_ids, topology_sha256, coordinate_space,
    and positions. Caller must independently establish provenance and units.
    """
    ids = tuple(vertex_ids)
    digest = topology_fingerprint(ids, tetrahedra)
    if type(first_frame) is not int or not isinstance(coordinate_space, str) or not coordinate_space.strip():
        raise ValueError("explicit frame origin and coordinate space required")
    count = 0
    for record in frames:
        if count >= 494 or type(record["frame"]) is not int or record["frame"] != first_frame + count:
            raise ValueError("unexpected frame sequence")
        if (tuple(record["vertex_ids"]) != ids or record["topology_sha256"] != digest
                or record["coordinate_space"] != coordinate_space):
            raise ValueError("cache identity mismatch")
        positions = record["positions"]
        if len(positions) != len(ids):
            raise ValueError("vertex count mismatch")
        for point in positions:
            if len(point) != 3 or any(type(x) not in (int, float) or not math.isfinite(x) for x in point):
                raise ValueError("invalid position")
        count += 1
    if count != 494:
        raise ValueError("exactly 494 frames required")
    return digest
