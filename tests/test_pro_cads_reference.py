import importlib.util
from pathlib import Path
import unittest

spec = importlib.util.spec_from_file_location("reference", Path(__file__).resolve().parents[1] / "figden_motion_studio/pro_cads_reference.py")
ref = importlib.util.module_from_spec(spec)
spec.loader.exec_module(ref)


class ReferenceTests(unittest.TestCase):
    def test_separate_references(self):
        result = ref.reconcile([(0,0,0),(3,0,0)], [(0,1)],
                               [(0,0,0),(1,0,0)], [(0,0,0),(2,0,0)], [3])
        self.assertEqual(result["base"]["max_stretch"], 3)
        self.assertEqual(result["base"]["edges_above_3"], 1)
        self.assertEqual(result["evaluated_rest"]["max_stretch"], 1.5)
        self.assertEqual(result["production"]["max_stretch"], 1)

    def test_duplicate(self):
        with self.assertRaises(ValueError):
            ref.edge_lengths([(0,0,0),(1,0,0)], [(0,1),(1,0)])

    def test_topology(self):
        with self.assertRaises(ValueError):
            ref.metrics({(0,1):1}, {(1,2):1})

    def test_nonfinite(self):
        with self.assertRaises(ValueError):
            ref.edge_lengths([(0,0,0),(float("nan"),0,0)], [(0,1)])

    def test_degenerate(self):
        with self.assertRaises(ValueError):
            ref.metrics({(0,1):1}, {(0,1):0})

    def test_threshold(self):
        result = ref.metrics({(0,1):.25,(1,2):3}, {(0,1):1,(1,2):1})
        self.assertEqual(result["edges_below_025"], 0)
        self.assertEqual(result["edges_above_3"], 1)


if __name__ == "__main__":
    unittest.main()
