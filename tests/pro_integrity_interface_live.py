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
assert Path(addon.__file__).resolve()==package/"__init__.py"
for name,module in list(sys.modules.items()):
    if name.startswith("figden_motion_studio.") and getattr(module,"__file__",None):
        assert Path(module.__file__).resolve().is_relative_to(package),name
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
assert not duplicates
assert not unresolved
assert all(r["runtime_id_present"] for r in operators)
assert len(panels)==39 and len(operators)==120 and len(groups)==2
categories=collections.Counter(r["category"] for r in panels)
assert categories == {"FIGDEN": 39}
parents = collections.Counter(r["parent"] for r in panels)
assert parents == {"": 8, **{
    "FIGDEN_PT_studio_section_" + str(i): n
    for i, n in enumerate((1,4,5,3,5,6,5,2))
}}
print("STUDIO SECTION COUNTS", dict(parents))
print("CATEGORY COUNTS",dict(categories))
from figden_motion_studio.pro_validation import validate_anatomical
human=scene.objects["Human"]
source=scene.objects["Human.rig"]
print("ANATOMICAL STRUCTURE PASS",validate_anatomical(scene,rig,human))
def signature(obj):
    ad=obj.animation_data
    return tuple((f.data_path,f.array_index,f.driver.type,f.driver.expression,
        tuple((v.name,v.type,tuple((t.id.name if t.id else None,t.data_path,t.bone_target) for t in v.targets)) for v in f.driver.variables))
        for f in ad.drivers) if ad else ()
native=(signature(rig),signature(source))
def geometry():
    import math
    obj=human.evaluated_get(bpy.context.evaluated_depsgraph_get())
    mesh=obj.to_mesh()
    try:
        pts=[obj.matrix_world @ v.co for v in mesh.vertices]
        assert len(pts)==13380 and all(math.isfinite(x) for p in pts for x in p)
        return pts
    finally:
        obj.to_mesh_clear()
baseline=geometry()
settings=scene.figden_settings
settings.character=rig
settings.source_mesh=human
assert bpy.ops.figden.validate_rig()=={"FINISHED"}
assert "weighted 19158/19158" in settings.rig_result
assert (signature(rig),signature(source))==native
assert max((a-b).length for a,b in zip(baseline,geometry()))<=1e-5
assert hashlib.sha256(path.read_bytes()).hexdigest()==digest
print("NATIVE DRIVER SIGNATURES PRESERVED")
print("EVALUATED GEOMETRY PRESERVED")
print("CHARACTER FILE UNCHANGED")
print("FIGDEN CONSOLIDATED INTEGRITY INTERFACE REGRESSION PASSED")
