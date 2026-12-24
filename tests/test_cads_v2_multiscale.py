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

    def test_residual_orientation_underflow(self):
        s = 1e-120
        for sign in (-1, 1):
            with self.subTest(sign=sign):
                points = [(0, 0, 0), (s, 0, 0), (0, s, 0),
                          (0, 0, sign*s)]
                report = constraint_residuals(
                    points, [], [], [((0, 1, 2, 3), 1e-300)])
                self.assertEqual(report["inverted_tetrahedra"], int(sign < 0))
                self.assertEqual(report["degenerate_tetrahedra"], 0)
                self.assertEqual(report["volume"]["maximum"], 1e-300)

    def test_residual_intermediate_overflow(self):
        s = 1e155
        points = [(0, 0, 0), (s, 0, 0), (0, s, 0), (0, 0, 1e-10)]
        report = constraint_residuals(
            points, [], [], [((0, 1, 2, 3), 1e300/6)])
        self.assertLess(report["volume"]["maximum"]/1e300, 1e-12)
        self.assertEqual(report["inverted_tetrahedra"], 0)
        self.assertEqual(report["degenerate_tetrahedra"], 1)

    def test_projection_extreme_target_ratio(self):
        s = 1e-120
        points = [(0, 0, 0), (s, 0, 0), (0, s, 0), (0, 0, s)]
        result = project(points, [], [], [0, 0, 0, 1],
                         iterations=1, stiffness=1, max_displacement=1e210,
                         volume_constraints=[((0, 1, 2, 3), 1e-40)])
        self.assertEqual(result[:3], points[:3])
        self.assertAlmostEqual(result[3][2]/6e200, 1.0)

    def test_projection_tiny_movable_gradient(self):
        points = [(0, 0, 0), (1, 0, 0), (0, 1e-170, 0), (0, 0, 1)]
        result = project(points, [], [], [0, 0, 0, 1],
                         iterations=1, stiffness=1, max_displacement=4,
                         volume_constraints=[((0, 1, 2, 3), 2e-170/6)])
        self.assertEqual(result[:3], points[:3])
        self.assertAlmostEqual(result[3][2], 2.0)

    def test_projection_tiny_mobility(self):
        points = [(0, 0, 0), (1, 0, 0), (0, 1, 0), (0, 0, 0.5)]
        result = project(points, [], [], [0, 0, 0, 1e-320],
                         iterations=1, stiffness=1, max_displacement=2,
                         volume_constraints=[((0, 1, 2, 3), 1/6)])
        self.assertEqual(result[:3], points[:3])
        self.assertAlmostEqual(result[3][2], 1.0)


if __name__ == "__main__":
    unittest.main()
