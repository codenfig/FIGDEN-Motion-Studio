import importlib.util
from pathlib import Path
import unittest

spec = importlib.util.spec_from_file_location("cache_validation", Path(__file__).resolve().parents[1] / "figden_motion_studio" / "pro_cads_cache_validation.py")
mod = importlib.util.module_from_spec(spec)
spec.loader.exec_module(mod)


class CacheValidationTests(unittest.TestCase):
    def setUp(self):
        self.ids = ["a", "b", "c", "d"]
        self.cells = [(0, 1, 2, 3)]
        self.digest = mod.topology_fingerprint(self.ids, self.cells)
        self.frames = [dict(frame=i, vertex_ids=self.ids[:], topology_sha256=self.digest,
                            coordinate_space="object", positions=[(0,0,0),(1,0,0),(0,1,0),(0,0,1)])
                       for i in range(1,495)]

    def validate(self):
        return mod.validate_cache(self.frames, self.ids, self.cells, first_frame=1, coordinate_space="object")

    def test_complete(self):
        self.assertEqual(self.validate(), self.digest)

    def test_missing(self):
        self.frames.pop()
        with self.assertRaises(ValueError):
            self.validate()

    def test_reordered_ids(self):
        self.frames[200]["vertex_ids"].reverse()
        with self.assertRaises(ValueError):
            self.validate()

    def test_nonfinite(self):
        self.frames[0]["positions"][0] = (float("nan"),0,0)
        with self.assertRaises(ValueError):
            self.validate()

    def test_topology_orientation(self):
        self.assertNotEqual(self.digest, mod.topology_fingerprint(self.ids, [(1,0,2,3)]))

    def test_duplicate_frame(self):
        self.frames[1]["frame"] = 1
        with self.assertRaises(ValueError):
            self.validate()

    def test_wrong_space(self):
        self.frames[0]["coordinate_space"] = "world"
        with self.assertRaises(ValueError):
            self.validate()

    def test_duplicate_cell(self):
        with self.assertRaises(ValueError):
            mod.topology_fingerprint(self.ids, self.cells + [(1,0,2,3)])
