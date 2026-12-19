"""Inventory source and registered FIGDEN classes; never invoke operators or save."""
import ast
import collections
import hashlib
import importlib
import json
from pathlib import Path
import sys
import bpy

repo = Path(__file__).resolve().parents[1]
package = repo / "figden_motion_studio"
sys.path.insert(0, str(repo))
import figden_motion_studio as addon
path = Path(bpy.data.filepath)
digest = hashlib.sha256(path.read_bytes()).hexdigest()
scene = bpy.context.scene
rig = bpy.data.objects[scene["FIGDEN_CONTROL_RIG"]]
assert len(rig.pose.bones) == 594
assert len(rig.animation_data.drivers) == 74
classes = addon.CLASSES
ids = collections.defaultdict(list)
panels, operators, groups = [], [], []
for cls in classes:
    kind = ("panel" if issubclass(cls, bpy.types.Panel) else
            "operator" if issubclass(cls, bpy.types.Operator) else
            "property_group" if issubclass(cls, bpy.types.PropertyGroup) else "other")
    ident = getattr(cls, "bl_idname", "") or cls.__name__
    row = dict(name=cls.__name__, module=cls.__module__, id=ident,
               label=getattr(cls, "bl_label", ""), kind=kind)
    ids[(kind, ident)].append(cls.__name__)
    if kind == "panel":
        row.update(category=getattr(cls, "bl_category", ""),
                   parent=getattr(cls, "bl_parent_id", ""),
                   space=getattr(cls, "bl_space_type", ""))
        panels.append(row)
    elif kind == "operator":
        namespace, name = ident.split(".", 1)
        try:
            getattr(getattr(bpy.ops, namespace), name).get_rna_type()
            row["runtime_id_present"] = True
        except (RuntimeError, AttributeError, KeyError):
            row["runtime_id_present"] = False
        operators.append(row)
    elif kind == "property_group":
        row["properties"] = sorted(getattr(cls, "__annotations__", {}))
        groups.append(row)
    print("CLASS", json.dumps(row, sort_keys=True), flush=True)

duplicates = {str(k): v for k, v in ids.items() if len(v) > 1}
references, risks, imports = [], [], []
for file in sorted(package.rglob("*.py")):
    rel = str(file.relative_to(repo))
    tree = ast.parse(file.read_text(encoding="utf-8"), filename=rel)
    for node in ast.walk(tree):
        if isinstance(node, ast.ImportFrom):
            imports.append((rel, node.lineno, "." * node.level + (node.module or "")))
        if not isinstance(node, ast.Call) or not isinstance(node.func, ast.Attribute):
            continue
        method = node.func.attr
        if method in {"animation_data_clear", "driver_remove", "remove", "clear", "keyframe_insert", "keyframe_delete"}:
            risks.append((rel, node.lineno, method, ast.unparse(node.func)))
        if method == "operator" and node.args and isinstance(node.args[0], ast.Constant) and isinstance(node.args[0].value, str):
            references.append((rel, node.lineno, node.args[0].value))
known = {row["id"] for row in operators}
unresolved = [r for r in references if r[2].startswith("figden.") and r[2] not in known]
for label, values in (("IMPORT", imports), ("UI REFERENCE", references), ("REVIEW CANDIDATE", risks), ("UNRESOLVED REFERENCE", unresolved)):
    for value in values:
        print(label, json.dumps(value), flush=True)
print("SOURCE PACKAGE", package)
print("IMPORTED PACKAGE", addon.__file__)
print("PANEL COUNT", len(panels))
print("OPERATOR COUNT", len(operators))
print("PROPERTY GROUP COUNT", len(groups))
print("DUPLICATE IDS", json.dumps(duplicates))
print("UNRESOLVED FIGDEN REFERENCES", len(unresolved))
print("MISSING RUNTIME OPERATOR IDS", json.dumps([r["id"] for r in operators if not r["runtime_id_present"]]))
print("DESTRUCTIVE CLEANUP CANDIDATES", json.dumps([r for r in risks if r[2]=="animation_data_clear"]))
assert len(rig.animation_data.drivers) == 74
assert hashlib.sha256(path.read_bytes()).hexdigest() == digest
print("CHARACTER FILE UNCHANGED")
print("FIGDEN INTERFACE INVENTORY COMPLETED")
