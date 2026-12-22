import importlib.util
from pathlib import Path
import unittest

spec = importlib.util.spec_from_file_location("influence", Path(__file__).resolve().parents[1] / "figden_motion_studio/pro_cads_influence.py")
mod = importlib.util.module_from_spec(spec)
spec.loader.exec_module(mod)


class InfluenceTests(unittest.TestCase):
    def test_conservation(self):
        rows = mod.attribute_edges({(10, 20): 4, (20, 30): .1},
                                   {10: {"arm": 2}, 20: {"arm": 1, "hand": 1}, 30: {}})
        for key, expected in (("edge_mass", 2), ("strain_mass", 3.9),
                              ("compression_mass", 1), ("stretch_mass", 1)):
            self.assertAlmostEqual(sum(r[key] for r in rows.values()), expected)

    def test_missing_identity(self):
        with self.assertRaises(ValueError):
            mod.attribute_edges({(0, 1): 1}, {0: {}})

    def test_duplicate(self):
        with self.assertRaises(ValueError):
            mod.attribute_edges({(0, 1): 1, (1, 0): 1}, {0: {}, 1: {}})

    def test_bad_weight(self):
        for value in (-1, float("nan"), float("inf")):
            with self.assertRaises(ValueError):
                mod.normalized_weights({"arm": value})

    def test_thresholds(self):
        rows = mod.attribute_edges({(0, 1): .25, (1, 2): 3}, {0: {}, 1: {}, 2: {}})
        self.assertEqual(rows["__unweighted__"]["compression_mass"], 0)
        self.assertEqual(rows["__unweighted__"]["stretch_mass"], 1)
