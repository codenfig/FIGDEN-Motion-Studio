"""Discover standalone displacement checks without importing Blender."""
import importlib.util
from pathlib import Path

_path = Path(__file__).resolve().parents[1] / 'figden_motion_studio' / 'pro_cads_displacement.py'
_spec = importlib.util.spec_from_file_location('cads_displacement_standalone', _path)
_module = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(_module)
SyntheticDisplacementTests = _module.SyntheticDisplacementTests
