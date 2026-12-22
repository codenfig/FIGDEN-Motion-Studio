import importlib.util
from pathlib import Path
import unittest

spec=importlib.util.spec_from_file_location("volume",Path(__file__).resolve().parents[1]/"figden_motion_studio/pro_cads_volume.py")
volume=importlib.util.module_from_spec(spec)
spec.loader.exec_module(volume)
P=[(0,0,0),(1,0,0),(0,1,0),(0,0,1)]
T=[(0,2,1),(0,1,3),(0,3,2),(1,2,3)]

class VolumeTests(unittest.TestCase):
    def test_tetrahedron(self):
        self.assertAlmostEqual(volume.signed_volume(P,T),1/6)
    def test_translation(self):
        self.assertAlmostEqual(volume.signed_volume([tuple(x+100 for x in p) for p in P],T),1/6)
    def test_scale(self):
        self.assertAlmostEqual(volume.compare_volume(P,[tuple(x*2 for x in p) for p in P],T)["volume_ratio"],8)
    def test_open(self):
        with self.assertRaises(ValueError):
            volume.signed_volume(P,T[:-1])
    def test_orientation(self):
        self.assertTrue(volume.compare_volume(P,[(-x,y,z) for x,y,z in P],T)["orientation_reversed"])
    def test_collapse(self):
        self.assertTrue(volume.compare_volume(P,[(x,y,0) for x,y,z in P],T)["collapsed"])
