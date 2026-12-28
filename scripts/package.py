"""Build deterministic installable ZIP and SHA256 sidecar."""
from pathlib import Path
import hashlib
import zipfile
import ast
ROOT=Path(__file__).resolve().parents[1]
def build():
    out=ROOT/'dist'/'FIGDEN-Motion-Studio-1.0.0-Interaction-RC10.zip'
    out.parent.mkdir(exist_ok=True)
    sources=sorted((ROOT/'figden_motion_studio').glob('*.py'))
    assert sources and (ROOT/'figden_motion_studio/__init__.py').is_file()
    with zipfile.ZipFile(out,'w',compression=zipfile.ZIP_DEFLATED) as z:
        for p in sources:
            ast.parse(p.read_text(encoding='utf-8'),filename=str(p))
            info=zipfile.ZipInfo(p.relative_to(ROOT).as_posix(),(2020,1,1,0,0,0))
            info.compress_type=zipfile.ZIP_DEFLATED
            info.external_attr=0o644<<16
            z.writestr(info,p.read_bytes())
        for name in ('README.md','AUTHORS.md','LICENSE.md','docs/THIRD_PARTY.md', *[p.relative_to(ROOT).as_posix() for p in sorted((ROOT/'docs').rglob('*')) if p.is_file() and p.name != 'THIRD_PARTY.md']):
            info=zipfile.ZipInfo('figden_motion_studio/'+name,(2020,1,1,0,0,0))
            info.compress_type=zipfile.ZIP_DEFLATED
            z.writestr(info,(ROOT/name).read_bytes())
    with zipfile.ZipFile(out) as z:
        assert z.testzip() is None
        for module in ('neural_performance_core','neural_performance','mesh_contact','interaction','remix_core','remix','spacing_core','group_avoidance','rhythm_core','rhythm_review','formation','webcam_live','live_pose_worker','pose_solver','expressive_core','expressive','contact_assist','webcam','director_core','director','universal_rig','rig_compatibility','portable_motion','autodance','library','video_motion','video_extract_worker','motion_match','library_automation','library_backup','neural'):
            assert 'figden_motion_studio/'+module+'.py' in z.namelist(), module
        for module in ('creative','library'):
            assert "bl_category='FIGDEN'" in z.read('figden_motion_studio/'+module+'.py').decode('utf-8')
        assert 'figden_motion_studio/__init__.py' in z.namelist()
    digest=hashlib.sha256(out.read_bytes()).hexdigest()
    out.with_suffix('.zip.sha256').write_text(digest+'  '+out.name+'\n')
    print(out,digest)
if __name__=='__main__': build()


