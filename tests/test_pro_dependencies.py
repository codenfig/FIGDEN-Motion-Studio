import importlib.util
from pathlib import Path
import unittest

spec = importlib.util.spec_from_file_location("pro_dependencies", Path(__file__).resolve().parents[1] / "figden_motion_studio" / "pro_dependencies.py")
module = importlib.util.module_from_spec(spec)
spec.loader.exec_module(module)

class DiscoveryTests(unittest.TestCase):
    def test_missing(self):
        result = dict(module.discover([], which=lambda _: None))
        self.assertEqual(result["MPFB2"], "Not detected")
        self.assertEqual(result["Rhubarb"], "Not detected")
        self.assertEqual(len(result), 11)

    def test_extension_namespace(self):
        result = dict(module.discover(["bl_ext.blender_org.mpfb"], which=lambda _: None))
        self.assertEqual(result["MPFB2"], "Enabled; unverified")

    def test_executable(self):
        result = dict(module.discover([], which=lambda n: "/example/rhubarb" if n == "rhubarb" else None))
        self.assertEqual(result["Rhubarb"], "Executable found; unverified")
        self.assertEqual(result["Kimodo"], "Manual setup / audit required")

if __name__ == "__main__":
    unittest.main()
