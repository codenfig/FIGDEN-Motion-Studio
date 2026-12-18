"""Read-only integration discovery; no imports or execution of external tools."""
import os
import shutil

PROJECTS = (
    ("MPFB2", "addon", "mpfb"),
    ("Rigger", "manual", ""),
    ("Wiggle Bones", "manual", ""),
    ("Better Ragdoll", "manual", ""),
    ("Kimodo", "manual", ""),
    ("FreeMoCap", "manual", ""),
    ("Rhubarb", "executable", "rhubarb"),
    ("AnimAide", "manual", ""),
    ("CrowdMaster", "manual", ""),
    ("Flamenco", "executable", "flamenco-manager"),
    ("Blender Studio Tools", "manual", ""),
)

def discover(enabled_modules, rhubarb_path="", which=shutil.which):
    enabled = tuple(enabled_modules)
    results = []
    for name, kind, key in PROJECTS:
        status = "Manual setup / audit required"
        if kind == "addon":
            found = any(m == key or m.endswith("." + key) for m in enabled)
            status = "Enabled; unverified" if found else "Not detected"
        elif kind == "executable":
            path = rhubarb_path if name == "Rhubarb" else ""
            found = (os.path.isfile(path) and os.access(path, os.X_OK)) if path else bool(which(key))
            status = "Executable found; unverified" if found else "Not detected"
        results.append((name, status))
    return results
