import importlib.util
from pathlib import Path
import unittest

spec = importlib.util.spec_from_file_location("manifest", Path(__file__).resolve().parents[1] / "figden_motion_studio" / "pro_cads_input_manifest.py")
m = importlib.util.module_from_spec(spec)
spec.loader.exec_module(m)

class InputManifestTests(unittest.TestCase):
    def make(self, **kwargs):
        args = dict(meters_per_unit=0.01, coordinate_space="rest", first_frame=1)
        args.update(kwargs)
        return m.input_manifest({k: k.encode() for k in m.ROLES}, **args)

    def test_matching(self):
        a = self.make()
        self.assertEqual(m.require_matching_inputs(a, self.make(), a), m.manifest_digest(a))

    def test_scale_mismatch(self):
        a = self.make()
        with self.assertRaises(ValueError):
            m.require_matching_inputs(a, self.make(meters_per_unit=1), a)

    def test_changed_input(self):
        a, b = self.make(), self.make()
        b["inputs"]["motion"] = "0" * 64
        with self.assertRaises(ValueError):
            m.require_matching_inputs(a, b, a)

    def test_invalid_scale(self):
        for scale in (0, -1, float("nan"), float("inf"), True):
            with self.subTest(scale=scale), self.assertRaises(ValueError):
                self.make(meters_per_unit=scale)

    def test_frame_count(self):
        a = self.make()
        a["frame_count"] = 493
        with self.assertRaises(ValueError):
            m.manifest_digest(a)

    def test_missing_role(self):
        a = self.make()
        del a["inputs"]["reference"]
        with self.assertRaises(ValueError):
            m.manifest_digest(a)
