import unittest
import importlib.util
from pathlib import Path

spec = importlib.util.spec_from_file_location("v2", Path(__file__).resolve().parents[1] / "figden_motion_studio/pro_cads_v2.py")
v2 = importlib.util.module_from_spec(spec)
spec.loader.exec_module(v2)
project = v2.project


class VolumeProjectionTests(unittest.TestCase):
    def setUp(self):
        self.points = [(0,0,0), (1,0,0), (0,1,0), (0,0,0.5)]
        self.constraints = [((0,1,2,3), 1/6)]

    def solve(self, **kwargs):
        return project(self.points, [], [], [0,0,0,1],
                       volume_constraints=self.constraints, **kwargs)

    def test_restoration_and_pins(self):
        result = self.solve(max_displacement=1, iterations=40)
        self.assertEqual(result[:3], self.points[:3])
        self.assertAlmostEqual(result[3][2], 1, places=8)
        self.assertEqual(result, self.solve(max_displacement=1, iterations=40))
        self.assertEqual(self.points[3], (0,0,0.5))

    def test_cap(self):
        self.assertAlmostEqual(self.solve(max_displacement=0.1)[3][2], 0.6)

    def test_duplicate_rejected(self):
        self.constraints *= 2
        with self.assertRaises(ValueError):
            self.solve()

    def test_signed_target(self):
        self.constraints = [((0,2,1,3), -1/6)]
        self.assertAlmostEqual(self.solve(max_displacement=1, iterations=40)[3][2],
                               1, places=8)

    def test_all_pinned(self):
        self.assertEqual(project(self.points, [], [], [0]*4,
                                 volume_constraints=self.constraints), self.points)

    def test_mixed_edge_volume(self):
        result = project(self.points, [(0,3)], [1], [0,0,0,1],
                         iterations=40, max_displacement=1,
                         volume_constraints=self.constraints)
        self.assertEqual(result[:3], self.points[:3])
        self.assertAlmostEqual(result[3][2], 1, places=8)
