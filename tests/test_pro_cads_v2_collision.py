import importlib.util
from pathlib import Path
import unittest

spec = importlib.util.spec_from_file_location(
    "cads_v2_collision", Path(__file__).resolve().parents[1] /
    "figden_motion_studio" / "pro_cads_v2.py")
solver = importlib.util.module_from_spec(spec)
spec.loader.exec_module(solver)


class CollisionTests(unittest.TestCase):
    def solve(self, points, planes, mobility=None, **kwargs):
        options = dict(iterations=40, stiffness=1, max_displacement=2)
        options.update(kwargs)
        return solver.project(points, [], [], mobility or [1]*len(points),
                              collision_planes=planes, **options)

    def test_penetration_and_separation(self):
        points = [(0,0,-1), (0,0,1)]
        result = self.solve(points, [(0,(0,0,1),0), (1,(0,0,1),0)])
        self.assertEqual(result, [(0,0,0), (0,0,1)])
        self.assertEqual(points[0], (0,0,-1))

    def test_pinned_and_cap(self):
        result = self.solve([(0,0,-1), (0,0,-1)],
                            [(0,(0,0,1),0), (1,(0,0,1),0)],
                            [0,1], max_displacement=0.25)
        self.assertEqual(result, [(0,0,-1), (0,0,-0.75)])

    def test_order(self):
        planes = [(0,(1,0,0),0), (0,(0,1,0),0)]
        a = self.solve([(-1,-1,0)], planes)
        self.assertEqual(a, self.solve([(-1,-1,0)], planes[::-1]))
        self.assertAlmostEqual(a[0][0], 0)
        self.assertAlmostEqual(a[0][1], 0)

    def test_invalid(self):
        plane = (0,(0,0,1),0)
        for planes in ([plane,plane], [(0,(0,0,2),0)],
                       [(1,(0,0,1),0)], [(0,(0,0,1),float("nan"))]):
            with self.subTest(planes=planes), self.assertRaises(ValueError):
                self.solve([(0,0,-1)], planes)

    def test_mixed_edge_volume_contact(self):
        points = [(0,0,0), (1,0,0), (0,1,0), (0,0,-0.1)]
        result = solver.project(points, [(0,3)], [1], [0,0,0,1],
                                iterations=100, stiffness=0.5,
                                max_displacement=2,
                                volume_constraints=[((0,1,2,3),1/6)],
                                collision_planes=[(3,(0,0,1),0)])
        self.assertEqual(result[:3], points[:3])
        self.assertAlmostEqual(result[3][2], 1, places=6)
