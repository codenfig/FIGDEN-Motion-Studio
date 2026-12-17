import importlib.util
from pathlib import Path
import unittest

spec = importlib.util.spec_from_file_location("path_navigation", Path(__file__).resolve().parents[1] / "figden_motion_studio" / "path_navigation.py")
module = importlib.util.module_from_spec(spec)
spec.loader.exec_module(module)

class NavigationTests(unittest.TestCase):
    def test_distance(self):
        p = module.NavigationPath([(0,0,0),(3,0,0),(3,4,0)])
        self.assertEqual(p.length,7)
        self.assertEqual(p.sample(5),((3,2,0),(0,1,0)))
        self.assertEqual(p.sample(99)[0],(3,4,0))
    def test_loop(self):
        p = module.NavigationPath([(0,0,0),(3,0,0),(3,4,0)],True)
        self.assertEqual(p.length,12)
        self.assertEqual(p.sample(13),p.sample(1))
    def test_speed(self):
        p = module.NavigationPath([(0,0,0),(10,0,0)])
        self.assertAlmostEqual(p.at_time(2,1.4)[0][0],2.8)
    def test_invalid(self):
        with self.assertRaises(ValueError):
            module.NavigationPath([(0,0,0),(0,0,0)])
        with self.assertRaises(ValueError):
            module.NavigationPath([(0,0,0),(float('nan'),0,0)])
