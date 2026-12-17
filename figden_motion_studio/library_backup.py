"""Portable backups of local motion assets, without source footage."""
import bpy
import hashlib
import json
import os
import re
import tempfile
import zipfile
from pathlib import Path
from .library import directory, entries

def digest(data):
    return hashlib.sha256(data).hexdigest()

def backup(root,path):
    files=[]
    for meta in entries():
        asset=meta['asset']
        if not re.fullmatch(r'[0-9a-f]{32}\.blend',asset): continue
        files.extend((asset,Path(asset).stem+'.json'))
    from .neural import MODEL_PATTERN,load_model
    for model in root.glob('*.model.json'):
        if re.fullmatch(MODEL_PATTERN,model.name):
            load_model(root,model.name)
            files.append(model.name)
    manifest={}
    with zipfile.ZipFile(path,'x',compression=zipfile.ZIP_DEFLATED) as z:
        for name in sorted(set(files)):
            data=(root/name).read_bytes()
            manifest[name]=digest(data)
            z.writestr(name,data)
        z.writestr('manifest.json',json.dumps({'schema':2,'files':manifest}))

def restore(root,path):
    with zipfile.ZipFile(path) as z, tempfile.TemporaryDirectory(dir=root) as tmp:
        infos=z.infolist()
        if len(infos)>20001 or sum(i.file_size for i in infos)>2_000_000_000:
            raise ValueError('Backup exceeds safety limits')
        names=[i.filename for i in infos]
        if len(names)!=len(set(names)): raise ValueError('Duplicate archive entries')
        manifest=json.loads(z.read('manifest.json'))
        files=manifest['files']
        if manifest['schema'] not in (1,2) or set(names)!=set(files)|{'manifest.json'}:
            raise ValueError('Invalid backup manifest')
        for name,sha in files.items():
            if not re.fullmatch(r'[0-9a-f]{32}\.(blend|json)',name) and not (manifest['schema']==2 and re.fullmatch(r'[0-9a-f]{32}\.model\.json',name)):
                raise ValueError('Invalid asset filename')
            if name.endswith('.model.json'):
                from .neural import MAX_MODEL_BYTES,decode_model
                if z.getinfo(name).file_size>MAX_MODEL_BYTES: raise ValueError('Model exceeds size limit')
            data=z.read(name)
            if name.endswith('.model.json'): decode_model(data)
            if digest(data)!=sha: raise ValueError('Checksum mismatch')
            (Path(tmp)/name).write_bytes(data)
            if (root/name).exists() and digest((root/name).read_bytes())!=sha:
                raise ValueError('Conflicting existing asset: '+name)
        for name in files:
            if name.endswith('.model.json'): continue
            if name.endswith('.json'):
                meta=json.loads((Path(tmp)/name).read_text())
                if meta.get('schema')!=1 or meta.get('asset')!=Path(name).stem+'.blend' or meta['asset'] not in files:
                    raise ValueError('Invalid metadata pair')
            elif Path(name).stem+'.json' not in files: raise ValueError('Unpaired asset')
        created=[]
        try:
            for name in sorted(files):
                if not (root/name).exists():
                    os.link(Path(tmp)/name,root/name)
                    created.append(root/name)
        except Exception:
            for p in created: p.unlink()
            raise
        return len(created)

class FIGDEN_OT_library_archive(bpy.types.Operator):
    bl_idname='figden.library_archive'
    bl_label='Motion Library Backup / Restore'
    filepath:bpy.props.StringProperty(subtype='FILE_PATH')
    save:bpy.props.BoolProperty(default=True)
    filter_glob:bpy.props.StringProperty(default='*.zip',options={'HIDDEN'})
    def invoke(self,context,event):
        context.window_manager.fileselect_add(self)
        return {'RUNNING_MODAL'}
    def execute(self,context):
        try:
            path=Path(bpy.path.abspath(self.filepath))
            if self.save:
                backup(directory(),path.with_suffix('.zip'))
            else:
                restore(directory(),path)
            self.report({'INFO'},'Library archive operation completed')
            return {'FINISHED'}
        except Exception as exc:
            self.report({'ERROR'},str(exc))
            return {'CANCELLED'}

CLASSES=(FIGDEN_OT_library_archive,)

