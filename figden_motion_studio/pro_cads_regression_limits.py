"""Explicit Stage 5 diagnostic limits; never production qualification."""
import math


def evaluate_limits(report, *, first_frame, maximum_displacement,
                    maximum_volume_error, calibration_id):
    """Return per-frame violations against caller-supplied calibrated limits."""
    if type(first_frame) is not int or not isinstance(calibration_id, str) or not calibration_id.strip():
        raise ValueError("frame origin and calibration identifier required")
    def number(value):
        if type(value) not in (int, float) or not math.isfinite(value) or value < 0:
            raise ValueError("expected finite nonnegative metric")
        return value
    maximum_displacement = number(maximum_displacement)
    maximum_volume_error = number(maximum_volume_error)
    if report.get("schema_version") != 1 or report.get("qualification") != "diagnostic_only":
        raise ValueError("unsupported diagnostic report")
    rows = report["frames"]
    if len(rows) != 494:
        raise ValueError("expected 494 frames")
    violations = []
    for index, row in enumerate(rows):
        if type(row["frame"]) is not int or row["frame"] != first_frame + index:
            raise ValueError("invalid frame sequence")
        candidate = row["candidate"]
        reasons = []
        if number(row["displacement"]["maximum"]) > maximum_displacement:
            reasons.append("displacement")
        if number(candidate["maximum_relative_signed_volume_error"]) > maximum_volume_error:
            reasons.append("volume_error")
        for key in ("inverted_cells", "degenerate_cells"):
            cells = candidate[key]
            if not isinstance(cells, list) or any(type(i) is not int or i < 0 for i in cells):
                raise ValueError("invalid cell indices")
            if cells:
                reasons.append(key)
        if reasons:
            violations.append({"frame": row["frame"], "reasons": reasons})
    return {"qualification": "diagnostic_only", "calibration_id": calibration_id,
            "limits": {"maximum_displacement": maximum_displacement,
                       "maximum_volume_error": maximum_volume_error},
            "within_limits": not violations, "violations": violations}
