import importlib.util
from pathlib import Path
import unittest

spec = importlib.util.spec_from_file_location(
    "cads_v2_residuals", Path(__file__).resolve().parents[1] /
    "figden_motion_studio" / "pro_cads_v2.py")
solver = importlib.util.module_from_spec(spec)
spec.loader.exec_module(solver)


class ResidualTests(unittest.TestCase):
    def test_edge_error(self):
        result = solver.constraint_residuals([(0,0,0), (2,0,0)], [(0,1)], [1])
        self.assertEqual(result["edge"], {"count": 1, "maximum": 1, "rms": 1})
        self.assertEqual(result["volume"]["count"], 0)

    def test_inverted_volume(self):
        result = solver.constraint_residuals(
            [(0,0,0), (1,0,0), (0,1,0), (0,0,-1)], [], [],
            volume_constraints=[((0,1,2,3), 1/6)])
        self.assertAlmostEqual(result["volume"]["maximum"], 1/3)
        self.assertEqual(result["inverted_tetrahedra"], 1)

    def test_pinned_penetration(self):
        points = [(0,0,-2)]
        planes = [(0,(0,0,1),0)]
        projected = solver.project(points, [], [], [0], collision_planes=planes)
        result = solver.constraint_residuals(projected, [], [], collision_planes=planes)
        self.assertEqual(result["collision"]["maximum"], 2)
        self.assertEqual(result["penetrating_contacts"], 1)

    def test_order_and_separation(self):
        points = [(0,0,1), (0,0,-1)]
        planes = [(0,(0,0,1),0), (1,(0,0,1),0)]
        a = solver.constraint_residuals(points, [], [], collision_planes=planes)
        b = solver.constraint_residuals(points, [], [], collision_planes=planes[::-1])
        self.assertEqual(a, b)
        self.assertEqual(a["penetrating_contacts"], 1)
        self.assertAlmostEqual(a["collision"]["rms"], 2**-0.5)

    def test_invalid_normal(self):
        with self.assertRaises(ValueError):
            solver.constraint_residuals([(0,0,0)], [], [],
                                        collision_planes=[(0,(0,0,2),0)])
