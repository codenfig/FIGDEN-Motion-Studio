"""Internal asset preview only; redistribution is not approved."""
import argparse
import hashlib
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DIGEST = "1142d6a5bee5649c308221ddb52d444c70e88435a05e346b0636275cabb6e89e"

def build(template):
    data = Path(template).read_bytes()
    if hashlib.sha256(data).hexdigest() != DIGEST:
        raise ValueError("Expected validated V4.6 template")
    base = ROOT / "dist/FIGDEN-Motion-Studio-Pro-V4.8.8-rc.1.zip"
    expected = "02bab0aef2d095a60d4653a94c3c97f3a8bae73d629e2d30684a908c4a3db879"
    if hashlib.sha256(base.read_bytes()).hexdigest() != expected:
        raise ValueError("Unexpected baseline archive")
    out = ROOT / "dist/FIGDEN-Motion-Studio-Pro-V4.8.9c-asset-preview.zip"
    with zipfile.ZipFile(base) as z:
        files = {n: z.read(n) for n in z.namelist()}
    prefix = "figden_motion_studio/"
    files[prefix+"pro_character.py"] = (ROOT/prefix/"pro_character.py").read_bytes()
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
    if out.exists() and out.read_bytes() != payload:
        raise FileExistsError("Preserve previous preview before rebuilding")
    out.write_bytes(payload)
    out.with_suffix(".zip.sha256").write_text(hashlib.sha256(payload).hexdigest()+"  "+out.name+"\n")
    print("INTERNAL ASSET PREVIEW", out)

if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("--template", required=True)
    build(p.parse_args().template)
