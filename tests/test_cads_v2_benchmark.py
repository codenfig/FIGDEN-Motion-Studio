"""Synthetic timing probe, not a production performance acceptance gate."""
import importlib.util
import json
import math
from pathlib import Path
import statistics
import time
import unittest

_spec = importlib.util.spec_from_file_location(
    "cads_benchmark_solver",
    Path(__file__).resolve().parents[1] / "figden_motion_studio" / "pro_cads_v2.py",
)
_solver = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(_solver)


def benchmark(repeats=5, frames=494):
    if repeats < 1 or frames < 1:
        raise ValueError("positive repeats and frames required")
    cases = {
        "ordinary": 1.0,
        "tiny_mobility": 1e-320,
    }
    report = {}
    for name, mobility in cases.items():
        def solve(frame):
            height = 0.5 + 0.1 * math.sin(frame * 0.1)
            points = [(0, 0, 0), (1, 0, 0), (0, 1, 0), (0, 0, height)]
            result = _solver.project(
                points, [], [], [0, 0, 0, mobility],
                iterations=1, stiffness=1, max_displacement=2,
                volume_constraints=[((0, 1, 2, 3), 1/6)],
            )
            if result[:3] != points[:3] or not math.isclose(result[3][2], 1.0, rel_tol=1e-9):
                raise AssertionError("synthetic projection mismatch")
        solve(0)
        samples = []
        for _ in range(repeats):
            start = time.perf_counter_ns()
            for frame in range(frames):
                solve(frame)
            samples.append((time.perf_counter_ns() - start) / frames)
        report[name] = {"median_ns_per_frame": statistics.median(samples),
                        "samples_ns_per_frame": samples}
    return {"synthetic": True, "frames_per_repeat": frames,
            "repeats": repeats, "cases": report}


class BenchmarkTests(unittest.TestCase):
    def test_synthetic_benchmark(self):
        report = benchmark()
        self.assertEqual(report["frames_per_repeat"], 494)
        for case in report["cases"].values():
            self.assertEqual(len(case["samples_ns_per_frame"]), 5)
            self.assertGreater(case["median_ns_per_frame"], 0)
        print("CADS_V2_BENCHMARK " + json.dumps(report, sort_keys=True), flush=True)


if __name__ == "__main__":
    unittest.main()
