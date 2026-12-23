"""Synthetic scale invariance checks; not production qualification."""
import unittest
import importlib.util
from pathlib import Path

_spec = importlib.util.spec_from_file_location(
    "cads_v2_multiscale_solver",
    Path(__file__).resolve().parents[1] / "figden_motion_studio" / "pro_cads_v2.py",
)
_solver = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(_solver)
project = _solver.project
constraint_residuals = _solver.constraint_residuals


class MultiscaleCADSTests(unittest.TestCase):
    def test_edge_projection(self):
        for s in (1e-15, 1e-6, 1.0, 1e6):
            with self.subTest(scale=s):
                result = project([(0, 0, 0), (2*s, 0, 0)], [(0, 1)],
                                 [s], [0, 1], iterations=1,
                                 stiffness=1, max_displacement=2*s)
                self.assertAlmostEqual(result[1][0]/s, 1.0)
                self.assertEqual(result[0], (0, 0, 0))

    def test_tetrahedral_degeneracy(self):
        for s in (1e-15, 1e-6, 1.0, 1e6):
            for height, expected in ((1.0, 0), (1e-14, 1), (0.0, 1)):
                with self.subTest(scale=s, height=height):
                    points = [(0, 0, 0), (s, 0, 0), (0, s, 0),
                              (0, 0, height*s)]
                    report = constraint_residuals(
                        points, [], [], [((0, 1, 2, 3), s**3/6)])
                    self.assertEqual(report["degenerate_tetrahedra"], expected)

    def test_volume_projection(self):
        for s in (1e-15, 1e-6, 1.0, 1e6, 1e90):
            for sign in (-1, 1):
                with self.subTest(scale=s, orientation=sign):
                    points = [(0, 0, 0), (s, 0, 0), (0, s, 0),
                              (0, 0, sign*s/2)]
                    result = project(points, [], [], [0, 0, 0, 1],
                                     iterations=1, stiffness=1,
                                     max_displacement=2*s,
                                     volume_constraints=[((0, 1, 2, 3), sign*s**3/6)])
                    self.assertEqual(result[:3], points[:3])
                    self.assertAlmostEqual(result[3][2]/s, sign)


if __name__ == "__main__":
    unittest.main()
