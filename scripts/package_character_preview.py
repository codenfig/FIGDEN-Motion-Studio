"""Internal asset preview only; redistribution is not approved."""
import argparse
import hashlib
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DIGEST = "1142d6a5bee5649c308221ddb52d444c70e88435a05e346b0636275cabb6e89e"

def build(template, license_path):
    data = Path(template).read_bytes()
    if hashlib.sha256(data).hexdigest() != DIGEST:
        raise ValueError("Expected validated V4.6 template")
    import ast
    license_bytes = Path(license_path).read_bytes()
    if len(license_bytes) < 30000 or any(marker not in license_bytes for marker in (
        b"GNU GENERAL PUBLIC LICENSE", b"Version 3, 29 June 2007",
        b"END OF TERMS AND CONDITIONS")):
        raise ValueError("Supply complete GPLv3 license text from GNU")
    out = ROOT / "dist/FIGDEN-Motion-Studio-Pro-V4.8.9d-asset-preview.zip"
    out.parent.mkdir(exist_ok=True)
    prefix = "figden_motion_studio/"
    files = {}
    for path in sorted((ROOT / "figden_motion_studio").glob("*.py")):
        ast.parse(path.read_text(), filename=str(path))
        files[prefix + path.name] = path.read_bytes()
    for name in ("AUTHORS.md", "LICENSE.md", "docs/THIRD_PARTY.md",
                 "docs/PRO_V4.8.7_RELEASE_AUDIT.md", "docs/PRO_INSTALLATION.md"):
        files[prefix + name] = (ROOT / name).read_bytes()
    files[prefix + "COPYING"] = license_bytes
    files[prefix+"assets/characters/Professional_Human.blend"] = data
    files[prefix+"assets/characters/NOTICE.txt"] = b"Internal testing only. Asset redistribution clearance pending.\n"
    import io
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w") as z:
        for name, content in sorted(files.items()):
            info = zipfile.ZipInfo(name, (2020,1,1,0,0,0))
            info.compress_type = zipfile.ZIP_DEFLATED
            info.external_attr = 0o100644 << 16
            z.writestr(info, content)
    payload = buf.getvalue()
    with zipfile.ZipFile(io.BytesIO(payload)) as z:
        if z.testzip() is not None or set(z.namelist()) != set(files):
            raise ValueError("Archive verification failed")
    if out.exists() and out.read_bytes() != payload:
        raise FileExistsError("Preserve previous preview before rebuilding")
    out.write_bytes(payload)
    out.with_suffix(".zip.sha256").write_text(hashlib.sha256(payload).hexdigest()+"  "+out.name+"\n")
    print("INTERNAL ASSET PREVIEW", out)

if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("--template", required=True)
    p.add_argument("--license", required=True)
    args = p.parse_args()
    build(args.template, args.license)
