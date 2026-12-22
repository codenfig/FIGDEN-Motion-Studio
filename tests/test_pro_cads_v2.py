import importlib.util
from pathlib import Path
import unittest

spec = importlib.util.spec_from_file_location("v2", Path(__file__).resolve().parents[1] / "figden_motion_studio/pro_cads_v2.py")
v2 = importlib.util.module_from_spec(spec)
spec.loader.exec_module(v2)


class ProjectionTests(unittest.TestCase):
    def test_pinned_convergence(self):
        p = [(0,0,0),(2,0,0)]
        out = v2.project(p, [(0,1)], [1], [0,1], stiffness=1, max_displacement=2)
        self.assertEqual(out, [(0,0,0),(1,0,0)])
        self.assertEqual(p[1], (2,0,0))

    def test_cap(self):
        out = v2.project([(0,0,0),(2,0,0)], [(0,1)], [1], [0,1], max_displacement=.1)
        self.assertAlmostEqual(out[1][0], 1.9)

    def test_compression(self):
        out = v2.project([(0,0,0),(.5,0,0)], [(0,1)], [1], [1,1], stiffness=1, max_displacement=1)
        self.assertAlmostEqual(out[1][0]-out[0][0], 1)

    def test_order(self):
        p = [(0,0,0),(2,0,0),(4,0,0)]
        self.assertEqual(v2.project(p, [(0,1),(1,2)], [1,1], [1,1,1]),
                         v2.project(p, [(2,1),(1,0)], [1,1], [1,1,1]))

    def test_duplicate(self):
        with self.assertRaises(ValueError):
            v2.project([(0,0,0),(2,0,0)], [(0,1),(1,0)], [1,1], [1,1])

    def test_invalid_mobility(self):
        with self.assertRaises(ValueError):
            v2.project([(0,0,0),(2,0,0)], [(0,1)], [1], [0,float("nan")])
