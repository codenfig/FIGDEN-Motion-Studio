import importlib.util
from pathlib import Path
import unittest

spec = importlib.util.spec_from_file_location(
    "cads_numeric_guard", Path(__file__).resolve().parents[1] /
    "figden_motion_studio" / "pro_cads_v2.py")
solver = importlib.util.module_from_spec(spec)
spec.loader.exec_module(solver)


class NumericGuardTests(unittest.TestCase):
    def test_noninteger_indices(self):
        for edge in [(0.0, 1), (False, 1), (0, True)]:
            with self.subTest(edge=edge), self.assertRaises(ValueError):
                solver.project([(0, 0, 0), (1, 0, 0)], [edge], [1], [1, 1])

    def test_overflowing_displacement(self):
        with self.assertRaises(ValueError):
            solver.project([(0, 0, 0)], [], [], [1], iterations=1,
                           stiffness=1, max_displacement=1,
                           collision_planes=[(0, (1, 0, 0), 1.7e308),
                                             (0, (1, 0, 0), 1.6e308)])

    def test_integer_edge_still_supported(self):
        self.assertEqual(solver.project([(0, 0, 0), (1, 0, 0)],
                                        [(0, 1)], [1], [1, 1]),
                         [(0, 0, 0), (1, 0, 0)])
