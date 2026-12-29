"""Preparatory input manifest checks; not proof of solver execution."""
import hashlib
import json
import math
import re

ROLES = ("reference", "topology", "influences", "motion", "shared_settings")

def input_manifest(payloads, *, meters_per_unit, coordinate_space, first_frame):
    """Hash exact input bytes by role; solver-specific settings are separate."""
    if set(payloads) != set(ROLES):
        raise ValueError("exact input roles required")
    if type(meters_per_unit) not in (int, float) or not math.isfinite(meters_per_unit) or meters_per_unit <= 0:
        raise ValueError("positive calibrated scale required")
    if type(coordinate_space) is not str or not coordinate_space.strip() or type(first_frame) is not int:
        raise ValueError("explicit coordinate space and frame origin required")
    if any(type(payloads[k]) is not bytes or not payloads[k] for k in ROLES):
        raise ValueError("nonempty input bytes required")
    return {"schema": 1, "meters_per_unit": float(meters_per_unit),
            "coordinate_space": coordinate_space, "first_frame": first_frame,
            "frame_count": 494,
            "inputs": {k: hashlib.sha256(payloads[k]).hexdigest() for k in ROLES}}

def manifest_digest(manifest):
    if set(manifest) != {"schema", "meters_per_unit", "coordinate_space", "first_frame", "frame_count", "inputs"}:
        raise ValueError("invalid manifest fields")
    if type(manifest["schema"]) is not int or manifest["schema"] != 1 or type(manifest["frame_count"]) is not int or manifest["frame_count"] != 494:
        raise ValueError("invalid schema or frame count")
    inputs = manifest["inputs"]
    if set(inputs) != set(ROLES) or any(type(v) is not str or not re.fullmatch("[0-9a-f]{64}", v) for v in inputs.values()):
        raise ValueError("invalid input hashes")
    normalized = input_manifest({k: b"x" for k in ROLES},
        meters_per_unit=manifest["meters_per_unit"], coordinate_space=manifest["coordinate_space"],
        first_frame=manifest["first_frame"])
    normalized["inputs"] = inputs
    return hashlib.sha256(json.dumps(normalized, sort_keys=True, separators=(",", ":"), ensure_ascii=True).encode("ascii")).hexdigest()

def require_matching_inputs(v1, v2, expected):
    """Compare declarations against independently reconstructed expected manifest."""
    digest = manifest_digest(expected)
    if manifest_digest(v1) != digest or manifest_digest(v2) != digest:
        raise ValueError("solver input provenance mismatch")
    return digest
