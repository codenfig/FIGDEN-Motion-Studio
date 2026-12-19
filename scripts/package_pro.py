"""Build internal Pro candidate; requires a locally supplied complete GPLv3 text."""
import argparse
import ast
import hashlib
import io
from pathlib import Path
import zipfile
ROOT=Path(__file__).resolve().parents[1]
NAME="FIGDEN-Motion-Studio-Pro-V4.8.8-rc.1.zip"
def build(license_path):
    license_bytes=Path(license_path).read_bytes()
    if len(license_bytes)<30000 or b"GNU GENERAL PUBLIC LICENSE" not in license_bytes or b"Version 3, 29 June 2007" not in license_bytes or b"END OF TERMS AND CONDITIONS" not in license_bytes:
        raise ValueError("Supply complete GPLv3 license text from GNU")
    files={}
    for p in sorted((ROOT/"figden_motion_studio").glob("*.py")):
        ast.parse(p.read_text(),filename=str(p))
        files[p.name]=p.read_bytes()
    assert b"4.8.8-rc.1" in files["__init__.py"]
    for name in ("AUTHORS.md","LICENSE.md","docs/THIRD_PARTY.md","docs/PRO_V4.8.7_RELEASE_AUDIT.md","docs/PRO_INSTALLATION.md"):
        files[name]=(ROOT/name).read_bytes()
    files["COPYING"]=license_bytes
    def archive():
        buf=io.BytesIO()
        with zipfile.ZipFile(buf,"w") as z:
            for name,data in sorted(files.items()):
                info=zipfile.ZipInfo("figden_motion_studio/"+name,(2020,1,1,0,0,0))
                info.compress_type=zipfile.ZIP_DEFLATED
                info.create_system=3
                info.external_attr=0o100644<<16
                z.writestr(info,data)
        return buf.getvalue()
    data=archive()
    assert data==archive()
    with zipfile.ZipFile(io.BytesIO(data)) as z:
        assert z.testzip() is None
        assert set(z.namelist())=={"figden_motion_studio/"+n for n in files}
    out=ROOT/"dist"/NAME
    out.parent.mkdir(exist_ok=True)
    if out.exists() and out.read_bytes()!=data:
        raise FileExistsError("Different candidate already exists; archive it before rebuilding")
    out.write_bytes(data)
    digest=hashlib.sha256(data).hexdigest()
    out.with_suffix(".zip.sha256").write_text(digest+"  "+out.name+"\n")
    print("PACKAGE VERIFIED",len(files),"files",digest,out)
if __name__=="__main__":
    parser=argparse.ArgumentParser()
    parser.add_argument("--license",required=True)
    build(parser.parse_args().license)
