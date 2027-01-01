import importlib.util
from pathlib import Path
import unittest

spec = importlib.util.spec_from_file_location("limits", Path(__file__).resolve().parents[1] / "figden_motion_studio/pro_cads_regression_limits.py")
mod = importlib.util.module_from_spec(spec)
spec.loader.exec_module(mod)


class RegressionLimitsTests(unittest.TestCase):
    def setUp(self):
        self.report = dict(schema_version=1, qualification="diagnostic_only",
                           frames=[dict(frame=i, displacement={"maximum": 0.5},
                                        candidate=dict(maximum_relative_signed_volume_error=0.1,
                                                       inverted_cells=[], degenerate_cells=[]))
                                   for i in range(1, 495)])

    def evaluate(self, limit=0.5):
        return mod.evaluate_limits(self.report, first_frame=1,
                                   maximum_displacement=limit, maximum_volume_error=0.1,
                                   calibration_id="synthetic")

    def test_boundary(self):
        result = self.evaluate()
        self.assertTrue(result["within_limits"])
        self.assertEqual(result["qualification"], "diagnostic_only")

    def test_violations(self):
        row = self.report["frames"][-1]
        row["displacement"]["maximum"] = 1
        row["candidate"].update(maximum_relative_signed_volume_error=2,
                                inverted_cells=[0], degenerate_cells=[1])
        self.assertEqual(self.evaluate()["violations"], [
            {"frame": 494, "reasons": ["displacement", "volume_error",
                                       "inverted_cells", "degenerate_cells"]}])

    def test_invalid(self):
        for limit in (float("nan"), float("inf"), -1, True):
            with self.assertRaises(ValueError):
                self.evaluate(limit)
        self.report["frames"][-1]["frame"] = 493
        with self.assertRaises(ValueError):
            self.evaluate()

    def test_nonfinite_metric(self):
        self.report["frames"][0]["displacement"]["maximum"] = float("nan")
        with self.assertRaises(ValueError):
            self.evaluate()
