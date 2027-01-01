"""Standalone synthetic paired-cache regression tests."""
import importlib
import json
import sys
import types
import unittest
from pathlib import Path

pkg = types.ModuleType("_paired_cads_test")
pkg.__path__ = [str(Path(__file__).resolve().parents[1] / "figden_motion_studio")]
sys.modules[pkg.__name__] = pkg
mod = importlib.import_module(pkg.__name__ + ".pro_cads_paired_regression")
validation = importlib.import_module(pkg.__name__ + ".pro_cads_cache_validation")


class PairedCacheTests(unittest.TestCase):
    def setUp(self):
        self.ids = ("a", "b", "c", "d")
        self.cells = ((0,1,2,3),)
        self.rest = [(0,0,0),(1,0,0),(0,1,0),(0,0,1)]
        digest = validation.topology_fingerprint(self.ids,self.cells)
        self.a = [dict(frame=i, vertex_ids=self.ids, topology_sha256=digest,
                       coordinate_space="local", positions=list(self.rest))
                  for i in range(1,495)]
        self.b = [dict(x, positions=list(x["positions"])) for x in self.a]

    def compare(self):
        return mod.compare_caches(self.a,self.b,self.rest,self.ids,self.cells,
                                  first_frame=1,coordinate_space="local",
                                  minimum_volume_ratio=0.01)

    def test_full_sequence(self):
        report = self.compare()
        self.assertEqual(len(report["frames"]),494)
        self.assertEqual(report["qualification"],"diagnostic_only")
        self.assertEqual(report["frames"][-1]["displacement"]["maximum"],0)
        json.dumps(report,allow_nan=False)

    def test_inversion_and_collapse(self):
        self.b[0]["positions"][3] = (0,0,-1)
        self.b[1]["positions"][3] = (0,0,0)
        self.b[2]["positions"][3] = (0,0,0.001)
        rows = self.compare()["frames"]
        self.assertEqual(rows[0]["candidate"]["inverted_cells"],[0])
        self.assertEqual(rows[0]["candidate"]["maximum_relative_signed_volume_error"],2)
        self.assertEqual(rows[1]["candidate"]["degenerate_cells"],[0])
        self.assertEqual(rows[2]["candidate"]["degenerate_cells"],[0])
        self.assertEqual(rows[0]["baseline"]["inverted_cells"],[])

    def test_identity_mismatch(self):
        self.b[-1]["vertex_ids"] = tuple(reversed(self.ids))
        with self.assertRaises(ValueError):
            self.compare()

    def test_missing_frame(self):
        self.b.pop()
        with self.assertRaises(ValueError):
            self.compare()

    def test_degenerate_reference(self):
        self.rest[3] = (0,0,0)
        with self.assertRaises(ValueError):
            self.compare()
