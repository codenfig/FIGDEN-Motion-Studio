import importlib.util
from pathlib import Path
import unittest

spec = importlib.util.spec_from_file_location(
    "cads_v2", Path(__file__).resolve().parents[1] /
    "figden_motion_studio" / "pro_cads_v2.py")
solver = importlib.util.module_from_spec(spec)
spec.loader.exec_module(solver)


class ConvergenceTests(unittest.TestCase):
    def report(self, points, edges=(), lengths=(), **kwargs):
        return solver.convergence_report(
            points, edges, lengths, edge_tolerance=0.125,
            volume_tolerance=1.0, collision_tolerance=0.0, **kwargs)

    def test_inclusive_edge_boundary(self):
        self.assertTrue(self.report([(0,0,0),(1.125,0,0)],
                                    [(0,1)], [1])["within_tolerances"])
        self.assertEqual(self.report([(0,0,0),(1.25,0,0)],
                                     [(0,1)], [1])["failed_checks"], ["edge"])

    def test_collapsed_volume_fails_even_with_loose_tolerance(self):
        result = self.report([(0,0,0),(1,0,0),(0,1,0),(1,1,0)],
                             volume_constraints=[((0,1,2,3), 1/6)])
        self.assertEqual(result["failed_checks"], ["degenerate_tetrahedra"])

    def test_penetration(self):
        result = self.report([(0,0,-1)], collision_planes=[(0,(0,0,1),0)])
        self.assertEqual(result["failed_checks"], ["collision"])

    def test_invalid_tolerance(self):
        with self.assertRaises(ValueError):
            solver.convergence_report([(0,0,0)], [], [],
                edge_tolerance=float("nan"), volume_tolerance=0,
                collision_tolerance=0, collision_planes=[(0,(0,0,1),0)])
